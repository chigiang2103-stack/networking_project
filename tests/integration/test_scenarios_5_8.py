import asyncio
import json
import os
import sys
from datetime import datetime

from dnslib import A, QTYPE, RR, DNSRecord

sys.path.insert(0, os.path.dirname(__file__))
from harness import wait_for  # noqa: E402

from app import models as m  # noqa: E402
from ogk_core.domain_rules import decide  # noqa: E402


def _counts(server, child_id):
    with server.db() as db:
        return (db.query(m.Event).filter_by(child_id=child_id).count(),
                db.query(m.DailyUsage).join(m.Device, m.Device.id == m.DailyUsage.device_id)
                .filter(m.Device.child_id == child_id).count())


def test_wipe_child_data_clears_server_and_agent_local_state(server, parent, make_agent):
    parent.put_policy()
    ag = make_agent(sync_interval=60)
    assert wait_for(lambda: ag.wsc.connected, 5)
    ag.events.record("app_start", "notepad.exe")
    assert wait_for(lambda: ag.st.used_today_sec > 0, 5)
    ag.call(ag.sync.run_once())
    assert _counts(server, parent.child_id)[0] >= 1 and _counts(server, parent.child_id)[1] >= 1
    ag.store.save_screentime(ag.st.to_state())  # make sure there is local usage to wipe
    assert ag.store._all("SELECT 1 FROM usage")
    ag.events.record("app_start", "pending.exe")  # still queued locally when the wipe arrives

    r = parent.http.delete(f"/api/children/{parent.child_id}/data")
    assert r.status_code == 200, r.text
    assert _counts(server, parent.child_id) == (0, 0)

    def local_empty():
        return ag.store.queue_len() == 0 and not ag.store._all("SELECT 1 FROM usage")
    assert wait_for(local_empty, 5)
    with server.db() as db:
        assert db.query(m.AuditLog).filter_by(action="child.data_wipe", child_id=parent.child_id).count() == 1


def test_dns_proxy_applies_server_policy_and_reports_blocked_domain(server, parent, make_agent):
    seen = []

    class Upstream(asyncio.DatagramProtocol):
        def connection_made(self, t):
            self.t = t

        def datagram_received(self, data, addr):
            req = DNSRecord.parse(data)
            seen.append(str(req.q.qname).rstrip("."))
            r = req.reply()
            r.add_answer(RR(req.q.qname, QTYPE.A, ttl=60, rdata=A("203.0.113.9")))
            self.t.sendto(r.pack(), addr)

    async def up():
        t, _ = await asyncio.get_running_loop().create_datagram_endpoint(Upstream, local_addr=("127.0.0.1", 0))
        return t
    # upstream lives on its own loop thread
    import threading
    loop = asyncio.new_event_loop()
    threading.Thread(target=loop.run_forever, daemon=True).start()
    tr = asyncio.run_coroutine_threadsafe(up(), loop).result(5)
    try:
        port = tr.get_extra_info("sockname")[1]
        parent.put_policy(block_categories=["social"], safesearch=True)
        ag = make_agent(dns=True, upstreams=[f"127.0.0.1:{port}"], sync_interval=60)

        def ask(name):
            return ag.call(_ask(ag.dns.port, name))
        blocked = ask("tiktok.com")
        assert [str(rr.rdata) for rr in blocked.rr] == ["0.0.0.0"]
        safe = ask("www.google.com")
        assert any(rr.rtype == QTYPE.CNAME and "forcesafesearch.google.com" in str(rr.rdata) for rr in safe.rr)
        ok = ask("example.com")
        assert [str(rr.rdata) for rr in ok.rr] == ["203.0.113.9"] and "example.com" in seen
        assert "tiktok.com" not in seen

        ag.call(ag.sync.run_once())
        with server.db() as db:
            evs = db.query(m.Event).filter_by(type="blocked_domain").all()
        assert [e.subject for e in evs] == ["tiktok.com"]
    finally:
        loop.call_soon_threadsafe(tr.close)
        loop.call_soon_threadsafe(loop.stop)


async def _ask(port, name):
    data = DNSRecord.question(name, "A").pack()
    loop = asyncio.get_running_loop()
    fut = loop.create_future()

    class P(asyncio.DatagramProtocol):
        def connection_made(self, t):
            t.sendto(data)

        def datagram_received(self, d, a):
            fut.set_result(d)
    t, _ = await loop.create_datagram_endpoint(P, remote_addr=("127.0.0.1", port))
    try:
        return DNSRecord.parse(await asyncio.wait_for(fut, 3))
    finally:
        t.close()


