import csv
import json
from pathlib import Path

import pytest

from ogk_core.domain_rules import decide, load_categories

DATA = Path(__file__).parents[2] / "data"
CATS = load_categories(DATA / "categories.csv")
VALID = {"education", "entertainment", "social", "game", "inappropriate", "uncategorized", "vpn_proxy", "doh"}


def pol(**kw):
    d = {"block": [], "allow": [], "block_categories": [], "safesearch": True, "block_doh": True}
    d.update(kw)
    return {"domains": d}


def test_subdomain_matches_suffix_rule():
    p = pol(block=["tiktok.com"])
    assert decide("a.b.TikTok.com.", p, CATS).action == "block"
    assert decide("nottiktok.com", p, CATS).action == "forward"


def test_exempt_beats_block():
    assert decide("abc.edu.vn", pol(block=["abc.edu.vn", "edu.vn"]), CATS).action == "forward"


def test_canary_is_nxdomain():
    assert decide("use-application-dns.net", pol(block_doh=False), CATS).action == "nxdomain"


def test_doh_nxdomain_when_enabled_forward_when_disabled():
    assert decide("dns.google", pol(), CATS).action == "nxdomain"
    assert decide("x.cloudflare-dns.com", pol(), CATS).action == "nxdomain"
    assert decide("dns.google", pol(block_doh=False), CATS).action == "forward"


@pytest.mark.parametrize("q,target", [("www.google.com", "forcesafesearch.google.com"),
                                      ("bing.com", "strict.bing.com"),
                                      ("m.youtube.com", "restrict.youtube.com"),
                                      ("duckduckgo.com", "safe.duckduckgo.com")])
def test_safesearch_cname(q, target):
    d = decide(q, pol(), CATS)
    assert (d.action, d.target) == ("cname", target)
    assert decide(q, pol(safesearch=False), CATS).action == "forward"


def test_allow_beats_block_categories():
    p = pol(block_categories=["social"], allow=["facebook.com"])
    assert decide("www.facebook.com", p, CATS).action == "forward"
    assert decide("www.instagram.com", p, CATS).action == "block"


def test_block_category_gives_vietnamese_reason():
    d = decide("tiktok.com", pol(block_categories=["social"]), CATS)
    assert d.action == "block" and d.category == "social" and d.reason == "Trang này thuộc nhóm Mạng xã hội"


def test_uncategorized_forwards():
    assert decide("some-random-site.org", pol(block_categories=["social", "game"]), CATS).action == "forward"


def test_acceptance_testset_matches_expected_100_percent():
    p = pol(block_categories=["social", "game", "inappropriate", "vpn_proxy"])
    rows = list(csv.DictReader(open(DATA / "testset_domains.csv", encoding="utf-8")))
    counts = {}
    for r in rows:
        counts[r["group"]] = counts.get(r["group"], 0) + 1
        got = decide(r["domain"], p, CATS).action
        want = {"allow": "forward"}.get(r["expected"], r["expected"])
        assert got == want, r
    assert counts == {"education": 20, "entertainment": 10, "social": 8, "game": 7, "doh": 5,
                      "simulated_blocked": 10}
    assert all(r["domain"].endswith(".example") for r in rows if r["group"] == "simulated_blocked")


def test_shipped_default_policy_blocks_at_least_95_percent_without_false_positives():
    p = json.loads((DATA / "default_policy.json").read_text(encoding="utf-8"))
    rows = list(csv.DictReader(open(DATA / "testset_domains.csv", encoding="utf-8")))
    must_stop = [r for r in rows if r["expected"] != "allow"]
    stopped = [r for r in must_stop if decide(r["domain"], p, CATS).action in ("block", "nxdomain")]
    assert len(stopped) / len(must_stop) >= 0.95
    wrongly_stopped = [r["domain"] for r in rows if r["expected"] == "allow"
                       and decide(r["domain"], p, CATS).action in ("block", "nxdomain")]
    assert wrongly_stopped == []


def test_categories_csv_quality():
    rows = list(csv.DictReader(open(DATA / "categories.csv", encoding="utf-8")))
    assert len(rows) >= 200
    assert {r["category"] for r in rows} <= VALID
    doms = [r["domain"] for r in rows]
    assert len(set(doms)) == len(doms)
    inapp = [r["domain"] for r in rows if r["category"] == "inappropriate"]
    assert len(inapp) >= 15 and all(d.endswith(".example") for d in inapp)
    assert sum(r["category"] == "education" for r in rows) >= 60


def test_blocking_a_group_also_blocks_its_safesearch_site():
    # youtube.com is "entertainment": SafeSearch must not be a way around a blocked group
    assert decide("www.youtube.com", pol(block_categories=["entertainment"]), CATS).action == "block"
    assert decide("www.youtube.com", pol(block_categories=["entertainment"], allow=["youtube.com"]), CATS).action == "cname"
    assert decide("www.youtube.com", pol(), CATS).action == "cname"


def test_limited_category_blocks_only_when_its_budget_is_used_up():
    p = pol(limit_categories=["entertainment"])
    assert decide("youtube.com", p, CATS).action == "cname"
    d = decide("youtube.com", p, CATS, {"entertainment"})
    assert d.action == "block" and "hết giờ" in d.reason
    assert decide("youtube.com", pol(), CATS, {"entertainment"}).action == "cname"  # not limited


@pytest.mark.parametrize("q,target", [
    ("www.google.co.jp", "forcesafesearch.google.com"), ("google.com.sg", "forcesafesearch.google.com"),
    ("www.google.de", "forcesafesearch.google.com"), ("www.google.cat", "forcesafesearch.google.com"),
    ("cn.bing.com", "strict.bing.com")])
def test_safesearch_covers_every_country_domain(q, target):
    d = decide(q, pol(), CATS)
    assert (d.action, d.target) == ("cname", target)


@pytest.mark.parametrize("q", ["mail.google.com", "docs.google.com", "google.evil.com", "notgoogle.de",
                               "www.google.com.evil.vn", "forcesafesearch.google.com"])
def test_safesearch_leaves_other_names_alone(q):
    assert decide(q, pol(), CATS).action == "forward"
