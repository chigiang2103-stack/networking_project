# OGK: dữ liệu và quyền riêng tư

OGK giúp cha mẹ đồng hành với con, không theo dõi lén. Hệ thống chỉ ghi tên ứng dụng, tên miền, thời lượng và thời điểm dùng. Dữ liệu nằm trên máy chủ của gia đình trong mạng LAN, không gửi cho bên thứ ba. Bản viết cho trẻ đọc: [`PRIVACY_KID.md`](PRIVACY_KID.md).

Cột "Ai xem được" dùng các tên sau:

- Phụ huynh: chỉ xem được dữ liệu của con mình.
- Trẻ: xem dữ liệu của chính mình ở trang `/kid`.
- Quản trị: xem danh sách tài khoản phụ huynh, không xem được gì về trẻ.
- Hệ thống: chỉ chương trình dùng, không hiện trên màn hình nào.

Người có quyền mở thẳng tệp cơ sở dữ liệu trên máy chủ thì đọc được mọi trường không mã hóa.

## 1. Dữ liệu trên máy chủ

| Trường | Dùng để làm gì | Giữ bao lâu | Ai xem được |
|---|---|---|---|
| `parent.id`, `.role` | Định danh tài khoản và phân quyền | Theo tài khoản | Hệ thống, Quản trị |
| `parent.email`, `.created_at` | Đăng nhập, ngày tạo tài khoản | Theo tài khoản | Phụ huynh, Quản trị |
| `parent.pw_hash` | Kiểm tra mật khẩu, chỉ lưu bản băm argon2id | Theo tài khoản | Hệ thống |
| `parent.failed_count`, `.locked_until` | Khóa tạm 15 phút sau 5 lần nhập sai | Theo tài khoản | Hệ thống |
| `session.id_hash`, `.parent_id`, `.csrf_token`, `.expires_at` | Giữ phiên đăng nhập và chống CSRF; token phiên chỉ lưu bản băm | 12 giờ, hoặc tới khi đăng xuất | Hệ thống |
| `child.id`, `.parent_id` | Biết hồ sơ thuộc phụ huynh nào | Tới khi xóa hồ sơ trẻ | Hệ thống |
| `child.nickname_enc` | Tên gọi để hiển thị, không cần họ tên thật; mã hóa AES-GCM | Như trên | Phụ huynh, Trẻ |
| `child.birth_year` | Chọn luật theo tuổi, từ chối hồ sơ từ 18 tuổi; không hỏi ngày tháng sinh | Như trên | Phụ huynh |
| `child.created_at` | Ngày tạo hồ sơ | Như trên | Phụ huynh |
| `child.consent_at` | Lúc trẻ bấm "Em đã hiểu và đồng ý" | Như trên | Phụ huynh, Trẻ |
| `device.id`, `.child_id`, `.name` | Biết máy nào của trẻ nào | Tới khi xóa hồ sơ trẻ | Phụ huynh |
| `device.fingerprint_hash` | Nhận ra máy đã ghép đôi; chỉ lưu bản băm có salt | Như trên | Hệ thống |
| `device.refresh_hash`, `.prev_refresh_hash`, `.pending_jti` | Xác thực máy và phát hiện token bị dùng lại; không lưu token gốc | Như trên | Hệ thống |
| `device.revoked_at` | Đánh dấu máy đã bị gỡ | Như trên | Phụ huynh |
| `device.last_seen`, `.applied_version`, `.paused` | Cho phụ huynh biết máy có trực tuyến không, đang áp bản luật nào, OGK có đang tạm ngưng không | Như trên | Phụ huynh |
| `device.clock_skew_sec` | Độ lệch đồng hồ, để phát hiện chỉnh giờ | Như trên | Phụ huynh |
| `enroll_code.code_hash`, `.child_id`, `.created_by`, `.expires_at`, `.used_at` | Mã ghép đôi dùng một lần, hạn 10 phút; chỉ lưu bản băm | Tới khi xóa hồ sơ trẻ | Hệ thống |
| `enroll_code.guardian_confirmed` | Ghi nhận phụ huynh đã xác nhận là người giám hộ | Như trên | Hệ thống |
| `policy.id`, `.child_id`, `.signature` | Gắn luật với trẻ và kiểm chữ ký | Tới khi xóa hồ sơ trẻ | Hệ thống |
| `policy.version`, `.body_json`, `.created_by`, `.created_at` | Nội dung luật, ai đặt, đặt ngày nào | Như trên | Phụ huynh, Trẻ |
| `daily_usage.device_id`, `.child_id`, `.day`, `.used_sec`, `.groups_json` | Số giây dùng máy mỗi ngày, tổng và theo nhóm ứng dụng | 90 ngày | Phụ huynh, Trẻ |
| `event.id`, `.idem_key` | Tránh đếm trùng khi máy gửi lại | 90 ngày | Hệ thống |
| `event.ts`, `.device_id`, `.child_id`, `.type`, `.subject`, `.duration_sec` | Báo cáo dùng máy và số lần bị chặn. `subject` là tên ứng dụng hoặc tên miền chính | 90 ngày | Phụ huynh, Trẻ |
| `event.policy_id` | Luật gây ra sự kiện, có trong lược đồ của đề bài; agent hiện để trống | 90 ngày | Phụ huynh, Trẻ |
| `command.id`, `.device_id`, `.type`, `.minutes`, `.created_at`, `.delivered_at`, `.acked_at` | Gửi lệnh từ xa, biết lệnh đã tới máy chưa và mất bao lâu | 90 ngày | Phụ huynh |
| `kid_request.id`, `.child_id`, `.device_id`, `.type`, `.minutes`, `.status`, `.created_at`, `.resolved_at` | Yêu cầu xin thêm giờ hoặc báo chặn nhầm, và kết quả duyệt | 90 ngày | Phụ huynh, Trẻ |
| `kid_request.subject` | Tên miền bị chặn nhầm, hoặc lý do trẻ tự viết (tối đa 253 ký tự, không mã hóa) | 90 ngày | Phụ huynh, Trẻ |
| `kid_request.reply_enc` | Lời nhắn của phụ huynh, mã hóa AES-GCM | 90 ngày | Phụ huynh, Trẻ |
| `task.id`, `.child_id`, `.kind`, `.minutes`, `.status`, `.created_at`, `.done_at`, `.resolved_at` | Nhiệm vụ phụ huynh giao để thưởng giờ, lúc trẻ báo xong và lúc phụ huynh xác nhận | 90 ngày | Phụ huynh, Trẻ |
| `task.title` | Tên nhiệm vụ do phụ huynh viết (tối đa 120 ký tự, không mã hóa) | 90 ngày | Phụ huynh, Trẻ |
| `audit_log.id`, `.child_id` | Gắn nhật ký với trẻ | 90 ngày | Hệ thống |
| `audit_log.ts`, `.actor`, `.action`, `.target`, `.old_json`, `.new_json` | Ai đổi gì, lúc nào, giá trị cũ và mới | 90 ngày | Phụ huynh, Trẻ |
| `audit_log.ip` | Thay đổi đến từ địa chỉ nào, theo yêu cầu của đề bài | 90 ngày | Phụ huynh, Trẻ (trang của trẻ không hiện) |
| `category.domain`, `.category` | Bảng phân loại tên miền, không phải dữ liệu cá nhân | Không xóa | Hệ thống |
| `app_signature.sha256`, `.name`, `.category` | Bảng nhận diện ứng dụng, không phải dữ liệu cá nhân | Không xóa | Hệ thống |

