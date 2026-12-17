from datetime import datetime

import pytest
from dnslib import QTYPE, RCODE, DNSRecord

from ogk_core import dns_packet as dp
from ogk_core.events import EVENT_TYPES, DomainQueryAggregator, new_event, registrable_domain

T = datetime(2026, 11, 11, 8, 0, 0)


def test_unknown_event_type_rejected():
    with pytest.raises(ValueError):
        new_event("clock_tamper", "x", T)
    assert len(EVENT_TYPES) == 9


@pytest.mark.parametrize("s", ["https://a.com/x", "a.com/path", "host:80"])
def test_subject_with_url_chars_rejected(s):
    with pytest.raises(ValueError):
        new_event("domain_query", s, T)


def test_new_event_has_unique_idem_key():
    a, b = new_event("app_start", "game.exe", T), new_event("app_start", "game.exe", T)
    assert a["idem_key"] != b["idem_key"] and a["ts"] == "2026-11-11T08:00:00Z"


def test_registrable_domain_offline():
    assert registrable_domain("A.B.Example.co.uk.") == "example.co.uk"
    assert registrable_domain("www.tiktok.com") == "tiktok.com"
    assert registrable_domain("localhost") == "localhost"


def test_aggregator_merges_within_5min_then_replays():
    ag = DomainQueryAggregator()
    e = ag.seen("a.tiktok.com", datetime(2026, 11, 11, 8, 0, 10))
    assert e["type"] == "domain_query" and e["subject"] == "tiktok.com"
    assert ag.seen("b.tiktok.com", datetime(2026, 11, 11, 8, 4, 59)) is None
    assert ag.seen("other.org", datetime(2026, 11, 11, 8, 4, 59)) is not None
    assert ag.seen("tiktok.com", datetime(2026, 11, 11, 8, 5, 0)) is not None


def q(name, t="A"):
    return DNSRecord.question(name, t).pack()


def test_parse_query():
    rec, name, t = dp.parse_query(q("WWW.Example.com.", "AAAA"))
    assert (name, t) == ("www.example.com", "AAAA")


def test_blocked_a_and_aaaa():
    r = DNSRecord.parse(dp.build_blocked(dp.parse_query(q("x.example"))[0]))
    assert [str(x.rdata) for x in r.rr] == ["0.0.0.0"] and r.rr[0].ttl == 60
    r = DNSRecord.parse(dp.build_blocked(dp.parse_query(q("x.example", "AAAA"))[0]))
    assert [str(x.rdata) for x in r.rr] == ["::"]
    r = DNSRecord.parse(dp.build_blocked(dp.parse_query(q("x.example", "TXT"))[0]))
    assert r.rr == [] and r.header.rcode == RCODE.NOERROR


def test_nxdomain():
    r = DNSRecord.parse(dp.build_nxdomain(dp.parse_query(q("x.example"))[0]))
    assert r.header.rcode == RCODE.NXDOMAIN


def test_cname_has_cname_and_a_records():
    raw = dp.build_cname(dp.parse_query(q("www.google.com"))[0], "forcesafesearch.google.com",
                         ["216.239.38.120", "2001:db8::1"])
    r = DNSRecord.parse(raw)
    assert [x.rtype for x in r.rr] == [QTYPE.CNAME, QTYPE.A, QTYPE.AAAA]
    assert dp.extract_addresses(raw) == ["216.239.38.120", "2001:db8::1"]
    assert dp.min_ttl(raw) == 60
