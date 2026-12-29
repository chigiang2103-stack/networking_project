"""Tray OGK chạy trong phiên của trẻ: biểu tượng luôn hiển thị (NT1), không có mục "Thoát".

    pythonw -m tray.main      (service khởi chạy tự động; thư mục làm việc = thư mục agent)
"""
import ctypes
import logging
import os
import queue
import subprocess
import sys
import threading
import time

from tray import messages as M
from tray.client import BASE_URL, LocalApiError, LocalClient, read_token

AGENT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TICK_SEC = 5
TOAST_KINDS = {"quota_warning", "locked", "fallback", "info"}
ERROR_ALREADY_EXISTS = 183
NOTIFY_SETTINGS = r"Control Panel\NotifyIconSettings"
LOG_PATH = os.path.join(os.environ.get("LOCALAPPDATA", os.path.expanduser("~")), "OGK", "tray.log")

log = logging.getLogger("ogk.tray")


def idle_seconds(tick_ms: int, last_input_ms: int) -> float:
    # GetTickCount quay vòng sau 49,7 ngày; phép trừ modulo 2^32 vẫn đúng.
    return ((tick_ms - last_input_ms) & 0xFFFFFFFF) / 1000


def get_idle_sec() -> float:
    class LASTINPUTINFO(ctypes.Structure):
        _fields_ = [("cbSize", ctypes.c_uint), ("dwTime", ctypes.c_uint)]
    lii = LASTINPUTINFO()
    lii.cbSize = ctypes.sizeof(lii)
    ctypes.windll.user32.GetLastInputInfo(ctypes.byref(lii))
    return idle_seconds(ctypes.windll.kernel32.GetTickCount(), lii.dwTime)


def child_window(pid: int, own: set[int]) -> int | None:
    """Cửa sổ trước mặt có phải của trẻ không: bỏ cửa sổ của chính OGK, None khi không có cửa sổ nào."""
    return pid if pid and pid not in own else None


def get_foreground_pid() -> int:
    user32 = ctypes.windll.user32
    user32.GetForegroundWindow.restype = ctypes.c_void_p  # HWND là con trỏ, mặc định của ctypes là int 32 bit
    pid = ctypes.c_ulong(0)
    user32.GetWindowThreadProcessId(ctypes.c_void_p(user32.GetForegroundWindow()), ctypes.byref(pid))
    return pid.value


def refresh(client: LocalClient, idle_sec: float, fg_pid: int | None = None) -> dict | None:
    """Một vòng 5 giây: báo idle rồi lấy status. Không bao giờ ném lỗi; None = mất kết nối."""
    try:
        client.idle(idle_sec, fg_pid)
        return client.status()
    except LocalApiError:
        client.token = read_token()  # service khởi động lại có thể đã đổi token
        return None


def poll_notices(client: LocalClient) -> list[dict] | None:
    """Một lần long-poll; None khi lỗi. Không ném lỗi.

    Local API giao mỗi notice đúng một lần, và id bắt đầu lại từ 1 khi service khởi động
    lại, nên KHÔNG lọc theo id đã thấy (sẽ nuốt mất notice mới)."""
    try:
        return client.notices(wait=25)
    except LocalApiError:
        return None


def should_promote(exe_path, initial_tooltip, own_exe: str = "") -> bool:
    """Khóa NotifyIconSettings nào là biểu tượng của tray OGK.

    Giá trị registry do chương trình khác ghi có thể không phải chuỗi → False. Tooltip phải
    bắt đầu bằng "OGK" (không bao giờ nâng mục có tooltip rỗng). ExecutablePath so khớp đúng
    với exe của chính tray; Windows có thể ghi nó dạng "{GUID thư mục đã biết}\\Python311\\pythonw.exe",
    khi đó so phần đuôi sau GUID. Không biết exe của mình thì chỉ so tên file pythonw.exe."""
    if not (isinstance(exe_path, str) and isinstance(initial_tooltip, str)
            and initial_tooltip.startswith(M.APP_NAME)):
        return False
    exe = exe_path.lower()
    own = own_exe.lower() if isinstance(own_exe, str) else ""
    if not own:
        return exe.endswith("\\pythonw.exe")
    if exe.startswith("{") and "}" in exe:
        tail = exe.split("}", 1)[1]
        return tail.startswith("\\") and len(tail) > 1 and own.endswith(tail)
    return exe == own


def promote_icon(own_exe: str = sys.executable) -> bool:
    """NT1 trên Windows 11: tự đặt IsPromoted=1 để biểu tượng không bị giấu sau mũi tên ^.
    Khóa HKCU này của chính người dùng đang chạy tray; khóa chỉ có sau khi biểu tượng hiện lần đầu."""
    import winreg
    found = False
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, NOTIFY_SETTINGS) as root:
        for i in range(winreg.QueryInfoKey(root)[0]):
            with winreg.OpenKey(root, winreg.EnumKey(root, i), 0,
                                winreg.KEY_READ | winreg.KEY_SET_VALUE) as k:
                try:
                    exe = winreg.QueryValueEx(k, "ExecutablePath")[0]
                except OSError:
                    continue
                try:
                    tip = winreg.QueryValueEx(k, "InitialTooltip")[0]
                except OSError:
                    tip = None
                if should_promote(exe, tip, own_exe):
                    winreg.SetValueEx(k, "IsPromoted", 0, winreg.REG_DWORD, 1)
                    found = True
    return found


