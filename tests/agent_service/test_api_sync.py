import asyncio
import datetime
import hashlib
import json

import httpx
import pytest
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import NameOID

from ogk_core.screentime import ScreenTime
from svc_helpers import PUB_B64, signed
from service.api_client import ApiClient, ApiError, PinMismatch, spki_sha256_of
from service.commands import CommandHandler
from service.config import AgentConfig
from service.enrollment import enroll
from service.policy_manager import PolicyManager
from service.sync import SyncLoop

CFG = AgentConfig("https://ogk.test", "00", "ca.pem", "d", "data")


def mkclient(handler):
    return httpx.AsyncClient(transport=httpx.MockTransport(handler), base_url="https://ogk.test")


def test_spki_matches_independent_computation():
    key = ec.generate_private_key(ec.SECP256R1())
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "ogk.test")])
    now = datetime.datetime(2026, 1, 1)
    cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key())
            .serial_number(1).not_valid_before(now).not_valid_after(now + datetime.timedelta(days=9))
            .sign(key, hashes.SHA256()))
    der = cert.public_bytes(serialization.Encoding.DER)
    spki = key.public_key().public_bytes(serialization.Encoding.DER,
                                         serialization.PublicFormat.SubjectPublicKeyInfo)
    assert spki_sha256_of(der) == hashlib.sha256(spki).hexdigest()


def test_pin_mismatch_sends_nothing(store):
    sent = []

    async def bad_pin():
        raise PinMismatch("x")

    async def go():
        api = ApiClient(CFG, store, mkclient(lambda r: sent.append(r) or httpx.Response(200, json={})),
                        pin_check=bad_pin)
        api.access = "a"
        with pytest.raises(PinMismatch):
            await api.heartbeat({})
    asyncio.run(go())
    assert sent == []


def test_401_refreshes_once_then_retries(store):
    calls = []

    def h(r):
        calls.append((r.url.path, r.headers.get("authorization")))
        if r.url.path == "/api/device/token/refresh":
            return httpx.Response(200, json={"access_token": "new", "refresh_token": "r2"})
        if r.headers.get("authorization") == "Bearer old":
            return httpx.Response(401)
        return httpx.Response(200, json={"version": 1, "body": {}, "signature": "s"})

    async def go():
        store.set_secret("refresh_token", "r1")
        api = ApiClient(CFG, store, mkclient(h))
        api.access = "old"
        await api.get_policy()
        assert store.get_secret("refresh_token") == "r2" and not api.revoked
    asyncio.run(go())
    assert [c[0] for c in calls] == ["/api/device/policy", "/api/device/token/refresh", "/api/device/policy"]


def test_refresh_failure_marks_revoked(store):
    def h(r):
        return httpx.Response(401, json={"detail": "invalid"})

    async def go():
        store.set_secret("refresh_token", "r1")
        api = ApiClient(CFG, store, mkclient(h))
        api.access = "old"
        with pytest.raises(Exception):
            await api.heartbeat({})
        assert api.revoked
    asyncio.run(go())


class Server:
    def __init__(self):
        self.latest = 0
        self.server_time = "2026-11-11T03:00:00Z"
        self.commands = []
        self.replies = []
        self.events_status = 200
        self.event_batches = []
        self.audits = []
        self.hb = []
        self.policy = None
        self.requests = []
        self.elsewhere = None

    def __call__(self, r):
        p = r.url.path
        body = json.loads(r.content) if r.content else None
        if p == "/api/device/heartbeat":
            self.hb.append(body)
            return httpx.Response(200, json={"latest_version": self.latest, "server_time": self.server_time,
                                             "commands": self.commands, "replies": self.replies,
                                             **({"elsewhere": self.elsewhere} if self.elsewhere else {})})
        if p == "/api/device/policy":
            b, s = self.policy
            return httpx.Response(200, json={"version": b["version"], "body": b, "signature": s})
        if p == "/api/device/events":
            if self.events_status != 200:
                return httpx.Response(self.events_status)
            self.event_batches.append(body["events"])
            return httpx.Response(200, json={"accepted": len(body["events"]), "duplicates": 0})
        if p == "/api/device/audit":
            self.audits.append(body)
            return httpx.Response(204)
        if p == "/api/device/requests":
            self.requests.append(body)
            return httpx.Response(200, json={"id": 1})
        return httpx.Response(404)


