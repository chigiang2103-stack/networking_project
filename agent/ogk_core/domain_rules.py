"""DNS decision order (spec 4.1): exempt, canary, DoH, allow, block/category/used-up limited
category, SafeSearch, forward. Blocking comes before SafeSearch so that blocking a group also
blocks its SafeSearch sites (youtube.com is "entertainment"); allow still beats block."""
import csv
import re
from dataclasses import dataclass

from .exempt import is_exempt

CANARY = "use-application-dns.net"
DOH_ENDPOINTS = {"dns.google", "cloudflare-dns.com", "mozilla.cloudflare-dns.com", "one.one.one.one",
                 "dns.quad9.net", "doh.opendns.com", "dns.adguard.com", "dns.nextdns.io",
                 "doh.cleanbrowsing.org"}
SAFESEARCH = {
    **dict.fromkeys(["www.bing.com", "bing.com", "cn.bing.com"], "strict.bing.com"),
    **dict.fromkeys(["youtube.com", "www.youtube.com", "m.youtube.com", "youtubei.googleapis.com",
                     "youtube.googleapis.com", "www.youtube-nocookie.com"], "restrict.youtube.com"),
    **dict.fromkeys(["duckduckgo.com", "www.duckduckgo.com"], "safe.duckduckgo.com"),
}
# google.<every country>: google.vn, google.de, google.co.jp, google.com.vn … (search hosts only, not mail. or docs.)
_GOOGLE = re.compile(r"(www\.)?google\.(com|cat|[a-z]{2}|com?\.[a-z]{2})")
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


def decide(qname: str, policy_body: dict, categories: dict[str, str],
           blocked_groups: frozenset[str] | set[str] = frozenset()) -> Decision:
    q = qname.lower().rstrip(".")
    d = policy_body["domains"]
    cat = _category(q, categories)
    if is_exempt(q):
        return Decision("forward")
    if q == CANARY:
        return Decision("nxdomain", reason="Chặn DNS mã hóa")
    if d.get("block_doh") and (_in(q, DOH_ENDPOINTS) or cat == "doh"):
        return Decision("nxdomain", category="doh", reason="Chặn DNS mã hóa")
    if not _in(q, {x.lower() for x in d.get("allow", [])}):
        if _in(q, {x.lower() for x in d.get("block", [])}):
            return Decision("block", category=cat, reason="Phụ huynh đã chặn trang này")
        if cat in d.get("block_categories", []):
            return Decision("block", category=cat,
                            reason=f"Trang này thuộc nhóm {CATEGORY_LABELS.get(cat, cat)}")
        if cat in d.get("limit_categories", []) and cat in blocked_groups:
            return Decision("block", category=cat,
                            reason=f"Hôm nay nhóm {CATEGORY_LABELS.get(cat, cat)} đã hết giờ hoặc đang ngoài giờ")
    safe = "forcesafesearch.google.com" if _GOOGLE.fullmatch(q) else SAFESEARCH.get(q)
    if d.get("safesearch") and safe:  # also for allowed names: allow ≠ unfiltered
        return Decision("cname", target=safe, category=cat)
    return Decision("forward", category=cat)
