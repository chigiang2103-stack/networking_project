"""DNS decision order (spec 4.1): exempt, canary, DoH, SafeSearch, allow, block/category, forward."""
import csv
from dataclasses import dataclass

from .exempt import is_exempt

CANARY = "use-application-dns.net"
DOH_ENDPOINTS = {"dns.google", "cloudflare-dns.com", "mozilla.cloudflare-dns.com", "one.one.one.one",
                 "dns.quad9.net", "doh.opendns.com", "dns.adguard.com", "dns.nextdns.io",
                 "doh.cleanbrowsing.org"}
SAFESEARCH = {
    **dict.fromkeys(["google.com", "www.google.com", "google.com.vn", "www.google.com.vn"],
                    "forcesafesearch.google.com"),
    **dict.fromkeys(["www.bing.com", "bing.com"], "strict.bing.com"),
    **dict.fromkeys(["youtube.com", "www.youtube.com", "m.youtube.com", "youtubei.googleapis.com",
                     "youtube.googleapis.com", "www.youtube-nocookie.com"], "restrict.youtube.com"),
    **dict.fromkeys(["duckduckgo.com", "www.duckduckgo.com"], "safe.duckduckgo.com"),
}
CATEGORY_LABELS = {"education": "Giáo dục", "entertainment": "Giải trí", "social": "Mạng xã hội",
                   "game": "Trò chơi", "inappropriate": "Nội dung không phù hợp",
                   "uncategorized": "Chưa phân loại", "vpn_proxy": "VPN/Proxy",
                   "doh": "DNS mã hóa"}


@dataclass
class Decision:
    action: str  # "forward" | "block" | "nxdomain" | "cname"
    target: str | None = None
    category: str | None = None
    reason: str | None = None


def load_categories(csv_path) -> dict[str, str]:
    with open(csv_path, encoding="utf-8", newline="") as f:
        return {r["domain"].strip().lower(): r["category"].strip() for r in csv.DictReader(f)}


def _suffixes(q: str):
    labels = q.split(".")
    return (".".join(labels[i:]) for i in range(len(labels)))


def _in(q: str, entries) -> bool:
    return any(s in entries for s in _suffixes(q))


def _category(q: str, categories: dict[str, str]) -> str | None:
    return next((categories[s] for s in _suffixes(q) if s in categories), None)


def decide(qname: str, policy_body: dict, categories: dict[str, str]) -> Decision:
    q = qname.lower().rstrip(".")
    d = policy_body["domains"]
    cat = _category(q, categories)
    if is_exempt(q):
        return Decision("forward")
    if q == CANARY:
        return Decision("nxdomain", reason="Chặn DNS mã hóa")
    if d.get("block_doh") and (_in(q, DOH_ENDPOINTS) or cat == "doh"):
        return Decision("nxdomain", category="doh", reason="Chặn DNS mã hóa")
    if d.get("safesearch") and q in SAFESEARCH:
        return Decision("cname", target=SAFESEARCH[q], category=cat)
    if _in(q, {x.lower() for x in d.get("allow", [])}):
        return Decision("forward", category=cat)
    if _in(q, {x.lower() for x in d.get("block", [])}):
        return Decision("block", category=cat, reason="Phụ huynh đã chặn trang này")
    if cat in d.get("block_categories", []):
        return Decision("block", category=cat,
                        reason=f"Trang này thuộc nhóm {CATEGORY_LABELS.get(cat, cat)}")
    return Decision("forward", category=cat)