## 2. Dữ liệu trên máy của trẻ

Nằm trong `C:\ProgramData\OGK`, chỉ SYSTEM và Administrators ghi được.

| Dữ liệu | Dùng để làm gì | Giữ bao lâu | Ai xem được |
|---|---|---|---|
| `policy_cache` | Bản luật gần nhất và lần cuối máy chủ xác nhận, để áp luật khi mất mạng | Tới khi có bản mới | Hệ thống |
| `usage` | Số giây đã dùng mỗi ngày theo nhóm; gồm cả tổng của các máy khác của trẻ | Tới khi phụ huynh xóa dữ liệu hoặc gỡ OGK | Trẻ xem qua biểu tượng OGK |
| `event_queue` | Sự kiện chờ gửi, cùng nội dung với bảng `event` | Gửi xong thì xóa | Hệ thống |
| `pending_requests` | Yêu cầu của trẻ chưa gửi được | Gửi xong hoặc bị máy chủ từ chối thì xóa | Hệ thống |
| `clock` | Các mốc để tính giờ tin cậy | Ghi đè liên tục | Hệ thống |
| `secrets` | Token của máy và khóa kiểm chữ ký luật, mã hóa DPAPI | Tới khi gỡ OGK | Hệ thống |
| `processed_cmds` | Số hiệu lệnh đã làm, để không làm hai lần | Tới khi ghép đôi lại hoặc gỡ OGK | Hệ thống |
| `tray.token` | Cho biểu tượng OGK nói chuyện với service | Tạo lại mỗi lần service chạy | Phiên của trẻ |
| `upstreams.json`, `dns_dhcp_sources.json` | DNS cũ của máy, để trả lại khi gỡ | Tới khi service dừng hoặc gỡ OGK | Administrators |
| `service.log` | Lỗi của service, tối đa 2 tệp 1 MB; không có tên miền hay tên ứng dụng | Ghi đè dần | Administrators |
| `%LOCALAPPDATA%\OGK\tray.log` | Lỗi của biểu tượng OGK | Tới khi xóa tay | Trẻ, Administrators |