@pytest.fixture
def syncenv(tmp_path, store, clock, notices, audit, events):
    srv = Server()
    store.set_secret("policy_pubkey", PUB_B64)
    p = tmp_path / "d.json"
    p.write_text(json.dumps({"quota": {"weekday_min": 90, "weekend_min": 90, "groups": {}},
                             "schedule": ["1" * 48] * 7, "apps": {"block": [], "allow": [], "group_of": {}},
                             "domains": {"block": [], "allow": [], "block_categories": [],
                                         "safesearch": False, "block_doh": False}}))
    pm = PolicyManager(store, clock, str(p), notices, audit.add)
    st = ScreenTime()
    cmds = CommandHandler(store, st, events)
    api = ApiClient(CFG, store, mkclient(srv))
    api.access = "tok"
    loop = SyncLoop(api, store, clock, pm, cmds, notices, audit, st, events)
    return srv, loop, pm, store, clock, notices, audit


def test_newer_policy_downloaded_and_stored(syncenv):
    srv, loop, pm, store, *_ = syncenv
    srv.policy = signed(2)
    srv.latest = 2
    asyncio.run(loop.run_once())
    assert pm.version == 2 and store.load_policy()[0] == 2 and loop.online


def test_bad_signature_keeps_old(syncenv):
    srv, loop, pm, *_ = syncenv
    srv.policy = signed(2)
    srv.latest = 2
    asyncio.run(loop.run_once())
    srv.policy = (signed(3)[0], signed(3)[1][::-1])
    srv.latest = 3
    asyncio.run(loop.run_once())
    assert pm.version == 2


def test_server_time_syncs_clock(syncenv):
    srv, loop, pm, store, clock, *_ = syncenv
    srv.server_time = "2026-11-11T03:00:00Z"
    asyncio.run(loop.run_once())
    assert abs((clock.now() - datetime.datetime(2026, 11, 11, 3, 0, 0)).total_seconds()) < 1


def test_clock_tamper_audited_once_per_10_min(syncenv, fc):
    srv, loop, pm, store, clock, notices, audit = syncenv
    fc.wall_dt -= datetime.timedelta(hours=3)  # user set the clock back
    asyncio.run(loop.run_once())
    asyncio.run(loop.run_once())
    assert [a["action"] for a in srv.audits] == ["clock_tamper"]
    assert srv.audits[0]["detail"]["skew_sec"] < -120


def test_duplicate_cmd_id_executes_once(syncenv):
    srv, loop, pm, store, clock, notices, audit = syncenv
    srv.commands = [{"cmd_id": 7, "type": "add_minutes", "minutes": 5}]
    asyncio.run(loop.run_once())
    asyncio.run(loop.run_once())
    assert loop.st.bonus_sec == 300
    assert [e["type"] for b in srv.event_batches for e in b].count("override_granted") == 1


def test_events_batches_of_100_and_retry_after_error(syncenv, events):
    srv, loop, pm, store, *_ = syncenv
    for i in range(250):
        events.record("app_start", f"a{i}.exe")
    srv.events_status = 500
    asyncio.run(loop.run_once())
    assert store.queue_len() == 250 and not loop.online
    srv.events_status = 200
    asyncio.run(loop.run_once())
    assert [len(b) for b in srv.event_batches] == [100, 100, 50] and store.queue_len() == 0
    assert srv.event_batches[0][0]["ts"].endswith("Z")


def test_replies_become_notice_once_and_queued_requests_resent(syncenv):
    srv, loop, pm, store, clock, notices, audit = syncenv
    srv.replies = [{"id": 4, "status": "approved", "reply": "Được nhé"}]
    store.add_request({"type": "more_time", "subject": "x", "minutes": 10})
    asyncio.run(loop.run_once())
    asyncio.run(loop.run_once())
    assert [n["kind"] for n in notices.drain() if n["kind"] == "reply"] == ["reply"]
    assert len(srv.requests) == 1 and store.list_requests() == []


def test_submit_request_offline_queues(syncenv):
    srv, loop, pm, store, *_ = syncenv
    loop.api._client = mkclient(lambda r: (_ for _ in ()).throw(httpx.ConnectError("down")))
    assert asyncio.run(loop.submit_request("more_time", "more_time", 15)) is True
    assert len(store.list_requests()) == 1
    assert "unlock_request" in [e["type"] for e in store.pending_events()]


def test_revoked_stops_sync_and_notifies(syncenv):
    srv, loop, pm, store, clock, notices, audit = syncenv
    loop.api.revoked = True
    asyncio.run(loop.run_once())
    assert srv.hb == [] and [n["kind"] for n in notices.drain()] == ["info"]


