"""NT6: hardcoded never-blocked suffixes (not part of the signed policy)."""
EXEMPT_SUFFIXES = ("edu.vn", "tongdai111.vn", "moet.gov.vn")


def is_exempt(qname: str) -> bool:
    q = qname.lower().rstrip(".")
    return any(q == s or q.endswith("." + s) for s in EXEMPT_SUFFIXES)
