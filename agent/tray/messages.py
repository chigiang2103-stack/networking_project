"""Mọi câu chữ tray hiển thị cho trẻ (học sinh cấp 1): ngắn, nhẹ nhàng, dễ hiểu."""

APP_NAME = "OGK"

STARTUP = "OGK đang chạy để đồng hành cùng em. Bấm vào biểu tượng để xem ứng dụng ghi nhận gì."
RECONNECTING = "Đang kết nối lại với OGK…"

MENU_ASK_TIME = "Xin thêm giờ"
MENU_ASK_15 = "Xin thêm 15 phút"
MENU_ASK_30 = "Xin thêm 30 phút"
MENU_TODAY = "Hôm nay em đã dùng gì"
MENU_ABOUT = "Ứng dụng này ghi nhận gì về em"
MENU_UNINSTALL = "Gỡ cài đặt (cần bố mẹ)"

REQUEST_SENT = "Em đã gửi lời xin tới bố mẹ rồi. Em chờ bố mẹ trả lời nhé!"
REQUEST_QUEUED = "Máy chưa có mạng. OGK sẽ gửi lời xin của em khi có mạng lại."
REQUEST_FAILED = "Chưa gửi được. Em thử lại sau một chút nhé."

TODAY_TITLE = "Hôm nay em đã dùng gì"
OFFLINE_TITLE = "Chưa kết nối được"
OFFLINE = "Chưa kết nối được với máy chủ, em thử lại sau nhé."

BLOCKED_OK = "Em hiểu rồi"
BLOCKED_APPEAL = "Em nghĩ trang này bị chặn nhầm"
APPEAL_SENT = "Em đã báo cho bố mẹ. Bố mẹ sẽ xem lại giúp em nhé!"
RULE_BY = "Luật này do {author} đặt."

GRACE_TITLE = "Sắp hết giờ rồi"
GRACE_TEXT = "Sắp hết giờ rồi, em lưu bài lại nhé!"
GRACE_LEFT = "Máy sẽ nghỉ sau {sec} giây"

EYE_LEFT = "Còn {sec} giây"

REPLY_TITLE = "Bố mẹ trả lời em"
OK = "Được rồi"

UNINSTALL_TITLE = "Gỡ cài đặt OGK"
UNINSTALL_PROMPT = "Việc này cần bố mẹ. Bố mẹ nhập mật khẩu phụ huynh nhé:"
UNINSTALL_BUTTON = "Gỡ cài đặt"
CANCEL = "Thôi"
UNINSTALL_FAILED = "Chưa gỡ được. Bố mẹ kiểm tra lại mạng rồi thử lại nhé."

ABOUT_TITLE = "Ứng dụng này ghi nhận gì về em"
ABOUT_TEXT = """OGK là bạn đồng hành giúp em dùng máy tính vừa đủ và an toàn.

OGK ghi nhận:
  • Tên ứng dụng em mở (ví dụ: Paint, Minecraft)
  • Tên trang web em vào (ví dụ: youtube.com)
  • Em dùng mỗi thứ bao lâu
  • Em dùng vào lúc nào
  • Nhiệm vụ bố mẹ giao cho em và lúc em báo đã làm xong

OGK KHÔNG ghi nhận:
  • Những gì em gõ trên bàn phím
  • Tin nhắn, thư của em
  • Hình ảnh màn hình của em
  • Địa chỉ đầy đủ của trang web em xem

Ai xem được: bố mẹ (hoặc người giám hộ) của em, và chính em
(bấm "Hôm nay em đã dùng gì").

OGK chỉ giữ những ghi nhận này trong 90 ngày, sau đó tự xóa.

Nếu em gặp chuyện buồn hay sợ hãi, em có thể gọi
Tổng đài 111 (miễn phí, bất cứ lúc nào). Trang tongdai111.vn
không bao giờ bị chặn."""


def format_remaining(sec: int | None) -> str:
    if sec is None:
        return "Hôm nay không giới hạn giờ"
    if sec <= 0:
        return "Hết giờ rồi"
    h, m = sec // 3600, sec % 3600 // 60
    if h and m:
        return f"Còn {h} giờ {m} phút"
    if h:
        return f"Còn {h} giờ"
    if m:
        return f"Còn {m} phút"
    return "Còn chưa đến 1 phút"


def status_line(status: dict | None) -> str:
    """Dòng trạng thái đầu menu; không có status (mất kết nối với service) → đang kết nối lại."""
    if status is None:
        return RECONNECTING
    state = status.get("state")
    if state == "locked":
        text = "Máy đang nghỉ"
    elif state == "paused":
        text = "OGK đang tạm nghỉ, không đếm giờ"
    elif state == "grace":
        text = f"Sắp hết giờ, em lưu bài nhé ({status.get('grace_left_sec') or 0} giây)"
    else:
        text = format_remaining(status.get("remaining_sec"))
    if status.get("fallback"):
        text += " · đang dùng luật mặc định"
    return text


def tooltip(status: dict | None) -> str:
    """Dòng chữ khi rê chuột vào biểu tượng (Windows giới hạn 127 ký tự)."""
    return f"{APP_NAME} · {status_line(status)}"[:127]


def request_result(resp: dict | None) -> str:
    if not resp or not resp.get("ok"):
        return REQUEST_FAILED
    return REQUEST_QUEUED if resp.get("queued") else REQUEST_SENT
