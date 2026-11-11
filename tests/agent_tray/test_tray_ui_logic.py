from tray.main import should_promote
from tray.overlay import grace_should_close


def test_should_promote_matches_tray_icon_only():
    kf = "{6D809377-6AF0-444B-8957-A3773F02200E}\\Python311\\pythonw.exe"
    assert should_promote(kf, "OGK · Đang kết nối lại với OGK…")
    assert should_promote(r"C:\Program Files\Python312\PYTHONW.EXE", None)
    assert not should_promote(kf, "Some other Python tray app")
    assert not should_promote(r"C:\Windows\explorer.exe", "OGK")


def test_grace_window_closes_on_timeout_or_after_extra_time():
    assert grace_should_close(0, False, "grace")
    assert not grace_should_close(42, False, "ok")   # status chưa kịp đổi sang grace
    assert not grace_should_close(42, True, "grace")
    assert grace_should_close(42, True, "ok")        # bố mẹ đã cho thêm giờ
