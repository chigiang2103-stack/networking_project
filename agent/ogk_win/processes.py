"""Tiến trình theo phiên (psutil) và khởi chạy tray trong phiên người dùng."""
import ctypes
import logging
import os
import subprocess
import sys

from ogk_win import AGENT_DIR
from service.adapter import ProcInfo

if sys.platform == "win32":
    import psutil
    import pywintypes
    import win32con
    import win32process
    import win32profile
    import win32ts

log = logging.getLogger(__name__)

# Python cài cho mọi người dùng (không venv). Trong service, sys.executable là pythonservice.exe
# nằm ngay trong thư mục Python đó, nên pythonw.exe ở cùng sys.exec_prefix.
PYTHONW = os.path.join(sys.exec_prefix, "pythonw.exe")


def session_of(pid: int) -> int | None:
    sid = ctypes.c_ulong()
    if ctypes.windll.kernel32.ProcessIdToSessionId(pid, ctypes.byref(sid)):
        return sid.value
    return None


def list_processes(session_id: int):
    out = []
    for p in psutil.process_iter(["pid", "name", "exe", "create_time"]):
        i = p.info
        if session_of(i["pid"]) != session_id:
            continue
        # exe = None khi AccessDenied (psutil đặt ad_value=None), không crash.
        out.append(ProcInfo(i["pid"], i["name"] or "", i["exe"], session_id, i["create_time"] or 0.0))
    return out


def kill_tree(pid: int) -> None:
    try:
        parent = psutil.Process(pid)
        procs = parent.children(recursive=True) + [parent]  # con trước, cha sau
    except psutil.Error:
        return
    for p in procs:
        try:
            p.kill()
        except psutil.NoSuchProcess:
            pass
        except psutil.Error:  # AccessDenied với một tiến trình không được bỏ dở cả lượt
            log.warning("cannot kill pid %s", p.pid, exc_info=True)
    psutil.wait_procs(procs, timeout=3)


def tray_cmdline() -> str:
    return subprocess.list2cmdline([PYTHONW, "-m", "tray.main"])


def is_tray_cmdline(cmdline: list[str]) -> bool:
    return any(a == "-m" and b == "tray.main" for a, b in zip(cmdline, cmdline[1:]))


def start_tray(session_id: int) -> bool:
    """Chạy tray bằng token của người dùng trong phiên (service phải là SYSTEM)."""
    try:
        token = win32ts.WTSQueryUserToken(session_id)
    except pywintypes.error:
        log.warning("WTSQueryUserToken(%s) failed (no user logged on?)", session_id)
        return False
    try:
        env = win32profile.CreateEnvironmentBlock(token, False)
        si = win32process.STARTUPINFO()
        si.lpDesktop = "winsta0\\default"
        hp, ht, _pid, _tid = win32process.CreateProcessAsUser(
            token, PYTHONW, tray_cmdline(), None, None, False,
            win32con.CREATE_UNICODE_ENVIRONMENT, env, AGENT_DIR, si)
        hp.Close()
        ht.Close()
        return True
    except pywintypes.error:
        log.exception("CreateProcessAsUser for tray in session %s failed", session_id)
        return False
    finally:
        token.Close()


def tray_running(session_id: int) -> bool:
    # Quét theo dòng lệnh thay vì nhớ handle: vẫn đúng sau khi service khởi động lại.
    for p in psutil.process_iter(["name"]):
        if (p.info["name"] or "").lower() != "pythonw.exe":
            continue
        try:
            if is_tray_cmdline(p.cmdline()) and session_of(p.pid) == session_id:
                return True
        except psutil.Error:
            continue
    return False
