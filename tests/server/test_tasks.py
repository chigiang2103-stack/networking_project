import asyncio
import re
import time
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app import models as m
from app.clock import utcnow
from app.errors import Conflict
from app.security import tokens
from app.services import tasks

REWARDED = "Nhiệm vụ này đã được thưởng rồi"
NO_COMPUTER = "Bé không còn máy nào được ghép đôi nên chưa cho thêm giờ được"
TOO_LATE = "Nhiệm vụ này không còn chờ em làm nữa"


def _kid(app, settings, child_id):
    """The child's browser: the kid cookie and the Origin header its page sends."""
    c = TestClient(app, base_url="https://testserver", headers={"Origin": "https://testserver"})
    c.cookies.set("ogk_kid", tokens.issue(settings.jwt_sk, "kid_session", child_id, timedelta(hours=1)))
    return c


@pytest.fixture
def kid(app, settings, device):
    return _kid(app, settings, device["child_id"])


def _new(pc, child_id, **over):
    return pc.post(f"/api/children/{child_id}/tasks",
                   json={"title": "Gấp quần áo của em", "kind": "chore", "minutes": 15, **over})


def _set(pc, task_id, status):
    return pc.patch(f"/api/tasks/{task_id}", json={"status": status})


def _done(kid, task_id):
    return kid.post(f"/api/kid/tasks/{task_id}/done")


def _list(pc, child_id):
    return pc.get(f"/api/children/{child_id}/tasks").json()


def test_child_reports_a_task_done_and_the_parents_yes_adds_its_minutes(parent_client, kid, device, db):
    cid = device["child_id"]
    r = _new(parent_client, cid, title="  Gấp quần áo của em ")
    assert r.status_code == 201, r.text
    task = r.json()
    assert re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", task["created_at"])
    assert task == {"id": 1, "title": "Gấp quần áo của em", "kind": "chore", "minutes": 15, "status": "open",
                    "created_at": task["created_at"], "done_at": None, "resolved_at": None}
    limit = kid.get("/api/kid/me").json()["limit_sec"]

    r = _done(kid, 1)
    assert r.status_code == 200 and r.json() == {**task, "status": "done", "done_at": r.json()["done_at"]}
    assert r.json()["done_at"] is not None
    assert kid.get("/api/kid/me").json()["limit_sec"] == limit  # the child's word alone gives nothing

    ok = _set(parent_client, 1, "approved")
    assert ok.status_code == 200, ok.text
    assert ok.json() == {**r.json(), "status": "approved", "resolved_at": ok.json()["resolved_at"], "delivered": False}
    assert ok.json()["resolved_at"] is not None
    c = db.query(m.Command).one()
    assert (c.type, c.minutes, c.device_id) == ("add_minutes", 15, device["device_id"])
    assert kid.get("/api/kid/me").json()["limit_sec"] == limit + 15 * 60


def test_parent_may_reward_a_task_the_child_did_not_mark(parent_client, device, db):
    tid = _new(parent_client, device["child_id"], minutes=20).json()["id"]
    r = _set(parent_client, tid, "approved")
    assert r.status_code == 200 and r.json()["status"] == "approved" and r.json()["done_at"] is None
    assert db.query(m.Command).one().minutes == 20


def test_second_confirmation_is_refused_and_adds_nothing(parent_client, device, db):
    tid = _new(parent_client, device["child_id"]).json()["id"]
    assert _set(parent_client, tid, "approved").status_code == 200
    again = _set(parent_client, tid, "approved")
    assert again.status_code == 409 and again.json()["detail"] == REWARDED
    assert db.query(m.Command).count() == 1


@pytest.mark.parametrize("seen, act", [
    ("done", lambda db, hub, parent, child, t: asyncio.run(tasks.approve(db, parent, t, hub, utcnow()))),
    ("done", lambda db, hub, parent, child, t: tasks.send_back(db, parent, t)),
    ("open", lambda db, hub, parent, child, t: tasks.mark_done(db, child, t, utcnow())),
    ("open", lambda db, hub, parent, child, t: tasks.remove(db, parent, t)),
], ids=["approve", "send_back", "mark_done", "remove"])
def test_a_task_rewarded_a_moment_ago_cannot_be_moved_by_a_late_request(app, db, parent_client, device, seen, act):
    row = m.Task(child_id=device["child_id"], title="x", kind="chore", minutes=15, status=seen)
    db.add(row)
    db.commit()
    tid = row.id
    # the other confirmation wins behind the ORM's back
    with app.state.SessionLocal() as other:
        other.execute(text("UPDATE task SET status = 'approved' WHERE id = :i"), {"i": tid})
        other.commit()
    assert row.status == seen  # still stale in memory: only the condition in the statement can stop it
    with pytest.raises(Conflict):
        act(db, app.state.hub, parent_client.parent_id, device["child_id"], tid)
    db.expire_all()
    assert db.get(m.Task, tid).status == "approved" and db.query(m.Command).count() == 0


