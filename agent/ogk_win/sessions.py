"""Phiên đăng nhập Windows (WTS). Khóa máy = WTSDisconnectSession → màn hình khóa
của chính Windows (NT6: cuộc gọi khẩn cấp và trợ năng của OS vẫn còn nguyên)."""
import logging
import sys

if sys.platform == "win32":
    import win32net
    import win32security
    import win32ts

log = logging.getLogger(__name__)

WTS_CONSOLE_CONNECT = 1
WTS_CONSOLE_DISCONNECT = 2
WTS_REMOTE_CONNECT = 3
WTS_REMOTE_DISCONNECT = 4
WTS_SESSION_LOGON = 5
WTS_SESSION_LOGOFF = 6
WTS_SESSION_LOCK = 7
WTS_SESSION_UNLOCK = 8

WTS_ACTIVE = 0
WTS_DISCONNECTED = 4

_LOCKING = {WTS_SESSION_LOCK, WTS_CONSOLE_DISCONNECT, WTS_REMOTE_DISCONNECT}
# Kết nối lại phiên đã ngắt chỉ xảy ra sau khi người dùng xác thực ở LogonUI.
_UNLOCKING = {WTS_SESSION_UNLOCK, WTS_SESSION_LOGON, WTS_SESSION_LOGOFF,
              WTS_CONSOLE_CONNECT, WTS_REMOTE_CONNECT}


def apply_session_event(locked: set[int], event_type: int, session_id: int) -> None:
    if event_type in _LOCKING:
        locked.add(session_id)
    elif event_type in _UNLOCKING:
        locked.discard(session_id)


def is_interactive(session_id: int, state: int, username: str) -> bool:
    # session 0 là của service; WTSConnected không người dùng là màn hình đăng nhập.
    return session_id != 0 and bool(username) and state in (WTS_ACTIVE, WTS_DISCONNECTED)


def enumerate_sessions() -> list[tuple[int, int, str]]:
    """[(session_id, wts_state, username)] cho các phiên tương tác đang đăng nhập."""
    h = win32ts.WTS_CURRENT_SERVER_HANDLE
    out = []
    for s in win32ts.WTSEnumerateSessions(h, 1, 0):
        sid, state = s["SessionId"], s["State"]
        user = win32ts.WTSQuerySessionInformation(h, sid, win32ts.WTSUserName)
        if is_interactive(sid, state, user):
            out.append((sid, state, user))
    return out


def is_admin(username: str) -> bool:
    """Người dùng thuộc nhóm cục bộ Administrators (tra theo SID, không theo tên nhóm bản địa hóa)."""
    try:
        admins = win32security.LookupAccountSid(
            None, win32security.ConvertStringSidToSid("S-1-5-32-544"))[0].lower()
        groups = win32net.NetUserGetLocalGroups(None, username, 1)  # 1 = LG_INCLUDE_INDIRECT
        return admins in {g.lower() for g in groups}
    except Exception:
        # Không xác định được → coi như trẻ (áp kiểm soát) thay vì bỏ kiểm soát.
        log.exception("is_admin(%s) failed", username)
        return False


def disconnect_session(session_id: int) -> None:
    win32ts.WTSDisconnectSession(win32ts.WTS_CURRENT_SERVER_HANDLE, session_id, False)
