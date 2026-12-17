"""Policy trình duyệt (HKLM) tắt DNS-over-HTTPS để DNS proxy của OGK còn tác dụng."""
import sys

if sys.platform == "win32":
    import winreg

# (khóa dưới HKLM, tên giá trị, kiểu, dữ liệu)
VALUES = (
    (r"SOFTWARE\Policies\Google\Chrome", "DnsOverHttpsMode", "REG_SZ", "off"),
    (r"SOFTWARE\Policies\Microsoft\Edge", "DnsOverHttpsMode", "REG_SZ", "off"),
    (r"SOFTWARE\Policies\Mozilla\Firefox\DNSOverHTTPS", "Enabled", "REG_DWORD", 0),
    (r"SOFTWARE\Policies\Mozilla\Firefox\DNSOverHTTPS", "Locked", "REG_DWORD", 1),
)


def apply_browser_policy() -> None:
    for key, name, kind, data in VALUES:
        with winreg.CreateKeyEx(winreg.HKEY_LOCAL_MACHINE, key, 0,
                                winreg.KEY_SET_VALUE | winreg.KEY_WOW64_64KEY) as k:
            winreg.SetValueEx(k, name, 0, getattr(winreg, kind), data)


def remove_browser_policy() -> None:
    for key, name, _kind, _data in VALUES:
        try:
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, key, 0,
                                winreg.KEY_SET_VALUE | winreg.KEY_WOW64_64KEY) as k:
                winreg.DeleteValue(k, name)
        except FileNotFoundError:
            pass