def test_task_is_not_marked_rewarded_when_the_command_cannot_be_saved(parent_client, device, db, monkeypatch):
    tid = _new(parent_client, device["child_id"]).json()["id"]

    def boom(*a, **k):
        raise RuntimeError("database is locked")
    monkeypatch.setattr(tasks.commands, "create", boom)
    with pytest.raises(RuntimeError):
        _set(parent_client, tid, "approved")
    assert db.get(m.Task, tid).status == "open"
    assert db.query(m.AuditLog).filter_by(action="task.approve").count() == 0


def test_without_a_paired_computer_the_task_stays_as_it_was(parent_client, kid, device, db):
    tid = _new(parent_client, device["child_id"]).json()["id"]
    _done(kid, tid)
    before = _list(parent_client, device["child_id"])
    parent_client.delete(f"/api/devices/{device['device_id']}")
    r = _set(parent_client, tid, "approved")
    assert r.status_code == 409 and r.json()["detail"] == NO_COMPUTER
    assert _list(parent_client, device["child_id"]) == before and before[0]["status"] == "done"
    assert db.query(m.Command).count() == 0


def test_parent_sends_a_reported_task_back(parent_client, kid, device, db):
    task = _new(parent_client, device["child_id"]).json()
    early = _set(parent_client, task["id"], "open")
    assert early.status_code == 409 and early.json()["detail"] == "Bé chưa báo làm xong nhiệm vụ này"
    _done(kid, task["id"])
    back = _set(parent_client, task["id"], "open")
    assert back.status_code == 200 and back.json() == {**task, "delivered": False}
    assert _done(kid, task["id"]).status_code == 200  # the child can report it again
    assert db.query(m.Command).count() == 0
    _set(parent_client, task["id"], "approved")
    late = _set(parent_client, task["id"], "open")
    assert late.status_code == 409 and late.json()["detail"] == REWARDED


def test_only_a_task_without_reward_can_be_deleted(parent_client, kid, device):
    cid = device["child_id"]
    opened, done, rewarded = (_new(parent_client, cid).json()["id"] for _ in range(3))
    _done(kid, done)
    _set(parent_client, rewarded, "approved")
    assert parent_client.delete(f"/api/tasks/{opened}").status_code == 204
    assert parent_client.delete(f"/api/tasks/{done}").status_code == 204
    r = parent_client.delete(f"/api/tasks/{rewarded}")
    assert r.status_code == 409 and r.json()["detail"] == REWARDED
    assert [t["id"] for t in _list(parent_client, cid)] == [rewarded]
    assert parent_client.delete(f"/api/tasks/{opened}").status_code == 404


@pytest.mark.parametrize("bad", [{"title": "   "}, {"title": "x" * 121}, {"kind": "exercise"}, {"minutes": 4},
                                 {"minutes": 61}, {"status": "approved"}])
def test_bad_task_422(parent_client, device, bad):
    assert _new(parent_client, device["child_id"], **bad).status_code == 422


def test_limits_themselves_are_allowed_and_the_parent_cannot_say_done(parent_client, device):
    low = _new(parent_client, device["child_id"], title=" " + "x" * 120 + " ", kind="study", minutes=5)
    assert low.status_code == 201 and low.json()["title"] == "x" * 120
    assert _new(parent_client, device["child_id"], kind="other", minutes=60).status_code == 201
    assert _set(parent_client, low.json()["id"], "done").status_code == 422


def test_21st_unfinished_task_409_until_one_is_rewarded(parent_client, kid, device):
    ids = [_new(parent_client, device["child_id"]).json()["id"] for _ in range(20)]
    _done(kid, ids[0])  # reported but not confirmed is still unfinished
    r = _new(parent_client, device["child_id"])
    assert r.status_code == 409
    assert r.json()["detail"] == "Bé đang có 20 nhiệm vụ chưa xong, hãy xác nhận hoặc xóa bớt trước"
    _set(parent_client, ids[0], "approved")
    assert _new(parent_client, device["child_id"]).status_code == 201


def test_list_shows_unfinished_first_and_old_rewards_never_push_them_out(parent_client, kid, device, db):
    cid = device["child_id"]
    first, second = (_new(parent_client, cid).json()["id"] for _ in range(2))
    _done(kid, first)
    db.add_all(m.Task(child_id=cid, title="cũ", kind="other", minutes=5, status="approved") for _ in range(60))
    db.commit()
    third = _new(parent_client, cid).json()["id"]
    items = _list(parent_client, cid)
    assert [t["id"] for t in items[:3]] == [third, second, first]
    rewarded = [t["id"] for t in items[3:]]
    assert len(rewarded) == 47 and rewarded == list(range(third - 1, third - 48, -1))
    assert kid.get("/api/kid/tasks").json() == items


