"""Local DNS proxy (spec 4.1): policy decision, SafeSearch CNAME, upstream forwarding, RAM cache."""
import asyncio
import logging
import os
import struct
import time

from dnslib import RCODE, DNSRecord

from ogk_core import dns_packet
from ogk_core.domain_rules import CANARY, CATEGORY_LABELS, Decision, decide
from ogk_core.events import DomainQueryAggregator, registrable_domain
from ogk_core.policy import author_label

log = logging.getLogger("ogk.dns")
UPSTREAM_TIMEOUT = 2.0
TTL_MIN, TTL_MAX, CACHE_MAX = 5, 300, 5000
NOTICE_GAP_SEC = 60
# "Hạn chế" categories: a name looked up within WEB_ACTIVE_SEC counts as that group being in use,
# and answers carry at most LIMITED_TTL so the browser keeps asking while the site is open.
# shortcut: estimate from DNS lookups; a page kept on one long-lived connection is undercounted,
# and a connection opened before the budget ran out stays open. Precise needs WFP/per-flow data.
WEB_ACTIVE_SEC, LIMITED_TTL = 300, 60


def _split(upstream: str) -> tuple[str, int]:
    # shortcut: "host" or "host:port" for IPv4/names, bare IPv6 only on port 53
    if upstream.count(":") == 1:
        h, p = upstream.split(":")
        return h, int(p)
    return upstream, 53


def _question(pkt: bytes):
    q = DNSRecord.parse(pkt).q
    return str(q.qname).lower(), q.qtype


class _Query(asyncio.DatagramProtocol):
    def __init__(self, data: bytes):
        self.data, self.fut = data, asyncio.get_running_loop().create_future()
        self.txid, self.question = data[:2], _question(data)

    def connection_made(self, transport):
        transport.sendto(self.data)

    def datagram_received(self, data, addr):
        try:  # drop anything that is not the answer to exactly this query
            if data[:2] != self.txid or _question(data) != self.question:
                return
        except Exception:
            return
        if not self.fut.done():
            self.fut.set_result(data)

    def error_received(self, exc):
        if not self.fut.done():
            self.fut.set_exception(exc)


class _Server(asyncio.DatagramProtocol):
    def __init__(self, proxy):
        self.proxy, self.transport = proxy, None

    def connection_made(self, transport):
        self.transport = transport

    def datagram_received(self, data, addr):
        self.proxy._spawn(self._answer(data, addr))

    async def _answer(self, data, addr):
        resp = await self.proxy.resolve(data)
        if resp is not None:
            self.transport.sendto(resp, addr)


