from ogk_win import adapter as ad
from ogk_win import sessions


def test_disconnected_session_reports_locked_until_relogin(monkeypatch):
    state = {2: sessions.WTS_ACTIVE}
    calls = []
    monkeypatch.setattr(sessions, "enumerate_sessions", lambda: [(sid, st, "con") for sid, st in state.items()])
    monkeypatch.setattr(sessions, "is_admin", lambda user: False)
    monkeypatch.setattr(sessions, "disconnect_session", calls.append)
    clock = [100.0]
    monkeypatch.setattr(ad.time, "monotonic", lambda: clock[0])

    a = ad.RealWinAdapter()
    assert [s.locked for s in a.sessions()] == [False]
    a.disconnect_session(2)
    assert [s.locked for s in a.sessions()] == [True]  # WTS chưa kịp đổi trạng thái
    state[2] = sessions.WTS_DISCONNECTED
    assert [s.locked for s in a.sessions()] == [True]
    state[2] = sessions.WTS_ACTIVE  # trẻ đăng nhập lại, không có sự kiện SESSIONCHANGE
    assert [s.locked for s in a.sessions()] == [False]
    assert calls == [2]


def test_pending_disconnect_expires(monkeypatch):
    monkeypatch.setattr(sessions, "enumerate_sessions", lambda: [(3, sessions.WTS_ACTIVE, "con")])
    monkeypatch.setattr(sessions, "is_admin", lambda user: False)
    monkeypatch.setattr(sessions, "disconnect_session", lambda sid: None)
    clock = [0.0]
    monkeypatch.setattr(ad.time, "monotonic", lambda: clock[0])
    a = ad.RealWinAdapter()
    a.disconnect_session(3)
    assert a.sessions()[0].locked
    clock[0] = 11.0
    assert not a.sessions()[0].locked