def try_promote(promote=promote_icon, log_errors: bool = True) -> bool:
    """Gọi từ vòng lặp status: tính năng phụ này KHÔNG được làm chết luồng đếm giờ."""
    try:
        return bool(promote())
    except Exception:
        if log_errors:
            log.warning("cannot promote tray icon (NotifyIconSettings)", exc_info=True)
        return False


def make_image():
    from PIL import Image, ImageDraw
    img = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.ellipse((2, 2, 62, 62), fill=(46, 160, 67, 255))
    d.ellipse((20, 20, 44, 44), fill=(255, 255, 255, 255))
    return img


class Tray:
    def __init__(self):
        self.client = LocalClient(BASE_URL, read_token())
        self.status: dict | None = None
        self.overlay_q: queue.Queue = queue.Queue()
        self.icon = None
        self.today_windows: list[subprocess.Popen] = []

    def _open_today(self) -> None:
        self.today_windows = [p for p in self.today_windows if p.poll() is None]
        self.today_windows.append(subprocess.Popen([sys.executable, "-m", "tray.webview"], cwd=AGENT_DIR))

    def _stop_tray(self) -> None:
        if self.icon:
            try:
                self.icon.stop()
            except Exception:
                pass
        os._exit(0)

    def run(self) -> None:
        import pystray
        from tray.overlay import Overlay
        overlay = Overlay(self.overlay_q, self.client, lambda: self.status, on_exit=self._stop_tray)
        threading.Thread(target=overlay.run, daemon=True).start()
        Item = pystray.MenuItem
        menu = pystray.Menu(
            Item(lambda _item: M.status_line(self.status), None, enabled=False),
            pystray.Menu.SEPARATOR,
            Item(M.MENU_ASK_TIME, pystray.Menu(
                Item(M.MENU_ASK_15, lambda: self._ask_time(15)),
                Item(M.MENU_ASK_30, lambda: self._ask_time(30)))),
            Item(M.MENU_TODAY, lambda: self._open_today()),
            Item(M.MENU_ABOUT, lambda: self.overlay_q.put(("about", None)), default=True),
            Item(M.MENU_UNINSTALL, lambda: self.overlay_q.put(("uninstall", None))),
        )
        # Tooltip ban đầu bắt đầu bằng "OGK" để promote_icon nhận ra khóa NotifyIconSettings.
        self.icon = pystray.Icon("OGK", make_image(), M.tooltip(None), menu)
        self.icon.run(setup=self._setup)

    def _setup(self, icon) -> None:
        icon.visible = True
        icon.notify(M.STARTUP, M.APP_NAME)
        threading.Thread(target=self._status_loop, daemon=True).start()
        threading.Thread(target=self._notice_loop, daemon=True).start()

    def _status_loop(self) -> None:
        promoted, tries = False, 0
        while True:
            if not promoted and tries < 60:  # best-effort trong ~5 phút đầu
                tries += 1
                promoted = try_promote(log_errors=tries == 1)
                if not promoted and tries == 12:  # ~1 phút: Explorer đã kịp ghi khóa nếu có
                    log.warning("icon promotion: no NotifyIconSettings entry matched exe=%s "
                                "with tooltip starting %r; icon may stay hidden behind ^",
                                sys.executable, M.APP_NAME)
            try:
                idle = get_idle_sec()
            except OSError:
                idle = 0.0
            own = {os.getpid()} | {p.pid for p in self.today_windows if p.poll() is None}
            self.status = refresh(self.client, idle, child_window(get_foreground_pid(), own))
            self.icon.title = M.tooltip(self.status)
            self.icon.update_menu()
            time.sleep(TICK_SEC)

    def _notice_loop(self) -> None:
        while True:
            fresh = poll_notices(self.client)
            if fresh is None:
                time.sleep(TICK_SEC)
                continue
            for n in fresh:
                if n["kind"] in TOAST_KINDS:
                    self.icon.notify(n["message"], n["title"])
                else:
                    self.overlay_q.put(("notice", n))

    def _ask_time(self, minutes: int) -> None:
        def work():
            try:
                resp = self.client.request("more_time", "screen_time", minutes)
            except LocalApiError:
                resp = None
            self.icon.notify(M.request_result(resp), M.APP_NAME)
        threading.Thread(target=work, daemon=True).start()


def _single_instance() -> bool:
    """Mỗi phiên chỉ một tray (mutex Local\\ theo phiên). Giữ handle tới khi thoát."""
    global _MUTEX
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    _MUTEX = k32.CreateMutexW(None, False, "Local\\OGK-Tray")
    return ctypes.get_last_error() != ERROR_ALREADY_EXISTS


def main() -> None:
    try:
        os.makedirs(os.path.dirname(LOG_PATH), exist_ok=True)
        logging.basicConfig(filename=LOG_PATH, level=logging.WARNING,
                            format="%(asctime)s %(name)s %(levelname)s %(message)s")
    except OSError:
        pass  # pythonw không có console; thiếu log không được làm tray không chạy
    if not _single_instance():
        return
    Tray().run()


if __name__ == "__main__":
    main()