def test_tampered_policy_signature_is_rejected_and_old_policy_kept(server, parent, make_agent):
    ag = make_agent(ws=False, sync_interval=60)
    assert ag.pm.version == 1
    parent.put_policy()  # v2, valid
    with server.db() as db:
        p = db.query(m.Policy).filter_by(child_id=parent.child_id, version=2).one()
        body = json.loads(p.body_json)
        body["quota"]["weekday_min"] = 1440  # edited without re-signing
        p.body_json = json.dumps(body)
        db.commit()
    ag.call(ag.sync.run_once())
    assert ag.pm.version == 1
    assert ag.pm.effective()["quota"]["weekday_min"] != 1440
    cached = ag.store.load_policy()
    assert cached[0] == 1


def test_revoked_device_stops_syncing_but_keeps_cached_policy(server, parent, make_agent):
    parent.put_policy(block_categories=["social"])
    ag = make_agent(ws=False, sync_interval=60)
    assert decide("tiktok.com", ag.pm.effective(), ag.categories).action == "block"
    ag.call(ag.sync.run_once())
    dev = parent.devices()[0]["id"]
    assert parent.http.delete(f"/api/devices/{dev}").status_code == 204
    r = parent.http.post(f"/api/devices/{dev}/commands", json={"type": "lock_now"})
    assert r.status_code == 409, r.text  # fix round: no commands to a revoked device
    ag.events.record("app_start", "late.exe")
    ag.call(ag.sync.run_once())
    assert ag.api.revoked is True and ag.sync.online is False
    ag.call(ag.sync.run_once())  # a further round must not talk to the server again
    with server.db() as db:
        assert db.query(m.Event).filter_by(subject="late.exe").count() == 0
    assert ag.store.queue_len() >= 1
    assert decide("tiktok.com", ag.pm.effective(), ag.categories).action == "block"
    assert any(n["kind"] == "info" for n in ag.notices.drain())


def test_two_computers_share_one_daily_limit(server, parent, make_agent):
    parent.put_policy()
    a = make_agent(sync_interval=60)
    b = make_agent(sync_interval=60, guid="may-thu-hai")
    assert wait_for(lambda: a.st.day and b.st.day, 5)
    a.st.used_sec = 60 * 60  # an hour on the first computer
    a.call(a.sync.run_once())
    b.call(b.sync.run_once())
    assert wait_for(lambda: b.enf.status_info["remaining_sec"] is not None, 5)
    policy_min = b.pm.effective()["quota"]
    total = policy_min["weekend_min" if datetime.fromisoformat(b.st.day).weekday() >= 5 else "weekday_min"] * 60
    assert wait_for(lambda: total - 3600 - 30 < b.enf.status_info["remaining_sec"] <= total - 3600, 5)


def test_reward_task_ends_as_extra_minutes_on_the_childs_computer(server, parent, make_agent):
    parent.put_policy()
    ag = make_agent(sync_interval=60)  # heartbeat cannot help: only the WS push can be this fast
    assert wait_for(lambda: ag.wsc.connected and ag.enf.status_info["remaining_sec"] is not None, 5)
    http = parent.http
    tid = http.post(f"/api/children/{parent.child_id}/tasks",
                    json={"title": "Gấp quần áo của em", "kind": "chore", "minutes": 20}).json()["id"]
    link = http.post(f"/api/children/{parent.child_id}/kid-link").json()["url"]
    http.post("/api/kid/session", json={"token": link.split("t=")[1]})  # the child's cookie, same jar for brevity
    assert http.post(f"/api/kid/tasks/{tid}/done").json()["status"] == "done"
    before = ag.enf.status_info["remaining_sec"]
    r = http.patch(f"/api/tasks/{tid}", json={"status": "approved"})
    assert r.status_code == 200 and r.json()["delivered"] is True, r.text
    assert wait_for(lambda: before + 20 * 60 - 30 < ag.enf.status_info["remaining_sec"] <= before + 20 * 60, 5)
    assert http.patch(f"/api/tasks/{tid}", json={"status": "approved"}).status_code == 409
    assert len(ag.handled) == 1