Mỗi 5 giây, biểu tượng OGK báo số hiệu tiến trình của cửa sổ đang ở phía trước, service tra ra tên tệp exe rồi cộng thời gian. Lúc máy khóa hoặc không ai thao tác quá 5 phút thì không ghi. Ứng dụng chạy nền và thành phần của Windows cũng không ghi.

Lời nhắc nghỉ mắt sau 20 phút dùng máy liền chỉ hiện trên màn hình. OGK không lưu và không gửi đi lần nhắc nào.

## 3. OGK không thu thập

- URL đầy đủ
- Tiêu đề cửa sổ
- Phím gõ
- Ảnh chụp màn hình
- Nội dung tin nhắn, email, tài liệu
- Vị trí của trẻ

## 4. Xóa dữ liệu

Máy chủ chạy tác vụ xóa mỗi ngày (`server/app/jobs/retention.py`): sự kiện, yêu cầu, nhiệm vụ, lệnh, nhật ký và số giờ dùng quá 90 ngày, cùng các phiên đăng nhập đã hết hạn.

Nút "Xóa toàn bộ dữ liệu của con tôi" xóa sự kiện, yêu cầu, nhiệm vụ và số giờ dùng trên máy chủ, rồi gửi lệnh xóa xuống từng máy của trẻ. Máy đang tắt sẽ xóa khi có mạng lại. Vì bộ đếm trên máy cũng bị xóa nên hôm đó trẻ có lại đủ hạn mức.

Nút này không xóa nhật ký thay đổi, lệnh đã gửi và các bản luật cũ. Nhật ký và lệnh tự hết sau 90 ngày. Bản luật cũ và mã ghép đôi chỉ mất khi phụ huynh xóa hồ sơ trẻ.

## 5. Căn cứ pháp luật

Đề bài dẫn Nghị định 13/2023/NĐ-CP. Nghị định này đã được Nghị định 356/2025/NĐ-CP thay thế, nên bảng dưới dùng các văn bản đang có hiệu lực. Đây là phần tìm hiểu của sinh viên, không phải tư vấn pháp lý.

| Văn bản | Nội dung liên quan | OGK làm gì |
|---|---|---|
| Luật Trẻ em số 102/2016/QH13, Điều 21, 34, 54 | Trẻ có quyền bí mật đời sống riêng tư, quyền bày tỏ ý kiến và được bảo vệ trên mạng. Luật số 54/2026/QH16 sửa một số điều, hiệu lực từ 01/03/2027 | Không ghi nội dung. Trẻ gửi được yêu cầu và xem được nhật ký đổi luật |
| Luật Bảo vệ dữ liệu cá nhân số 91/2025/QH15, khoản 2 Điều 24 | Người đại diện thực hiện quyền thay trẻ. Công bố, tiết lộ đời sống riêng tư của trẻ từ đủ 7 tuổi phải có sự đồng ý của cả trẻ và người đại diện | Phụ huynh xác nhận là người giám hộ trước khi lấy mã ghép đôi (`guardian_confirmed`). Trẻ bấm "Em đã hiểu và đồng ý" (`consent_at`) |
| Nghị định 356/2025/NĐ-CP, Điều 6 | Sự đồng ý phải kiểm chứng được ai đồng ý, lúc nào, với nội dung gì | Lưu thời điểm đồng ý. Phụ huynh và trẻ xem được dữ liệu, phụ huynh xóa được, dữ liệu dùng máy giữ 90 ngày |
| Luật An ninh mạng số 116/2025/QH15, Điều 16 | Phòng, chống xâm hại trẻ em trên không gian mạng. Hiệu lực từ 01/07/2026, thay Luật An ninh mạng 2018 | Không chạy ẩn, không gửi dữ liệu ra ngoài |
| Nghị định 56/2017/NĐ-CP, Điều 33 đến 37 | Bảo vệ trẻ em trên môi trường mạng, Tổng đài 111 | Không bao giờ chặn trang của Tổng đài 111 |

OGK vẫn chạy khi trẻ chưa bấm đồng ý; thẻ giải thích hiện cho tới khi trẻ bấm.
