"""Windows Service "OGKAgent" — vỏ mỏng quanh AgentRuntime.

    python -m service.win_service --startup auto install | start | stop | remove
    python -m service.win_service enroll --code XXXX-XXXX [--name <tên máy>]
    python -m service.win_service debug      # chạy runtime ở foreground (Ctrl+C để dừng)
"""
import argparse
import asyncio
import logging
import os
import socket
import subprocess
import sys
from logging.handlers import RotatingFileHandler

# pythonservice.exe nạp file này theo đường dẫn (thêm agent\service vào sys.path),
# nên tự thêm thư mục agent để `import service.*`, `ogk_win.*` chạy được.
AGENT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if AGENT_DIR not in sys.path:
    sys.path.insert(0, AGENT_DIR)

try:
    import servicemanager
    import win32service
    import win32serviceutil
    _ServiceBase = win32serviceutil.ServiceFramework
except ImportError:  # không phải Windows: chỉ để import/kiểm thử phần không gọi OS
    servicemanager = win32service = win32serviceutil = None
    _ServiceBase = object

CONFIG_PATH = os.path.join(AGENT_DIR, "config.json")
UNINSTALL_SCRIPT = os.path.join(AGENT_DIR, "uninstall.ps1")
SERVICE_ACCEPT_SESSIONCHANGE = 0x80   # winsvc.h
SERVICE_CONTROL_SESSIONCHANGE = 14    # winsvc.h
STOP_WAIT_HINT_MS = 30000  # khôi phục DNS + xóa luật tường lửa chạy nhiều lệnh netsh


def _make_runtime():
    from ogk_win.adapter import RealWinAdapter
    from service.config import load_config
    from service.runtime import AgentRuntime
    adapter = RealWinAdapter()
    # WARNING trở lên vào file trong thư mục dữ liệu (ACL: trẻ không đọc được); không ghi tên miền/ứng dụng
    handler = RotatingFileHandler(os.path.join(adapter.data_dir(), "service.log"), maxBytes=1 << 20,
                                  backupCount=1, encoding="utf-8")
    logging.basicConfig(level=logging.WARNING, handlers=[handler],
                        format="%(asctime)s %(name)s %(levelname)s %(message)s")
    return adapter, AgentRuntime(adapter, load_config(CONFIG_PATH))


class OGKService(_ServiceBase):
    _svc_name_ = "OGKAgent"
    _svc_display_name_ = "OGK - Đồng hành cùng con (Agent)"
    _svc_description_ = (
        "Phần mềm hỗ trợ cha mẹ quản lý thời gian dùng máy và lọc trang web cho trẻ. "
        "Không ẩn: luôn có biểu tượng OGK ở khay hệ thống, trẻ được thông báo và xem được "
        "dữ liệu ghi nhận. Gỡ cài đặt bằng mật khẩu phụ huynh hoặc uninstall.ps1 (quyền quản trị).")

    def __init__(self, args):
        super().__init__(args)
        self.adapter = None
        self.runtime = None

    def GetAcceptedControls(self):
        return super().GetAcceptedControls() | SERVICE_ACCEPT_SESSIONCHANGE

    def SvcOtherEx(self, control, event_type, data):
        if control == SERVICE_CONTROL_SESSIONCHANGE and self.adapter is not None:
            self.adapter.note_session_event(event_type, data[0])

    def SvcDoRun(self):
        servicemanager.LogInfoMsg("OGKAgent starting")
        try:
            self.adapter, self.runtime = _make_runtime()
            # pythonservice.exe gọi SvcDoRun ngoài luồng chính: với Python 3.11/3.12 vòng lặp mặc định (Proactor) chết vì
            # signal.set_wakeup_fd. Dùng Runner vì asyncio.run(loop_factory=...) chỉ có từ 3.12.
            # shortcut: select() trên Windows theo dõi tối đa 512 socket; cần hơn thì chạy Proactor trong luồng riêng
            with asyncio.Runner(loop_factory=asyncio.SelectorEventLoop) as runner:
                runner.run(self.runtime.run())
        except Exception as e:
            servicemanager.LogErrorMsg(f"OGKAgent crashed: {e!r}")
            raise
        servicemanager.LogInfoMsg("OGKAgent stopped")
        if os.path.exists(os.path.join(self.adapter.data_dir(), "uninstall.ok")):
            _launch_uninstall()

    def SvcStop(self):
        self.ReportbServiceStatus(win32service.SERVICE_STOP_PENDING, waitHint=STOP_WAIT_HINT_MS)
        if self.runtime is not None:
            self.runtime.request_stop()


def _launch_uninstall() -> None:
    """Phụ huynh đã xác nhận gỡ bằng mật khẩu (runtime ghi uninstall.ok rồi dừng):
    chạy uninstall.ps1 tách rời; script chờ service dừng hẳn rồi mới gỡ."""
    servicemanager.LogInfoMsg("OGKAgent: parent-confirmed uninstall, launching uninstall.ps1")
    ps = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"),
                      r"System32\WindowsPowerShell\v1.0\powershell.exe")
    # DETACHED_PROCESS làm powershell.exe 5.1 thoát ngay với mã 0 mà không chạy -File; dùng CREATE_NO_WINDOW
    flags = subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP
    log_path = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "Temp", "ogk-uninstall-svc.log")
    log_f = open(log_path, "w", encoding="utf-8")
    subprocess.Popen([ps, "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
                      "-File", UNINSTALL_SCRIPT], cwd=os.environ.get("SystemRoot", r"C:\Windows"),
                     stdin=subprocess.DEVNULL, stdout=log_f, stderr=subprocess.STDOUT,
                     creationflags=flags, close_fds=True)


def _enroll(argv: list[str]) -> None:
    p = argparse.ArgumentParser(prog="service.win_service enroll")
    p.add_argument("--code", required=True)
    p.add_argument("--name", default=socket.gethostname())
    a = p.parse_args(argv)
    from ogk_win.adapter import RealWinAdapter
    from service.config import load_config
    from service.enrollment import enroll
    adapter = RealWinAdapter()
    adapter.secure_data_dir()  # ACL phải có trước khi bí mật thiết bị được ghi ra đĩa
    asyncio.run(enroll(adapter, load_config(CONFIG_PATH), a.code, a.name))


def _debug() -> None:
    _adapter, runtime = _make_runtime()
    try:
        asyncio.run(runtime.run())
    except KeyboardInterrupt:
        pass


def main() -> None:
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "enroll":
        _enroll(sys.argv[2:])
    elif cmd == "debug":
        _debug()
    else:
        win32serviceutil.HandleCommandLine(OGKService)


if __name__ == "__main__":
    main()
