import asyncio
import subprocess
import types
from pathlib import Path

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


def test_service_avoids_the_default_event_loop_and_uninstalls_with_a_console(monkeypatch, tmp_path):
    # pythonservice.exe gọi SvcDoRun ngoài luồng chính: với Python 3.11/3.12 vòng lặp mặc định của Windows ném lỗi này
    # uninstall.ps1 cần console (ẩn): DETACHED_PROCESS không cho console nào
    from service import win_service as ws

    def proactor():
        raise ValueError("set_wakeup_fd only works in main thread of the main interpreter")

    async def run():
        ran.append(True)
        (tmp_path / "uninstall.ok").write_text("ok")  # phụ huynh đã xác nhận gỡ

    ran, errors, started = [], [], []
    for name, value in (("DETACHED_PROCESS", 0x8), ("CREATE_NEW_PROCESS_GROUP", 0x200), ("CREATE_NO_WINDOW", 0x08000000)):
        monkeypatch.setattr(subprocess, name, value, raising=False)  # chỉ có sẵn trên Windows
    (tmp_path / "Temp").mkdir()
    monkeypatch.setenv("SystemRoot", str(tmp_path))  # nơi ghi nhật ký gỡ
    monkeypatch.setattr(subprocess, "Popen", lambda argv, **kw: started.append((argv, kw["creationflags"])))
    monkeypatch.setattr(asyncio.events, "new_event_loop", proactor)
    monkeypatch.setattr(ws, "servicemanager",
                        types.SimpleNamespace(LogInfoMsg=lambda m: None, LogErrorMsg=errors.append))
    monkeypatch.setattr(ws, "_make_runtime", lambda: (types.SimpleNamespace(data_dir=lambda: str(tmp_path)),
                                                      types.SimpleNamespace(run=run)))
    object.__new__(ws.OGKService).SvcDoRun()
    assert ran == [True] and errors == []
    (argv, flags), = started
    assert argv[-1].endswith("uninstall.ps1") and flags & 0x08000000 and not flags & 0x8


def test_service_stop_reports_pending_and_stops_the_runtime(monkeypatch):
    from service import win_service as ws
    monkeypatch.setattr(ws, "win32service", types.SimpleNamespace(SERVICE_STOP_PENDING=3), raising=False)
    svc, got = object.__new__(ws.OGKService), []
    svc.ReportServiceStatus = lambda status, waitHint: got.append(status)
    svc.runtime = types.SimpleNamespace(request_stop=lambda: got.append("stop"))
    svc.SvcStop()
    assert got == [3, "stop"]


def test_powershell_scripts_keep_the_utf8_bom():
    # PowerShell 5.1 đọc tệp không có BOM theo bảng mã ANSI: byte 0x91 trong chữ "đ" thành dấu nháy, script hỏng cú pháp
    scripts = list((Path(__file__).parents[2] / "agent").glob("*.ps1"))
    assert scripts and [p.name for p in scripts if not p.read_bytes().startswith(b"\xef\xbb\xbf")] == []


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
