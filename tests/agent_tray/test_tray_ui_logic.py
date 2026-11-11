from tray.main import should_promote, try_promote
from tray.overlay import grace_should_close


OWN = r"C:\Program Files\Python311\pythonw.exe"
TIP = "OGK · Đang kết nối lại với OGK…"


def test_should_promote_matches_tray_icon_only():
    kf = "{6D809377-6AF0-444B-8957-A3773F02200E}\\Python311\\pythonw.exe"
    assert should_promote(kf, TIP, OWN)                      # dạng GUID thư mục đã biết
    assert should_promote(OWN.upper(), TIP, OWN)             # khớp đúng, không phân biệt hoa thường
    assert not should_promote(r"C:\Python312\pythonw.exe", TIP, OWN)  # Python khác
    assert not should_promote("{6D809377-6AF0-444B-8957-A3773F02200E}\\Other\\pythonw.exe", TIP, OWN)
    assert not should_promote(kf, "Some other Python tray app", OWN)
    assert not should_promote(kf, "", OWN)                   # tooltip rỗng: không bao giờ
    assert not should_promote(kf, None, OWN)
    assert should_promote(kf, TIP, "")                       # không biết exe của mình: theo tên file
    assert not should_promote(r"C:\Windows\explorer.exe", "OGK", "")


def test_should_promote_rejects_non_string_registry_values():
    assert not should_promote(b"\x00\x01", TIP, OWN)          # REG_BINARY
    assert not should_promote(1, TIP, OWN)                     # REG_DWORD
    assert not should_promote(OWN, 0, OWN)
    assert should_promote(OWN, TIP, None)  # exe của mình không xác định → so theo tên file


def test_try_promote_never_propagates():
    def boom():
        raise AttributeError("bad registry value")
    assert try_promote(boom) is False
    assert try_promote(lambda: (_ for _ in ()).throw(OSError("no key")), log_errors=False) is False
    assert try_promote(lambda: True) is True


def test_grace_window_closes_on_timeout_or_after_extra_time():
    assert grace_should_close(0, False, "grace")
    assert not grace_should_close(42, False, "ok")   # status chưa kịp đổi sang grace
    assert not grace_should_close(42, True, "grace")
    assert grace_should_close(42, True, "ok")        # bố mẹ đã cho thêm giờ
