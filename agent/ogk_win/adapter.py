"""RealWinAdapter: hiện thực service.adapter.WinAdapter trên Windows."""
import ctypes
import ipaddress
import json
import logging
import os
import sys

from ogk_win import DATA_DIR, acl, browser_policy, dpapi, firewall, netcfg, processes, sessions
from service.adapter import ProcInfo, SessionInfo

if sys.platform == "win32":
    import winreg

log = logging.getLogger(__name__)

SM_CLEANBOOT = 67


def _is_loopback(server: str) -> bool:
    return ipaddress.ip_address(server.split("%", 1)[0]).is_loopback


class RealWinAdapter:
    def __init__(self) -> None:
        self._locked: set[int] = set()
        self._admin: dict[str, bool] = {}
        self._seen_upstreams: list[str] = []

    # --- phiên và tiến trình ---
    def sessions(self) -> list[SessionInfo]:
        out = []
        for sid, state, user in sessions.enumerate_sessions():
            # shortcut: cache is_admin theo tên người dùng suốt đời service; đổi nhóm cần khởi động lại service.
            if user not in self._admin:
                self._admin[user] = sessions.is_admin(user)
            locked = sid in self._locked or state == sessions.WTS_DISCONNECTED
            out.append(SessionInfo(sid, user, self._admin[user], locked))
        return out

    def note_session_event(self, event_type: int, session_id: int) -> None:
        sessions.apply_session_event(self._locked, event_type, session_id)

    def disconnect_session(self, session_id: int) -> None:
        sessions.disconnect_session(session_id)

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
        return result

    def set_dns(self, iface: str, servers: list[str]) -> None:
        netcfg.set_dns(iface, servers)

    def flush_dns_cache(self) -> None:
        netcfg.flush_dns_cache()

    def _upstreams_path(self) -> str:
        return os.path.join(self.data_dir(), "upstreams.json")

    def _upstreams(self) -> list[str]:
        """Máy chủ DNS gốc (trước khi bị đặt thành 127.0.0.1) được miễn khỏi luật chặn cổng 53.

        Lưu ra file ở lần đầu: sau khi service khởi động lại, card đã là 127.0.0.1 nên
        get_dns() không còn thấy DNS gốc; file cũng giúp DNS do admin đổi giữa chừng
        (ví dụ 8.8.8.8) không được miễn chặn."""
        try:
            with open(self._upstreams_path(), encoding="utf-8") as f:
                return json.load(f)
        except (OSError, ValueError):
            pass
        if self._seen_upstreams:
            with open(self._upstreams_path(), "w", encoding="utf-8") as f:
                json.dump(self._seen_upstreams, f)
        return list(self._seen_upstreams)

    def ensure_firewall(self, service_exe: str) -> None:
        upstreams = self._upstreams()
        if not upstreams:
            # Không biết upstream → không tạo luật chặn 53, tránh làm proxy mất mạng hoàn toàn.
            log.warning("no upstream DNS known; skipping OGK port-53 block rules")
        firewall.ensure_firewall(service_exe, upstreams)

    def remove_firewall(self) -> None:
        firewall.remove_firewall()
        try:
            os.remove(self._upstreams_path())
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
