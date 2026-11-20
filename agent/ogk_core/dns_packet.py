"""DNS wire helpers (dnslib)."""
import ipaddress

from dnslib import AAAA, CNAME, QTYPE, RCODE, RR, A, DNSRecord

TTL = 60


def parse_query(data: bytes) -> tuple[DNSRecord, str, str]:
    """Return (record, normalised qname, qtype name). Raises on malformed packets."""
    rec = DNSRecord.parse(data)
    q = rec.q
    return rec, str(q.qname).lower().rstrip("."), QTYPE[q.qtype]


def build_blocked(request: DNSRecord) -> bytes:
    """A -> 0.0.0.0, AAAA -> ::, anything else -> empty NOERROR."""
    reply = request.reply()
    t = request.q.qtype
    if t == QTYPE.A:
        reply.add_answer(RR(request.q.qname, QTYPE.A, ttl=TTL, rdata=A("0.0.0.0")))
    elif t == QTYPE.AAAA:
        reply.add_answer(RR(request.q.qname, QTYPE.AAAA, ttl=TTL, rdata=AAAA("::")))
    return reply.pack()


def build_nxdomain(request: DNSRecord) -> bytes:
    reply = request.reply()
    reply.header.rcode = RCODE.NXDOMAIN
    return reply.pack()


def build_cname(request: DNSRecord, target: str, addresses: list[str]) -> bytes:
    """CNAME qname->target plus the target's A/AAAA records."""
    reply = request.reply()
    reply.add_answer(RR(request.q.qname, QTYPE.CNAME, ttl=TTL, rdata=CNAME(target)))
    for a in addresses:
        v6 = ipaddress.ip_address(a).version == 6
        reply.add_answer(RR(target, QTYPE.AAAA if v6 else QTYPE.A, ttl=TTL,
                            rdata=AAAA(a) if v6 else A(a)))
    return reply.pack()


def extract_addresses(response: bytes) -> list[str]:
    return [str(r.rdata) for r in DNSRecord.parse(response).rr if r.rtype in (QTYPE.A, QTYPE.AAAA)]


def cap_ttl(response: bytes, ttl: int) -> bytes:
    """Same answer with every TTL lowered to at most `ttl` seconds."""
    r = DNSRecord.parse(response)
    for rr in r.rr:
        rr.ttl = min(rr.ttl, ttl)
    return r.pack()


def min_ttl(response: bytes) -> int:
    """Smallest answer TTL; 0 if no answers."""
    return min((r.ttl for r in DNSRecord.parse(response).rr), default=0)
