import types

from ogk_win import processes


def test_win_service_imports_off_windows_and_routes_session_events():
    from service import win_service as ws
    assert ws.OGKService._svc_name_ == "OGKAgent"
    svc = object.__new__(ws.OGKService)
    got = []
    svc.adapter = types.SimpleNamespace(note_session_event=lambda e, sid: got.append((e, sid)))
    svc.SvcOtherEx(ws.SERVICE_CONTROL_SESSIONCHANGE, 7, (3,))
    svc.SvcOtherEx(1, 7, None)  # điều khiển khác: bỏ qua
    assert got == [(7, 3)]


def test_kill_tree_survives_access_denied(monkeypatch):
    class Error(Exception):
        pass

    class NoSuchProcess(Error):
        pass

    class AccessDenied(Error):
        pass

    killed = []

    class P:
        def __init__(self, pid, exc=None):
            self.pid, self.exc = pid, exc

        def kill(self):
            if self.exc:
                raise self.exc
            killed.append(self.pid)

    kids = [P(11, AccessDenied()), P(12, NoSuchProcess()), P(13)]
    parent = P(10)
    parent.children = lambda recursive: kids
    fake = types.SimpleNamespace(Error=Error, NoSuchProcess=NoSuchProcess, AccessDenied=AccessDenied,
                                 Process=lambda pid: parent, wait_procs=lambda procs, timeout: None)
    monkeypatch.setattr(processes, "psutil", fake, raising=False)
    processes.kill_tree(10)
    assert killed == [13, 10]  # vẫn giết con còn lại và cha
