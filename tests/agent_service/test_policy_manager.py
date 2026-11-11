import json

from svc_helpers import PUB_B64, signed
from service.policy_manager import PolicyManager

DEF = {"quota": {"weekday_min": 90, "weekend_min": 120, "groups": {}}, "schedule": ["1" * 48] * 7,
       "apps": {"block": [], "allow": [], "group_of": {}},
       "domains": {"block": [], "allow": [], "block_categories": ["inappropriate"], "safesearch": True,
                   "block_doh": True}}


def mk(tmp_path, store, clock, notices, audit):
    p = tmp_path / "d.json"
    p.write_text(json.dumps(DEF))
    store.set_secret("policy_pubkey", PUB_B64)
    return PolicyManager(store, clock, str(p), notices, audit.add)


def test_apply_good_then_stale_version_and_bad_signature_rejected(tmp_path, store, clock, notices, audit):
    pm = mk(tmp_path, store, clock, notices, audit)
    body, sig = signed(2)
    assert pm.apply(body, sig) and pm.version == 2
    assert not pm.apply(*signed(2))           # not newer
    b3, s3 = signed(3)
    assert not pm.apply(b3, sig)              # wrong signature
    assert not pm.apply(*signed(4, child_id=9))  # other child
    assert pm.version == 2 and audit.drain() == []
    assert store.load_policy()[0] == 2
    assert pm.effective()["quota"]["weekday_min"] == 60


def test_fallback_after_7_days_notice_and_audit_once(tmp_path, store, clock, fc, notices, audit):
    pm = mk(tmp_path, store, clock, notices, audit)
    pm.apply(*signed(2))
    assert not pm.fallback and pm.effective()["version"] == 2
    fc.advance(8 * 86400)
    for _ in range(3):
        assert pm.effective()["version"] == 0
    assert pm.fallback
    assert [n["kind"] for n in notices.drain()] == ["fallback"]
    assert [a for a, _ in audit.drain()] == ["policy_fallback"]
    # a new policy ends the fallback; falling back again would announce again
    new_issue = (clock.now()).isoformat(timespec="seconds") + "Z"
    assert pm.apply(*signed(3, issued=new_issue)) and not pm.effective()["version"] == 0
