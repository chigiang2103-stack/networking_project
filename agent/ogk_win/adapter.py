"""RealWinAdapter: hiện thực service.adapter.WinAdapter trên Windows."""
import ctypes
import ipaddress
import json
import logging
import os
import sys
import time

from ogk_win import DATA_DIR, acl, browser_policy, dpapi, firewall, netcfg, processes, sessions
from service.adapter import ProcInfo, SessionInfo

if sys.platform == "win32":
    import winreg

log = logging.getLogger(__name__)

SM_CLEANBOOT = 67
DISCONNECT_PENDING_SEC = 10
UPSTREAMS_FILE = "upstreams.json"
DHCP_FILE = "dns_dhcp_sources.json"


def _is_loopback(server: str) -> bool:
    return ipaddress.ip_address(server.split("%", 1)[0]).is_loopback


class RealWinAdapter:
    def __init__(self) -> None:
        self._locked: set[int] = set()
        self._admin: dict[str, bool] = {}
        self._seen_upstreams: list[str] = []
        self._disconnecting: dict[int, float] = {}  # session_id -> monotonic lúc gọi ngắt

    # --- phiên và tiến trình ---
    def sessions(self) -> list[SessionInfo]:
        out = []
        for sid, state, user in sessions.enumerate_sessions():
            # shortcut: cache is_admin theo tên người dùng suốt đời service; đổi nhóm cần khởi động lại service.
            if user not in self._admin:
                self._admin[user] = sessions.is_admin(user)
            pending = self._disconnecting.get(sid)
            if state == sessions.WTS_DISCONNECTED or (
                    pending is not None and time.monotonic() - pending > DISCONNECT_PENDING_SEC):
                self._disconnecting.pop(sid, None)
                pending = None
            locked = sid in self._locked or pending is not None or state == sessions.WTS_DISCONNECTED
            out.append(SessionInfo(sid, user, self._admin[user], locked))
        return out

    def note_session_event(self, event_type: int, session_id: int) -> None:
        sessions.apply_session_event(self._locked, event_type, session_id)

    def disconnect_session(self, session_id: int) -> None:
        # WTSDisconnectSession(Wait=False) đổi trạng thái WTS bất đồng bộ: đánh dấu khóa ngay để
        # tick 1 giây kế tiếp của enforcer không ngắt lại. Dấu tự hết khi WTS đã là Disconnected
        # (hoặc sau 10 giây), nên trẻ đăng nhập lại khi còn bị khóa vẫn bị ngắt lại kể cả khi
        # không nhận được SERVICE_CONTROL_SESSIONCHANGE.
        self._disconnecting[session_id] = time.monotonic()
        try:
            sessions.disconnect_session(session_id)
        except Exception:
            self._disconnecting.pop(session_id, None)
            raise

    def list_processes(self, session_id: int) -> list[ProcInfo]:
        return processes.list_processes(session_id)

    def kill_tree(self, pid: int) -> None:
        processes.kill_tree(pid)

    # --- mạng ---
    def get_dns(self) -> dict[str, list[str]]:
        result = netcfg.get_dns()
        for servers in result.values():
            for s in servers:
                if not _is_loopback(s) and s not in self._seen_upstreams:
                    self._seen_upstreams.append(s)
        if self._load(DHCP_FILE) is None:
            # Lần đầu (trước khi chiếm DNS): ghi lại card nào lấy DNS từ DHCP để khôi phục đúng nguồn.
            try:
                self._save(DHCP_FILE, netcfg.read_dhcp_sources(list(result)))
            except OSError:
                log.warning("cannot read DHCP/static DNS source from registry", exc_info=True)
        return result

    def set_dns(self, iface: str, servers: list[str]) -> None:
        dhcp = self._load(DHCP_FILE) or {}
        netcfg.set_dns(iface, servers, [f for f, names in dhcp.items() if iface in names])

    # Trạng thái của một lần chiếm DNS, giữ qua các lần service khởi động lại; xóa khi remove_firewall.
    def _load(self, name: str):
        try:
            with open(os.path.join(self.data_dir(), name), encoding="utf-8") as f:
                return json.load(f)
        except (OSError, ValueError):
            return None

    def _save(self, name: str, value) -> None:
        with open(os.path.join(self.data_dir(), name), "w", encoding="utf-8") as f:
            json.dump(value, f)

    def flush_dns_cache(self) -> None:
        netcfg.flush_dns_cache()

    def _upstreams(self) -> list[str]:
        """Máy chủ DNS gốc (trước khi bị đặt thành 127.0.0.1) được miễn khỏi luật chặn cổng 53.

        Lưu ra file ở lần đầu: sau khi service khởi động lại, card đã là 127.0.0.1 nên
        get_dns() không còn thấy DNS gốc; file cũng giúp DNS do admin đổi giữa chừng
        (ví dụ 8.8.8.8) không được miễn chặn."""
        saved = self._load(UPSTREAMS_FILE)
        if saved is not None:
            return saved
        if self._seen_upstreams:
            self._save(UPSTREAMS_FILE, self._seen_upstreams)
        return list(self._seen_upstreams)

    def ensure_firewall(self, service_exe: str) -> None:
        upstreams = self._upstreams()
        if not upstreams:
            # Không biết upstream → không tạo luật chặn 53, tránh làm proxy mất mạng hoàn toàn.
            log.warning("no upstream DNS known; skipping OGK port-53 block rules")
        firewall.ensure_firewall(service_exe, upstreams)

    def remove_firewall(self) -> None:
        firewall.remove_firewall()
        # Netguard.restore gọi set_dns (cần DHCP_FILE) trước remove_firewall: đây là cuối phiên chiếm DNS.
        for name in (UPSTREAMS_FILE, DHCP_FILE):
            try:
                os.remove(os.path.join(self.data_dir(), name))
            except FileNotFoundError:
                pass

    def apply_browser_policy(self) -> None:
        browser_policy.apply_browser_policy()

    def remove_browser_policy(self) -> None:
        browser_policy.remove_browser_policy()

    # --- bí mật và máy ---
    def protect(self, data: bytes) -> bytes:
        return dpapi.protect(data)

    def unprotect(self, blob: bytes) -> bytes:
        return dpapi.unprotect(blob)

    def machine_guid(self) -> str:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Cryptography", 0,
                            winreg.KEY_READ | winreg.KEY_WOW64_64KEY) as k:
            return winreg.QueryValueEx(k, "MachineGuid")[0]

    def boot_mode(self) -> int:
        return ctypes.windll.user32.GetSystemMetrics(SM_CLEANBOOT)

    # --- tray ---
    def start_tray(self, session_id: int) -> bool:
        return processes.start_tray(session_id)

    def tray_running(self, session_id: int) -> bool:
        return processes.tray_running(session_id)

    # --- thư mục dữ liệu ---
    def data_dir(self) -> str:
        return DATA_DIR

    def secure_data_dir(self) -> None:
        acl.secure_data_dir(DATA_DIR)

    def write_tray_token(self, token: str) -> None:
        acl.write_tray_token(DATA_DIR, token)
