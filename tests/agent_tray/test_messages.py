from tray.messages import format_remaining, request_result, status_line, tooltip


def test_format_remaining():
    assert format_remaining(3900) == "Còn 1 giờ 5 phút"
    assert format_remaining(240) == "Còn 4 phút"
    assert format_remaining(0) == "Hết giờ rồi"
    assert format_remaining(-5) == "Hết giờ rồi"
    assert format_remaining(3600) == "Còn 1 giờ"
    assert format_remaining(30) == "Còn chưa đến 1 phút"
    assert format_remaining(None) == "Hôm nay không giới hạn giờ"


def test_tooltip_and_status_line():
    assert tooltip(None) == "OGK · Đang kết nối lại với OGK…"
    st = {"remaining_sec": 240, "state": "ok", "grace_left_sec": None, "policy_author": "Mẹ",
          "policy_version": 3, "fallback": False, "online": True}
    assert tooltip(st) == "OGK · Còn 4 phút"
    assert status_line({**st, "state": "locked"}) == "Máy đang nghỉ"
    assert "45 giây" in status_line({**st, "state": "grace", "grace_left_sec": 45})
    assert "luật mặc định" in status_line({**st, "fallback": True})
    assert len(tooltip({**st, "fallback": True, "state": "grace", "grace_left_sec": 60})) < 128


def test_request_result():
    assert request_result({"ok": True, "queued": False}).startswith("Em đã gửi")
    assert "chưa có mạng" in request_result({"ok": True, "queued": True})
    assert request_result(None).startswith("Chưa gửi được")
