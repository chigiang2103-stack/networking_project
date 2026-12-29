from tray.main import should_promote, try_promote
from tray.overlay import Overlay, eye_should_close, grace_should_close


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


def test_eye_window_closes_after_countdown_or_when_grace_window_opens():
    assert not eye_should_close(20, False)
    assert not eye_should_close(1, False)
    assert eye_should_close(0, False)
    assert eye_should_close(15, True)                # cùng một góc: lời nhắc lưu bài quan trọng hơn


def test_eye_window_does_not_open_over_the_grace_window_or_twice():
    class Shown:
        def winfo_exists(self):
            return 1
    for win in ("grace_win", "eye_win"):
        overlay = Overlay(None, None, None)          # không có Tk: thử mở cửa sổ là lỗi ngay
        setattr(overlay, win, Shown())
        overlay._on_notice({"kind": "eye_break", "title": "", "message": ""})


def test_outside_allowed_hours_shows_its_own_text_and_closes_by_itself():
    shown, later, closed = [], [], []

    class Fake:
        def after(self, ms, fn):
            later.append(fn)

        def destroy(self):
            closed.append(True)
    overlay = Overlay(None, None, None)              # mở nhầm cửa sổ đếm ngược 60 giây là lỗi ngay
    overlay.root = Fake()
    overlay._on_message = lambda payload: shown.append(payload) or Fake()
    overlay._on_notice({"kind": "schedule", "title": "Sắp hết giờ", "message": "Máy sẽ khóa sau ít giây."})
    assert shown == [("Sắp hết giờ", "Máy sẽ khóa sau ít giây.")]
    later[0]()                                       # máy đã khóa: lần sau mở máy không còn câu cũ
    assert closed
