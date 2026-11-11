"""F3: event construction and domain_query aggregation (privacy: eTLD+1 only, never full URLs)."""
import uuid
from datetime import datetime

import tldextract

EVENT_TYPES = ("app_start", "app_stop", "domain_query", "blocked_app", "blocked_domain",
               "quota_warning", "locked", "unlock_request", "override_granted")
WINDOW_SEC = 300
_EPOCH = datetime(1970, 1, 1)
_extract = tldextract.TLDExtract(suffix_list_urls=(), cache_dir=None)  # bundled snapshot, offline


def new_event(type: str, subject: str, ts: datetime, duration_sec: int | None = None,
              policy_id: int | None = None) -> dict:
    """Build an event dict with a fresh idem_key. ts is naive UTC and is serialised as ISO 'Z'."""
    if type not in EVENT_TYPES:
        raise ValueError(f"unknown event type: {type}")
    if "/" in subject or ":" in subject:
        raise ValueError("subject must be a bare name or domain, not a URL")
    return {"idem_key": str(uuid.uuid4()), "type": type, "subject": subject,
            "ts": ts.isoformat(timespec="seconds") + "Z", "duration_sec": duration_sec,
            "policy_id": policy_id}


def registrable_domain(qname: str) -> str:
    q = qname.lower().rstrip(".")
    return _extract(q).top_domain_under_public_suffix or q


class DomainQueryAggregator:
    """One domain_query event per (eTLD+1, 5-minute window)."""

    def __init__(self):
        self._window = None
        self._seen: set[str] = set()

    def seen(self, qname: str, now: datetime) -> dict | None:
        window = int((now - _EPOCH).total_seconds() // WINDOW_SEC)
        if window != self._window:
            self._window, self._seen = window, set()
        d = registrable_domain(qname)
        if d in self._seen:
            return None
        self._seen.add(d)
        return new_event("domain_query", d, now)