class DnsProxy:
    def __init__(self, policy_manager, categories: dict, events, notices, upstreams: list[str],
                 host: str = "127.0.0.1", port: int = 53, clock=None, monotonic=time.monotonic,
                 paused=lambda: False, blocked_groups=lambda: frozenset()):
        self.pm, self.categories, self.events, self.notices = policy_manager, categories, events, notices
        self.upstreams, self.host, self.port, self.clock, self._mono = upstreams, host, port, clock, monotonic
        self._agg = DomainQueryAggregator()
        self.blocked_groups = blocked_groups
        self._web_seen: dict[str, float] = {}  # limited category -> last lookup (monotonic)
        self._cache: dict[tuple, tuple[bytes, float]] = {}
        self._tasks: set[asyncio.Task] = set()
        self._udp = self._tcp = self._udp6 = self._tcp6 = None
        self.paused = paused
        self._blocked_at: dict[str, float] = {}

    def _spawn(self, coro) -> None:
        t = asyncio.ensure_future(coro)
        self._tasks.add(t)
        t.add_done_callback(self._tasks.discard)

    async def start(self) -> None:
        loop = asyncio.get_running_loop()
        for attempt in range(10):  # port 0: UDP and TCP must share the number, retry on a clash
            self._udp, _ = await loop.create_datagram_endpoint(lambda: _Server(self), (self.host, self.port))
            port = self._udp.get_extra_info("sockname")[1]
            try:
                self._tcp = await asyncio.start_server(self._tcp_conn, self.host, port)
            except OSError:
                self._udp.close()
                if self.port != 0 or attempt == 9:
                    raise
                continue
            self.port = port
            break
        try:  # Windows asks the IPv6 server too; ours has to be there or the network's own one is used
            self._udp6, _ = await loop.create_datagram_endpoint(lambda: _Server(self), ("::1", port))
            self._tcp6 = await asyncio.start_server(self._tcp_conn, "::1", port)
        except OSError:
            log.warning("no DNS on ::1, only on %s", self.host, exc_info=True)

    async def stop(self) -> None:
        for udp in (self._udp, self._udp6):
            if udp:
                udp.close()
        for tcp in (self._tcp, self._tcp6):
            if tcp:
                tcp.close()
                await tcp.wait_closed()
        for t in list(self._tasks):
            t.cancel()

    async def _tcp_conn(self, reader, writer) -> None:
        try:
            while True:
                (n,) = struct.unpack("!H", await asyncio.wait_for(reader.readexactly(2), 10))
                resp = await self.resolve(await asyncio.wait_for(reader.readexactly(n), 10))
                if resp is not None:
                    writer.write(struct.pack("!H", len(resp)) + resp)
                    await writer.drain()
        except (asyncio.IncompleteReadError, asyncio.TimeoutError, ConnectionError, OSError):
            pass
        finally:
            writer.close()

    # ---- resolution ----
    async def resolve(self, data: bytes) -> bytes | None:
        try:
            req, qname, qtype = dns_packet.parse_query(data)
        except Exception:
            return None  # garbage in, nothing out
        try:
            policy = self.pm.effective()
            d = decide(qname, policy, self.categories, self.blocked_groups())
            limited = d.action in ("forward", "cname") and d.category in policy["domains"].get("limit_categories", [])
            if limited:
                self._web_seen[d.category] = self._mono()
            if self.paused() and (d.action in ("block", "cname") or (d.action == "nxdomain" and qname != CANARY)):
                d = Decision("forward")  # NT1: tray not visible -> no filtering (exempt/canary stay)
            if d.action == "nxdomain":
                return dns_packet.build_nxdomain(req)
            if d.action == "block":
                self._blocked(qname, d, policy)
                return dns_packet.build_blocked(req)
            if d.action == "cname":
                if qtype not in ("A", "AAAA"):
                    return req.reply().pack()  # HTTPS/SVCB etc. must not bypass SafeSearch
                resp = await self._safesearch(req, d.target, qtype)
                if resp is None:
                    return self._servfail(req)  # fail closed
                return dns_packet.cap_ttl(resp, LIMITED_TTL) if limited else resp
            resp = await self._forward_cached(data, qname, qtype, aggregate=True)
            return dns_packet.cap_ttl(resp, LIMITED_TTL) if limited else resp
        except Exception:
            log.exception("dns resolve failed")
            return self._servfail(req)

    def web_groups(self) -> set[str]:
        """Limited categories looked up recently: counted as running groups by the enforcer."""
        now = self._mono()
        return {c for c, t in self._web_seen.items() if now - t < WEB_ACTIVE_SEC}

    def _blocked(self, qname: str, d, policy: dict) -> None:
        dom = registrable_domain(qname)
        now = self._mono()
        if now - self._blocked_at.get(dom, -1e18) >= NOTICE_GAP_SEC:  # browsers retry many times a second
            if len(self._blocked_at) > 1000:
                self._blocked_at = {d: t for d, t in self._blocked_at.items() if now - t < NOTICE_GAP_SEC}
            self._blocked_at[dom] = now
            self.events.record("blocked_domain", dom)
        label = CATEGORY_LABELS.get(d.category, None)
        if d.reason and d.reason.startswith("Hôm nay"):
            why = d.reason + "."
        else:
            why = f"Trang này thuộc nhóm {label}." if label else (d.reason or "Trang này bị chặn.")
        self.notices.push(
            "blocked_domain", f"Trang {dom} tạm thời không mở được",
            f"{why} Luật do {author_label(policy)} đặt. "
            "Nếu em nghĩ bị chặn nhầm, em bấm nút bên dưới nhé.",
            subject=dom, can_appeal=True, key=f"dns:{dom}", min_interval=NOTICE_GAP_SEC)

    async def _safesearch(self, req: DNSRecord, target: str, qtype: str) -> bytes | None:
        q = DNSRecord.question(target, qtype)
        resp = await self._forward_cached(q.pack(), target, qtype, aggregate=False)
        addrs = dns_packet.extract_addresses(resp) if resp else []
        if not addrs and (not resp or DNSRecord.parse(resp).header.rcode != RCODE.NOERROR):
            return None  # NOERROR without addresses is a real answer: safe.duckduckgo.com has no IPv6
        return dns_packet.build_cname(req, target, addrs)

    @staticmethod
    def _servfail(req: DNSRecord) -> bytes:
        r = req.reply()
        r.header.rcode = RCODE.SERVFAIL
        return r.pack()

    async def _forward_cached(self, data: bytes, qname: str, qtype: str, aggregate: bool) -> bytes:
        key, now = (qname, qtype), self._mono()
        hit = self._cache.get(key)
        if aggregate and self.clock is not None:
            ev = self._agg.seen(qname, self.clock.now())
            if ev:
                self.events.add(ev)
        if hit and hit[1] > now:
            return data[:2] + hit[0][2:]
        resp = await self._forward(data)
        if resp is None:
            return self._servfail(DNSRecord.parse(data))
        try:
            ttl = min(max(dns_packet.min_ttl(resp), TTL_MIN), TTL_MAX)
            if DNSRecord.parse(resp).header.rcode in (RCODE.NOERROR, RCODE.NXDOMAIN):
                if len(self._cache) >= CACHE_MAX:
                    self._cache.pop(next(iter(self._cache)))
                self._cache[key] = (resp, now + ttl)
        except Exception:
            pass
        return resp

    async def _forward(self, data: bytes) -> bytes | None:
        loop = asyncio.get_running_loop()
        for up in list(self.upstreams):
            host, port = _split(up)
            transport = None
            wire = os.urandom(2) + data[2:]  # fresh transaction id per upstream query
            try:
                transport, proto = await loop.create_datagram_endpoint(
                    lambda: _Query(wire), remote_addr=(host, port))
                return data[:2] + (await asyncio.wait_for(proto.fut, UPSTREAM_TIMEOUT))[2:]
            except (asyncio.TimeoutError, OSError):
                continue
            finally:
                if transport:
                    transport.close()
        return None
