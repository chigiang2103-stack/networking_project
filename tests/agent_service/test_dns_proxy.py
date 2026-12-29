import asyncio
import json
import socket
import struct

from dnslib import A, QTYPE, RR, DNSRecord

from ogk_core.domain_rules import load_categories
from service.dns_proxy import DnsProxy
from service.policy_manager import PolicyManager


class FakeUpstream(asyncio.DatagramProtocol):
    def __init__(self):
        self.received = []

    def connection_made(self, t):
        self.t = t

    def datagram_received(self, data, addr):
        self.received.append(data)
        req = DNSRecord.parse(data)
        r = req.reply()
        if req.q.qtype == QTYPE.A:
            r.add_answer(RR(req.q.qname, QTYPE.A, ttl=120, rdata=A("203.0.113.9")))
        self.t.sendto(r.pack(), addr)


def policy_mgr(tmp_path, store, clock, notices, audit, domains):
    p = tmp_path / "d.json"
    p.write_text(json.dumps({"quota": {"weekday_min": 90, "weekend_min": 90, "groups": {}},
                             "schedule": ["1" * 48] * 7, "apps": {"block": [], "allow": [], "group_of": {}},
                             "domains": domains}))
    return PolicyManager(store, clock, str(p), notices, audit.add)


async def ask(port, name, qtype="A", udp=True, host="127.0.0.1"):
    data = DNSRecord.question(name, qtype).pack()
    loop = asyncio.get_running_loop()
    if udp:
        class P(asyncio.DatagramProtocol):
            def __init__(s):
                s.fut = loop.create_future()
            def connection_made(s, t):
                t.sendto(data)
            def datagram_received(s, d, a):
                s.fut.set_result(d)
        t, p = await loop.create_datagram_endpoint(P, remote_addr=(host, port))
        try:
            return DNSRecord.parse(await asyncio.wait_for(p.fut, 3))
        finally:
            t.close()
    r, w = await asyncio.open_connection(host, port)
    w.write(struct.pack("!H", len(data)) + data)
    (n,) = struct.unpack("!H", await r.readexactly(2))
    out = DNSRecord.parse(await r.readexactly(n))
    w.close()
    return out


def scenario(tmp_path, store, clock, notices, audit, events, domains, body):
    async def main():
        loop = asyncio.get_running_loop()
        up, proto = await loop.create_datagram_endpoint(FakeUpstream, local_addr=("127.0.0.1", 0))
        upport = up.get_extra_info("sockname")[1]
        pm = policy_mgr(tmp_path, store, clock, notices, audit, domains)
        cats = load_categories("data/categories.csv")
        proxy = DnsProxy(pm, cats, events, notices, [f"127.0.0.1:{upport}"], port=0, clock=clock)
        await proxy.start()
        try:
            await body(proxy, proto)
        finally:
            await proxy.stop()
            up.close()
    asyncio.run(main())


BASE = {"block": [], "allow": [], "block_categories": ["inappropriate"], "safesearch": True, "block_doh": True}


def test_blocked_domain_zero_ip_event_and_single_notice(tmp_path, store, clock, notices, audit, events):
    async def body(proxy, up):
        for _ in range(3):
            r = await ask(proxy.port, "blocked-sim-01.example")
            assert str(r.rr[0].rdata) == "0.0.0.0"
        assert up.received == []
    scenario(tmp_path, store, clock, notices, audit, events, BASE, body)
    kinds = [n["kind"] for n in notices.drain() if n["kind"] != "fallback"]
    assert kinds == ["blocked_domain"]
    assert [e["type"] for e in store.pending_events() if e["type"] == "blocked_domain"] == ["blocked_domain"]


def test_ipv6_loopback_is_filtered_too(tmp_path, store, clock, notices, audit, events):
    async def body(proxy, up):
        for udp in (True, False):
            r = await ask(proxy.port, "blocked-sim-01.example", udp=udp, host="::1")
            assert str(r.rr[0].rdata) == "0.0.0.0"
    scenario(tmp_path, store, clock, notices, audit, events, BASE, body)


def test_canary_nxdomain(tmp_path, store, clock, notices, audit, events):
    async def body(proxy, up):
        r = await ask(proxy.port, "use-application-dns.net")
        assert r.header.rcode == 3
    scenario(tmp_path, store, clock, notices, audit, events, BASE, body)


def test_safesearch_cname_with_a(tmp_path, store, clock, notices, audit, events):
    async def body(proxy, up):
        r = await ask(proxy.port, "www.google.com")
        types = [QTYPE[x.rtype] for x in r.rr]
        assert types[0] == "CNAME" and "A" in types
        assert str(r.rr[0].rdata).rstrip(".") == "forcesafesearch.google.com"
    scenario(tmp_path, store, clock, notices, audit, events, BASE, body)


def test_forward_then_cache(tmp_path, store, clock, notices, audit, events):
    async def body(proxy, up):
        r1 = await ask(proxy.port, "school.example")
        r2 = await ask(proxy.port, "school.example")
        assert str(r1.rr[0].rdata) == str(r2.rr[0].rdata) == "203.0.113.9"
        assert len(up.received) == 1
        assert [e["type"] for e in store.pending_events()].count("domain_query") == 1
    scenario(tmp_path, store, clock, notices, audit, events, BASE, body)


