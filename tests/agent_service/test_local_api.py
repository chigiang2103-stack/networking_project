import asyncio
import json
import threading
import time
import urllib.error
import urllib.request

import pytest

from service.enforcer import IdleTracker
from service.local_api import LocalApi


@pytest.fixture
def api(notices, fc):
    loop = asyncio.new_event_loop()
    threading.Thread(target=loop.run_forever, daemon=True).start()
    calls = []
    idle = IdleTracker(fc.monotonic)

    async def submit(t, s, m):
        calls.append((t, s, m))
        return False

    async def kid():
        return "https://ogk.test/kid?t=x"

    async def unin(pw):
        return {"ok": pw == "good", "message": "m"}

    a = LocalApi("secret", 0, status=lambda: {"remaining_sec": 5, "state": "ok", "grace_left_sec": None,
                                              "policy_author": "Mẹ", "policy_version": 2,
                                              "fallback": False, "online": True},
                 idle=idle, notices=notices, submit_request=submit, kid_link=kid, uninstall=unin, loop=loop)
    a.start()
    a.calls, a.idle_t = calls, idle
    yield a
    a.stop()
    loop.call_soon_threadsafe(loop.stop)


def call(api, method, path, body=None, token="secret"):
    req = urllib.request.Request(f"http://127.0.0.1:{api.port}{path}", method=method,
                                 data=None if body is None else json.dumps(body).encode(),
                                 headers={"X-OGK-Local": token} if token else {})
    try:
        with urllib.request.urlopen(req, timeout=5) as r:
            raw = r.read()
            return r.status, json.loads(raw) if raw else None
    except urllib.error.HTTPError as e:
        return e.code, None


def test_token_required(api):
    assert call(api, "GET", "/status", token=None)[0] == 401
    assert call(api, "GET", "/status", token="nope")[0] == 401
    assert call(api, "POST", "/idle", {"idle_sec": 1}, token="nope")[0] == 401


def test_status_shape(api):
    code, body = call(api, "GET", "/status")
    assert code == 200 and set(body) == {"remaining_sec", "state", "grace_left_sec", "policy_author",
                                         "policy_version", "fallback", "online"}


def test_notices_delivered_once_and_longpoll(api, notices):
    notices.push("info", "t", "m")
    assert [n["title"] for n in call(api, "GET", "/notices")[1]["notices"]] == ["t"]
    assert call(api, "GET", "/notices")[1]["notices"] == []
    threading.Timer(0.1, lambda: notices.push("info", "late", "m")).start()
    t0 = time.time()
    assert call(api, "GET", "/notices?wait=5")[1]["notices"][0]["title"] == "late"
    assert time.time() - t0 < 2


def test_idle_updates(api):
    assert call(api, "POST", "/idle", {"idle_sec": 42.5})[0] == 204
    assert api.idle_t.get() == 42.5 and api.idle_t.foreground() is None
    assert call(api, "POST", "/idle", {"idle_sec": 1, "fg_pid": 4321})[0] == 204
    assert api.idle_t.foreground() == 4321
    for bad in ("game.exe", 0, -5, 1.5, True):
        assert call(api, "POST", "/idle", {"idle_sec": 1, "fg_pid": bad})[0] == 400


def test_request_kidlink_uninstall(api):
    assert call(api, "POST", "/request", {"type": "more_time", "subject": "more_time", "minutes": 15})[1] == \
        {"ok": True, "queued": False}
    assert api.calls == [("more_time", "more_time", 15)]
    assert call(api, "POST", "/request", {"type": "x", "subject": "a"})[0] == 400
    assert call(api, "GET", "/kid-link")[1] == {"url": "https://ogk.test/kid?t=x"}
    assert call(api, "POST", "/uninstall", {"parent_password": "bad"})[1]["ok"] is False
    assert call(api, "POST", "/uninstall", {"parent_password": "good"})[1]["ok"] is True


def test_request_minutes_validated_and_idle_must_be_sane(api):
    assert call(api, "POST", "/request", {"type": "more_time", "subject": "more_time", "minutes": 1})[0] == 400
    assert call(api, "POST", "/request", {"type": "more_time", "subject": "more_time", "minutes": 500})[0] == 400
    assert call(api, "POST", "/request", {"type": "more_time", "subject": "more_time"})[0] == 400
    assert call(api, "POST", "/request", {"type": "wrong_block", "subject": "a.example"})[1]["ok"]
    assert call(api, "POST", "/idle", {"idle_sec": -1})[0] == 400
    assert call(api, "POST", "/idle", {"idle_sec": "nan"})[0] == 400