def _pair(adapter, tmp_path, monkeypatch, body, sig, device_id=5, status=200):
    """Run the real enroll() against a server that hands out this policy; return what it was sent."""
    import service.enrollment as en
    seen = {}

    def h(r):
        p = r.url.path
        if p == "/api/enroll":
            seen["body"] = json.loads(r.content)
            return httpx.Response(status, json={"device_id": device_id, "access_token": "a", "refresh_token": "r",
                                             "policy_pubkey": PUB_B64, "server_time": "2026-11-11T03:00:00Z"})
        return httpx.Response(200, json={"version": body["version"], "body": body, "signature": sig})

    monkeypatch.setattr(en, "ApiClient", lambda c, s: ApiClient(c, s, mkclient(h)))
    (tmp_path / "default_policy.json").write_text(open("data/default_policy.json").read())
    cfg = AgentConfig("https://ogk.test", "00", "ca.pem", adapter.data_dir(), str(tmp_path))
    asyncio.run(enroll(adapter, cfg, "ABCD-EFGH", "May-lab"))
    return seen


def test_enroll_stores_secrets_and_policy(adapter, tmp_path, monkeypatch):
    seen = _pair(adapter, tmp_path, monkeypatch, *signed(1))
    from service.store import Store
    s = Store(adapter)
    assert s.get_secret("device_id") == "5" and s.get_secret("refresh_token") == "r"
    assert s.load_policy()[0] == 1
    assert seen["body"]["fp_hash"] == hashlib.sha256(b"guid-1234ogk-fp-v1").hexdigest()


@pytest.mark.parametrize("version, child_id", [(3, 3), (1, 9)])  # server set up again; another child
def test_pairing_again_drops_rules_and_commands_of_the_old_pairing(adapter, tmp_path, monkeypatch, version, child_id):
    from service.store import Store
    _pair(adapter, tmp_path, monkeypatch, *signed(3, author="lần ghép cũ"))
    s = Store(adapter)
    s.mark_cmd(1)
    s.enqueue_event({"idem_key": "chua-gui"})
    s.close()
    _pair(adapter, tmp_path, monkeypatch, *signed(version, child_id=child_id, author="lần ghép mới"), device_id=6)
    s = Store(adapter)
    assert s.load_policy()[1]["author"] == "lần ghép mới" and s.get_secret("child_id") == str(child_id)
    assert not s.cmd_seen(1)  # the new server numbers its commands from 1 again
    assert s.queue_len() == 1  # events not sent yet are kept


def test_refused_code_keeps_the_rules_of_the_current_pairing(adapter, tmp_path, monkeypatch):
    from service.store import Store
    _pair(adapter, tmp_path, monkeypatch, *signed(3))
    with pytest.raises(ApiError):
        _pair(adapter, tmp_path, monkeypatch, *signed(1), status=400)
    s = Store(adapter)
    assert s.load_policy()[0] == 3 and s.get_secret("child_id") == "3" and s.get_secret("device_id") == "5"


def test_heartbeat_command_acked_in_next_heartbeat_and_not_rerun(syncenv):
    srv, loop, pm, store, *_ = syncenv
    srv.commands = [{"cmd_id": 11, "type": "add_minutes", "minutes": 5}]
    asyncio.run(loop.run_once())
    assert "acks" not in srv.hb[0]
    asyncio.run(loop.run_once())  # same id delivered again
    assert srv.hb[1]["acks"] == [11] and loop.st.bonus_sec == 300
    srv.commands = []
    asyncio.run(loop.run_once())
    assert "acks" not in srv.hb[2] or srv.hb[2]["acks"] == [11]
    asyncio.run(loop.run_once())
    assert "acks" not in srv.hb[-1]


def test_rejected_event_batch_dropped_not_stuck(syncenv, events):
    srv, loop, pm, store, *_ = syncenv
    events.record("app_start", "a.exe")
    srv.events_status = 422
    asyncio.run(loop.run_once())
    assert store.queue_len() == 0  # poisoned batch removed instead of retried forever


def test_bad_queued_request_does_not_block_events(syncenv, events):
    srv, loop, pm, store, *_ = syncenv
    store.add_request({"type": "more_time", "subject": "x", "minutes": 1})
    events.record("app_start", "a.exe")
    orig = srv.__call__

    def fake(r):
        if r.url.path == "/api/device/requests":
            return httpx.Response(422)
        return orig(r)
    loop.api._client = mkclient(fake)
    asyncio.run(loop.run_once())
    assert store.list_requests() == [] and store.queue_len() == 0


def test_server_error_on_requests_still_sends_events(syncenv, events):
    srv, loop, pm, store, *_ = syncenv
    store.add_request({"type": "more_time", "subject": "x", "minutes": 10})
    events.record("app_start", "a.exe")
    orig = srv.__call__
    loop.api._client = mkclient(lambda r: httpx.Response(500) if r.url.path.endswith("requests") else orig(r))
    asyncio.run(loop.run_once())
    assert len(store.list_requests()) == 1 and store.queue_len() == 0 and not loop.online