def test_garbage_does_not_kill_and_tcp_works(tmp_path, store, clock, notices, audit, events):
    async def body(proxy, up):
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.sendto(b"\x00\x01garbage", ("127.0.0.1", proxy.port))
        s.close()
        r = await ask(proxy.port, "tcp.example", udp=False)
        assert str(r.rr[0].rdata) == "203.0.113.9"
    scenario(tmp_path, store, clock, notices, audit, events, BASE, body)


def test_upstream_down_gives_servfail(tmp_path, store, clock, notices, audit, events):
    async def body(proxy, up):
        proxy.upstreams[:] = ["127.0.0.1:9"]
        r = await ask(proxy.port, "x.example")
        assert r.header.rcode == 2
    scenario(tmp_path, store, clock, notices, audit, events, BASE, body)


def test_paused_forwards_blocked_names_without_events(tmp_path, store, clock, notices, audit, events):
    async def body(proxy, up):
        proxy.paused = lambda: True
        r = await ask(proxy.port, "blocked-sim-01.example")
        assert str(r.rr[0].rdata) == "203.0.113.9"
        assert (await ask(proxy.port, "use-application-dns.net")).header.rcode == 3
        r = await ask(proxy.port, "www.google.com")
        assert QTYPE[r.rr[0].rtype] == "A"
    scenario(tmp_path, store, clock, notices, audit, events, BASE, body)
    assert not [e for e in store.pending_events() if e["type"] == "blocked_domain"]
    assert [n["kind"] for n in notices.drain() if n["kind"] == "blocked_domain"] == []


def test_blocked_events_aggregated_per_minute(tmp_path, store, clock, notices, audit, events):
    async def body(proxy, up):
        for _ in range(50):
            await ask(proxy.port, "blocked-sim-01.example")
    scenario(tmp_path, store, clock, notices, audit, events, BASE, body)
    assert len([e for e in store.pending_events(1000) if e["type"] == "blocked_domain"]) == 1


def test_safesearch_non_address_qtype_is_empty_and_failure_is_servfail(tmp_path, store, clock, notices,
                                                                        audit, events):
    async def body(proxy, up):
        r = await ask(proxy.port, "www.google.com", "HTTPS")
        assert r.header.rcode == 0 and r.rr == [] and up.received == []
        proxy.upstreams[:] = ["127.0.0.1:9"]
        r = await ask(proxy.port, "www.bing.com")
        assert r.header.rcode == 2
    scenario(tmp_path, store, clock, notices, audit, events, BASE, body)


def test_spoofed_reply_with_wrong_txid_ignored(tmp_path, store, clock, notices, audit, events):
    class Spoofer(FakeUpstream):
        def datagram_received(self, data, addr):
            req = DNSRecord.parse(data)
            bad = req.reply()
            bad.header.id = (req.header.id + 1) % 65536
            bad.add_answer(RR(req.q.qname, QTYPE.A, ttl=300, rdata=A("198.51.100.66")))
            self.t.sendto(bad.pack(), addr)
            super().datagram_received(data, addr)

    async def main():
        loop = asyncio.get_running_loop()
        up, proto = await loop.create_datagram_endpoint(Spoofer, local_addr=("127.0.0.1", 0))
        pm = policy_mgr(tmp_path, store, clock, notices, audit, BASE)
        proxy = DnsProxy(pm, {}, events, notices, [f"127.0.0.1:{up.get_extra_info('sockname')[1]}"], port=0,
                         clock=clock)
        await proxy.start()
        try:
            r = await ask(proxy.port, "school.example")
            assert str(r.rr[0].rdata) == "203.0.113.9"
        finally:
            await proxy.stop()
            up.close()
    asyncio.run(asyncio.wait_for(main(), 10))


def test_limited_category_is_counted_and_answers_have_short_ttl(tmp_path, store, clock, notices, audit, events):
    limited = {**BASE, "limit_categories": ["social"]}

    async def body(proxy, up):
        assert proxy.web_groups() == set()
        r = await ask(proxy.port, "www.facebook.com")
        assert r.rr and all(x.ttl <= 60 for x in r.rr)
        assert proxy.web_groups() == {"social"}
        proxy.blocked_groups = lambda: {"social"}
        r = await ask(proxy.port, "www.facebook.com")
        assert str(r.rr[0].rdata) == "0.0.0.0"
        assert any("hết giờ" in n["message"] for n in notices.drain())
    scenario(tmp_path, store, clock, notices, audit, events, limited, body)


def test_safesearch_target_without_ipv6_is_an_empty_answer_not_an_error(tmp_path, store, clock, notices, audit,
                                                                        events):
    async def body(proxy, up):
        r = await ask(proxy.port, "duckduckgo.com", "AAAA")  # the fake upstream has only A records
        assert r.header.rcode == 0
        assert [(QTYPE[x.rtype], str(x.rdata).rstrip(".")) for x in r.rr] == [("CNAME", "safe.duckduckgo.com")]
        proxy.upstreams[:] = ["127.0.0.1:9"]
        assert (await ask(proxy.port, "www.bing.com", "AAAA")).header.rcode == 2  # no answer at all: still closed
    scenario(tmp_path, store, clock, notices, audit, events, BASE, body)