def test_another_parent_gets_404_everywhere(parent_client, other_parent_client, device):
    cid = device["child_id"]
    tid = _new(parent_client, cid).json()["id"]
    before, o = _list(parent_client, cid), other_parent_client
    replies = [o.get(f"/api/children/{cid}/tasks"), _new(o, cid), _set(o, tid, "approved"), _set(o, tid, "open"),
               o.delete(f"/api/tasks/{tid}")]
    assert [r.status_code for r in replies] == [404] * 5
    assert _list(parent_client, cid) == before


def test_child_can_only_report_its_own_open_task(parent_client, kid, device):
    other = parent_client.post("/api/children", json={"nickname": "Bo", "birth_year": 2015}).json()["id"]
    theirs, mine = _new(parent_client, other).json()["id"], _new(parent_client, device["child_id"]).json()["id"]
    assert [t["id"] for t in kid.get("/api/kid/tasks").json()] == [mine]
    assert _done(kid, theirs).status_code == 404
    assert _list(parent_client, other)[0]["status"] == "open"
    assert _set(kid, mine, "approved").status_code == 401  # the kid cookie opens nothing on the parent's side
    assert _done(kid, mine).status_code == 200
    again = _done(kid, mine)
    assert again.status_code == 409 and again.json()["detail"] == TOO_LATE
    _set(parent_client, mine, "approved")
    late = _done(kid, mine)
    assert late.status_code == 409 and late.json()["detail"] == TOO_LATE


def test_kid_task_routes_need_the_cookie_and_the_write_needs_the_origin(client, parent_client, kid, device):
    tid = _new(parent_client, device["child_id"]).json()["id"]
    assert client.get("/api/kid/tasks").status_code == 401
    assert client.post(f"/api/kid/tasks/{tid}/done", headers={"Origin": "https://testserver"}).status_code == 401
    del kid.headers["Origin"]
    assert _done(kid, tid).status_code == 403
    assert _list(parent_client, device["child_id"])[0]["status"] == "open"


def test_audit_says_who_did_what_to_which_task(parent_client, kid, device):
    cid = device["child_id"]
    _new(parent_client, cid)
    _done(kid, 1)
    _set(parent_client, 1, "open")
    _set(parent_client, 1, "approved")
    _new(parent_client, cid, title="Rửa bát", minutes=10)
    parent_client.delete("/api/tasks/2")
    items = parent_client.get(f"/api/children/{cid}/audit").json()["items"]
    rows = [tuple(i[k] for k in ("action", "actor", "target", "ip", "old", "new"))
            for i in reversed(items) if i["action"].startswith("task.")]
    parent, child, title = f"parent:{parent_client.parent_id}", f"child:{cid}", "Gấp quần áo của em"
    washing = {"title": "Rửa bát", "kind": "chore", "minutes": 10}
    assert rows == [
        ("task.create", parent, "task:1", "testclient", None, {"title": title, "kind": "chore", "minutes": 15}),
        ("task.done", child, "task:1", None, None, {"title": title}),
        ("task.return", parent, "task:1", "testclient", None, {"title": title}),
        ("task.approve", parent, "task:1", "testclient", None, {"title": title, "minutes": 15}),
        ("task.create", parent, "task:2", "testclient", None, washing),
        ("task.delete", parent, "task:2", "testclient", washing, None),
    ]


def test_delivered_says_whether_the_computer_has_the_minutes_already(app, client, parent_client, device, db):
    first, second = (_new(parent_client, device["child_id"]).json()["id"] for _ in range(2))
    assert _set(parent_client, first, "approved").json()["delivered"] is False
    waiting = db.query(m.Command).one()
    assert waiting.delivered_at is None
    with client.websocket_connect("/ws/device") as ws:
        ws.send_json({"token": device["access"]})
        end = time.time() + 2
        while device["device_id"] not in app.state.hub._conns and time.time() < end:
            time.sleep(0.01)
        assert _set(parent_client, second, "approved").json()["delivered"] is True
        assert ws.receive_json() == {"cmd_id": waiting.id + 1, "type": "add_minutes", "minutes": 15}
    assert db.get(m.Command, waiting.id + 1).delivered_at is not None


def test_deleting_a_child_removes_its_tasks(parent_client, device, db):
    _new(parent_client, device["child_id"])
    assert parent_client.delete(f"/api/children/{device['child_id']}").status_code == 204
    assert db.query(m.Task).count() == 0