def test_commands_run_even_if_policy_download_fails(syncenv):
    srv, loop, pm, store, *_ = syncenv
    srv.latest = 9
    srv.policy = None  # server handler will raise on GET policy
    srv.commands = [{"cmd_id": 21, "type": "lock_now"}]
    asyncio.run(loop.run_once())
    assert loop.cmds.force_locked


def test_unknown_command_type_acked_not_resent(syncenv):
    srv, loop, *_ = syncenv
    srv.commands = [{"cmd_id": 31, "type": "reboot"}]
    asyncio.run(loop.run_once())
    asyncio.run(loop.run_once())
    assert srv.hb[1]["acks"] == [31]


def test_refresh_network_error_not_retried_and_not_revoked(store):
    calls = []

    def h(r):
        calls.append(r.url.path)
        raise httpx.ConnectError("lost")

    async def go():
        store.set_secret("refresh_token", "r1")
        api = ApiClient(CFG, store, mkclient(h))
        with pytest.raises(httpx.ConnectError):
            await api.refresh()
        assert not api.revoked and store.get_secret("refresh_token") == "r1"
    asyncio.run(go())
    assert calls == ["/api/device/token/refresh"]


def test_policy_changed_push_triggers_immediate_heartbeat(syncenv):
    srv, loop, pm, store, *_ = syncenv
    loop.interval = 100

    async def go():
        t = asyncio.create_task(loop.run())
        for _ in range(100):
            if srv.hb:
                break
            await asyncio.sleep(0.01)
        srv.policy = signed(2)
        await loop.on_policy_pushed()
        for _ in range(100):
            if len(srv.hb) >= 2:
                break
            await asyncio.sleep(0.01)
        t.cancel()
    asyncio.run(asyncio.wait_for(go(), 5))
    assert len(srv.hb) >= 2 and srv.hb[-1]["policy_version"] == 2


def test_heartbeat_reports_seconds_per_group(syncenv):
    srv, loop, *_ = syncenv
    loop.st.group_used = {"game": 125.7, "education": 40.0}
    asyncio.run(loop.run_once())
    assert srv.hb[-1]["groups_sec"] == {"game": 125, "education": 40}


def test_online_device_keeps_parent_rules_when_nobody_edits_them_for_7_days(syncenv, fc):
    srv, loop, pm, store, clock, *_ = syncenv
    srv.policy, srv.latest = signed(2), 2
    asyncio.run(loop.run_once())
    for day in range(1, 10):
        fc.advance(86400)
        srv.server_time = f"2026-11-{11 + day}T03:00:00Z"
        asyncio.run(loop.run_once())
    assert pm.effective()["version"] == 2 and not pm.fallback


def test_heartbeat_for_another_version_does_not_confirm_the_cached_one(syncenv, fc):
    srv, loop, pm, store, clock, *_ = syncenv
    srv.policy, srv.latest = signed(2), 2
    asyncio.run(loop.run_once())
    srv.policy, srv.latest = (signed(3)[0], "bad"), 3  # a newer version exists but cannot be accepted
    fc.advance(8 * 86400)
    srv.server_time = "2026-11-19T03:00:00Z"
    asyncio.run(loop.run_once())
    assert pm.effective()["version"] == 0


def test_heartbeat_brings_the_time_used_on_other_computers(syncenv):
    srv, loop, _, _, clock, *_ = syncenv
    from ogk_core.clock import vn_day
    tick = dict(day=vn_day(clock.now()), unlocked=True, idle_sec=0, groups_running=set(), is_weekend=False,
                quota={"weekday_min": 60, "weekend_min": 60, "groups": {}})
    loop.st.tick(1, **tick)
    srv.elsewhere = {"used_sec": 1800, "groups_sec": {}, "bonus_min": 0, "no_limit": False}
    asyncio.run(loop.run_once())
    assert loop.st.tick(1, **tick).remaining_sec == 3600 - 1800 - 2
    srv.elsewhere = None  # a server without this field
    asyncio.run(loop.run_once())
    assert loop.online


def test_uninstall_tells_a_locked_try_from_a_wrong_password(store):
    async def go(status):
        api = ApiClient(CFG, store, mkclient(lambda r: httpx.Response(status, json={"detail": "x"})))
        api.access = "a"
        return await api.uninstall("sai")
    assert asyncio.run(go(403)) == {"ok": False}
    for status in (423, 429):
        r = asyncio.run(go(status))
        assert r["ok"] is False and "15 phút" in r["message"]
