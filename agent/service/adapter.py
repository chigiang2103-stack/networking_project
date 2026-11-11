"""Hợp đồng giữa logic service (thuần Python) và hệ điều hành Windows."""
from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class ProcInfo:
    pid: int
    name: str            # tên file exe, ví dụ "notepad.exe"
    exe: str | None      # đường dẫn đầy đủ; None nếu không đọc được
    session_id: int
    create_time: float


@dataclass(frozen=True)
class SessionInfo:
    session_id: int
    username: str
    is_admin: bool
    locked: bool         # True khi đang ở màn hình khóa hoặc đã ngắt kết nối


class WinAdapter(Protocol):
    # --- phiên và tiến trình ---
    def sessions(self) -> list[SessionInfo]: ...              # các phiên tương tác đang đăng nhập
    def note_session_event(self, event_type: int, session_id: int) -> None: ...  # từ SERVICE_CONTROL_SESSIONCHANGE
    def disconnect_session(self, session_id: int) -> None: ...
    def list_processes(self, session_id: int) -> list[ProcInfo]: ...
    def kill_tree(self, pid: int) -> None: ...
    # --- mạng ---
    def get_dns(self) -> dict[str, list[str]]: ...            # {tên card: [máy chủ DNS]}
    def set_dns(self, iface: str, servers: list[str]) -> None: ...   # [] = trả về DHCP
    def flush_dns_cache(self) -> None: ...
    def ensure_firewall(self, service_exe: str) -> None: ...
    def remove_firewall(self) -> None: ...
    def apply_browser_policy(self) -> None: ...
    def remove_browser_policy(self) -> None: ...
    # --- bí mật và máy ---
    def protect(self, data: bytes) -> bytes: ...               # DPAPI phạm vi máy
    def unprotect(self, blob: bytes) -> bytes: ...
    def machine_guid(self) -> str: ...
    def boot_mode(self) -> int: ...                            # 0 thường, 1 Safe Mode, 2 Safe Mode có mạng
    # --- tray ---
    def start_tray(self, session_id: int) -> bool: ...
    def tray_running(self, session_id: int) -> bool: ...
    # --- thư mục dữ liệu ---
    def data_dir(self) -> str: ...                             # C:\ProgramData\OGK
    def secure_data_dir(self) -> None: ...                     # đặt ACL
    def write_tray_token(self, token: str) -> None: ...        # ghi tray.token, người dùng tương tác được đọc
