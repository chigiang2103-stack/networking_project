"""Local DNS proxy (spec 4.1): policy decision, SafeSearch CNAME, upstream forwarding, RAM cache."""
import asyncio
import logging
import struct
import time

from dnslib import RCODE, DNSRecord

from ogk_core import dns_packet
from ogk_core.domain_rules import CATEGORY_LABELS, decide
from ogk_core.events import DomainQueryAggregator, registrable_domain

log = logging.getLogger("ogk.dns")
UPSTREAM_TIMEOUT = 2.0
TTL_MIN, TTL_MAX, CACHE_MAX = 5, 300, 5000
NOTICE_GAP_SEC = 60


def _split(upstream: str) -> tuple[str, int]:
    # shortcut: "host" or "host:port" for IPv4/names, bare IPv6 only on port 53
    if upstream.count(":") == 1:
        h, p = upstream.split(":")
        return h, int(p)
    return upstream, 53


class _Query(asyncio.DatagramProtocol):
    def __init__(self, data: bytes):
        self.data, self.fut = data, asyncio.get_running_loop().create_future()

    def connection_made(self, transport):
        transport.sendto(self.data)

    def datagram_received(self, data, addr):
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
                 host: str = "127.0.0.1", port: int = 53, clock=None, monotonic=time.monotonic):
        self.pm, self.categories, self.events, self.notices = policy_manager, categories, events, notices
        self.upstreams, self.host, self.port, self.clock, self._mono = upstreams, host, port, clock, monotonic
        self._agg = DomainQueryAggregator()
        self._cache: dict[tuple, tuple[bytes, float]] = {}
        self._tasks: set[asyncio.Task] = set()
        self._udp = self._tcp = None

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
            return

    async def stop(self) -> None:
        if self._udp:
            self._udp.close()
        if self._tcp:
            self._tcp.close()
            await self._tcp.wait_closed()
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
            d = decide(qname, policy, self.categories)
            if d.action == "nxdomain":
                return dns_packet.build_nxdomain(req)
            if d.action == "block":
                self._blocked(qname, d, policy)
                return dns_packet.build_blocked(req)
            if d.action == "cname" and qtype in ("A", "AAAA"):
                resp = await self._safesearch(req, d.target, qtype, data)
                if resp is not None:
                    return resp
            return await self._forward_cached(data, qname, qtype, aggregate=True)
        except Exception:
            log.exception("dns resolve failed")
            return self._servfail(req)

    def _blocked(self, qname: str, d, policy: dict) -> None:
        dom = registrable_domain(qname)
        self.events.record("blocked_domain", dom)
        label = CATEGORY_LABELS.get(d.category, None)
        why = f"Trang này thuộc nhóm {label}." if label else (d.reason or "Trang này bị chặn.")
        self.notices.push(
            "blocked_domain", f"Trang {dom} tạm thời không mở được",
            f"{why} Luật do {policy.get('author', 'Bố/Mẹ')} đặt. "
            "Nếu em nghĩ bị chặn nhầm, em bấm nút bên dưới nhé.",
            subject=dom, can_appeal=True, key=f"dns:{dom}", min_interval=NOTICE_GAP_SEC)

    async def _safesearch(self, req: DNSRecord, target: str, qtype: str, data: bytes) -> bytes | None:
        q = DNSRecord.question(target, qtype)
        resp = await self._forward_cached(q.pack(), target, qtype, aggregate=False)
        addrs = dns_packet.extract_addresses(resp) if resp else []
        if not addrs:
            return None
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
            try:
                transport, proto = await loop.create_datagram_endpoint(
                    lambda: _Query(data), remote_addr=(host, port))
                return await asyncio.wait_for(proto.fut, UPSTREAM_TIMEOUT)
            except (asyncio.TimeoutError, OSError):
                continue
            finally:
                if transport:
                    transport.close()
        return None
