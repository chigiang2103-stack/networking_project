"""DPAPI phạm vi máy: bất kỳ tiến trình nào trên máy giải mã được nếu đọc được blob,
nên blob phải nằm sau ACL của ProgramData\\OGK."""
import sys

if sys.platform == "win32":
    import win32crypt

CRYPTPROTECT_UI_FORBIDDEN = 0x1  # service không có giao diện để hỏi người dùng
CRYPTPROTECT_LOCAL_MACHINE = 0x4


def protect(data: bytes) -> bytes:
    return win32crypt.CryptProtectData(
        data, None, None, None, None, CRYPTPROTECT_LOCAL_MACHINE | CRYPTPROTECT_UI_FORBIDDEN)


def unprotect(blob: bytes) -> bytes:
    _descr, data = win32crypt.CryptUnprotectData(blob, None, None, None, CRYPTPROTECT_UI_FORBIDDEN)
    return data
