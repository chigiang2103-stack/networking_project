# OGK — Chính sách quyền riêng tư và bảng dữ liệu (F3)

Nguồn sự thật: `docs/superpowers/specs/2026-11-11-ogk-architecture-design.md` (gọi tắt "spec"), mục 2.1 (server), 2.3 (agent), 2.4 (lưu trữ và xóa).
Bản dành cho trẻ: `docs/PRIVACY_KID.md`.

**Nguyên tắc:** OGK là công cụ đồng hành, không phải phần mềm theo dõi lén. Chỉ thu siêu dữ liệu sử dụng (tên ứng dụng, tên miền, thời lượng, dấu thời gian). Dữ liệu chỉ nằm trên máy chủ do gia đình/nhóm tự vận hành trong mạng LAN; không gửi cho bên thứ ba.

Quy ước cột "Ai xem được":
- **PH** = phụ huynh sở hữu trẻ (vai trò `parent`; mọi truy vấn lọc theo `owner_id`, không sở hữu thì trả 404 — spec 3.5).
- **Trẻ** = vai trò `child-view`, qua trang `/kid` (spec 3.6): chỉ thấy dữ liệu của chính mình; chỉ gửi được yêu cầu của mình (xin thêm giờ, báo chặn nhầm) và xác nhận đã hiểu OGK.
- **Admin** = vai trò `admin`: chỉ xem danh sách tài khoản (email, vai trò, ngày tạo, số trẻ) và tạo tài khoản phụ huynh qua `/api/admin/parents`. Mọi API về trẻ, báo cáo, luật và thiết bị trả 403 cho vai trò này.
- **Người vận hành** = người có quyền đọc trực tiếp file DB/máy chủ (không qua ứng dụng).

Thời hạn "90 ngày" = job `server/app/jobs/retention.py` chạy hằng ngày (spec 2.4). Chỗ spec không nêu thời hạn được ghi rõ là **spec chưa quy định** — nhóm cần quyết định (xem mục 7).

## 1. Bảng dữ liệu phía server (spec 2.1)

| Bảng.cột | Mục đích | Thời hạn lưu | Ai xem được |
|---|---|---|---|
| `parent.id` | Khóa chính tài khoản | Đến khi xóa tài khoản (spec chưa quy định job xóa) | Hệ thống |
| `parent.email` | Đăng nhập, định danh phụ huynh (UNIQUE) | Như trên | PH (của mình), Admin |
| `parent.pw_hash` | Xác thực; chỉ lưu băm argon2id, không lưu mật khẩu | Như trên | Không ai xem được dạng rõ |
| `parent.failed_count` | Đếm lần sai để khóa tạm (5 lần sai) | Như trên | Hệ thống |
| `parent.locked_until` | Thời điểm hết khóa tạm 15 phút | Như trên | Hệ thống |
| `parent.role` | Phân quyền (`parent`/`admin`) | Như trên | Hệ thống, Admin |
| `parent.created_at` | Ngày tạo tài khoản | Như trên | PH, Admin |
| `session.id_hash` | Khóa phiên; chỉ lưu SHA-256 của token 32 byte | 12 giờ; logout xóa dòng; dòng hết hạn bị job hằng ngày xóa | Hệ thống |
| `session.parent_id` | Gắn phiên với phụ huynh | Như trên | Hệ thống |
| `session.csrf_token` | Chống CSRF (`X-CSRF-Token`) | Như trên | Hệ thống |
| `session.ip` | Ghi nhận nguồn phiên. **Ứng viên loại bỏ**: chưa có chức năng nào trong spec đọc cột này (IP đã có trong `audit_log.ip`) | Như trên | Hệ thống |
| `session.expires_at` | Hết hạn phiên 12 giờ | Như trên | Hệ thống |
| `child.id` | Khóa chính hồ sơ trẻ | Đến khi PH xóa trẻ (`DELETE /api/children/{id}`) | Hệ thống |
| `child.parent_id` | Quyền sở hữu, chống IDOR | Như trên | Hệ thống |
| `child.nickname_enc` | Tên gọi của trẻ để hiển thị; mã hóa AES-GCM, không dùng họ tên thật | Như trên | PH, Trẻ (của mình) |
| `daily_usage.groups_json` | Số giây đã dùng theo từng nhóm (Học tập, Giải trí, Mạng xã hội, Trò chơi) trong ngày, do máy gửi kèm heartbeat; để phụ huynh và bé thấy "Giải trí còn 15p" và tỉ lệ theo nhóm | 90 ngày; xóa khi "Xóa toàn bộ dữ liệu của con tôi" | PH, Trẻ |
| `child.consent_at` | Thời điểm trẻ bấm "Em đã hiểu và đồng ý" lần đầu: bằng chứng đã giải thích và trẻ đồng ý (NĐ 13/2023) | Như trên | PH, Trẻ |
| `child.birth_year` | Chỉ **năm sinh** (không ngày/tháng): chọn chính sách theo độ tuổi và từ chối khi cho thấy ≥ 18 tuổi (chống lạm dụng, spec 5.3 dòng 10) | Như trên | PH |
| `child.created_at` | Ngày tạo hồ sơ | Như trên | PH |
| `daily_usage.device_id`, `.day` | Khóa (thiết bị, ngày) cho biểu đồ thời lượng | 90 ngày; xóa khi "Xóa toàn bộ dữ liệu của con tôi" | PH, Trẻ |
| `daily_usage.child_id` | Gắn dữ liệu với trẻ để lọc quyền sở hữu và xóa theo trẻ. **Ứng viên loại bỏ** nếu suy được qua `device.child_id` | 90 ngày | PH, Trẻ |
| `daily_usage.used_sec` | Tổng giây sử dụng trong ngày, lấy từ heartbeat; nguồn biểu đồ ngày/tuần | 90 ngày | PH, Trẻ |
| `device.id` | Định danh thiết bị | Đến khi PH gỡ thiết bị (đặt `revoked_at`; spec chưa quy định xóa dòng) | Hệ thống |
| `device.child_id` | Thiết bị thuộc trẻ nào | Như trên | Hệ thống |
| `device.name` | Tên máy để PH nhận biết | Như trên | PH |
| `device.fingerprint_hash` | `SHA-256(MachineGuid ‖ salt_cố_định)`: nhận biết máy đã ghép đôi; server không thấy MachineGuid gốc | Như trên | Hệ thống (không hiển thị) |
| `device.refresh_hash` | Băm refresh token hiện tại (xác thực thiết bị) | Như trên | Hệ thống |
| `device.prev_refresh_hash` | Băm refresh token liền trước để phát hiện dùng lại → thu hồi thiết bị | Như trên | Hệ thống |
| `device.pending_jti` | Mã của access token vừa cấp, để biết cặp token mới đã tới máy trẻ chưa. Máy bị rớt mạng đúng lúc đổi token được thử lại thay vì bị thu hồi | Đến khi máy dùng token mới lần đầu | Hệ thống |
| `device.revoked_at` | Thu hồi thiết bị; mọi token bị từ chối | Như trên | PH (trạng thái) |
| `device.last_seen` | Lần heartbeat gần nhất, hiển thị online/offline | Như trên | PH |
| `device.applied_version` | Phiên bản chính sách agent đã áp dụng | Như trên | PH |
| `device.clock_skew_sec` | Độ lệch đồng hồ máy so với giờ tin cậy; bằng chứng chỉnh giờ (ngưỡng 120s) | Như trên | PH, Hệ thống |
| `device.paused` | Agent đang tạm dừng kiểm soát vì không giữ được biểu tượng ở khay; để cảnh báo phụ huynh | Như trên | PH |
| `enroll_code.code_hash` | Băm mã ghép đôi 8 ký tự (hạn 10 phút) | Spec chưa quy định xóa; mã hết hạn sau 10 phút | Hệ thống |
| `enroll_code.child_id` | Mã dành cho trẻ nào | Như trên | Hệ thống |
| `enroll_code.created_by` | PH tạo mã | Như trên | Hệ thống |
| `enroll_code.expires_at` | Hạn mã (+10 phút) | Như trên | Hệ thống |
| `enroll_code.used_at` | Mã đã dùng, chống dùng lại | Như trên | Hệ thống |
| `enroll_code.guardian_confirmed` | **Ghi nhận cha mẹ/người giám hộ đã xác nhận** khi tạo mã — điểm ghi nhận đồng ý theo NĐ 13/2023 | Như trên | Hệ thống |
| `policy.id` | Khóa chính | Spec chưa quy định (mỗi phiên bản bất biến, 1 dòng) | Hệ thống |
| `policy.child_id` | Chính sách của trẻ nào | Như trên | Hệ thống |
| `policy.version` | Số phiên bản; UNIQUE(child_id, version); chống quay lui | Như trên | PH, Trẻ (luật nào đã đổi) |
| `policy.body_json` | Nội dung chính sách được ký (quota, lịch, app, miền) | Như trên | PH; Trẻ xem được luật áp dụng |
| `policy.signature` | Chữ ký Ed25519 để agent kiểm tra | Như trên | Hệ thống |
| `policy.created_by` | PH tạo phiên bản (hiển thị "ai đặt luật", NT4) | Như trên | PH, Trẻ |
| `policy.created_at` | Ngày đặt luật (hiển thị cho trẻ) | Như trên | PH, Trẻ |
| `event.id` | Khóa chính | 90 ngày; xóa theo trẻ | Hệ thống |
| `event.idem_key` | UUIDv4 sinh ở agent, UNIQUE: server `INSERT OR IGNORE` để gửi lại lô sự kiện không bị đếm trùng. Không chứa thông tin cá nhân | 90 ngày | Hệ thống |
| `event.ts` | Thời điểm sự kiện (giờ tin cậy) | 90 ngày | PH, Trẻ |
| `event.device_id` | Máy phát sinh sự kiện | 90 ngày | PH, Trẻ |
| `event.child_id` | Lọc quyền và xóa theo trẻ | 90 ngày | PH, Trẻ |
| `event.type` | Loại sự kiện (9 loại cố định, không mở rộng) | 90 ngày | PH, Trẻ |
| `event.subject` | Tên ứng dụng hoặc **eTLD+1** của miền (không URL đầy đủ) | 90 ngày | PH, Trẻ |
| `event.duration_sec` | Thời lượng, cho báo cáo top 10 | 90 ngày | PH, Trẻ |
| `event.policy_id` | Luật nào gây ra sự kiện, để giải thích "vì sao bị chặn" (NT4). Agent hiện **không điền** trường này (luôn rỗng) → ứng viên loại bỏ | 90 ngày | PH, Trẻ |
| `command.id` | Khóa chính (`cmd_id`) | 90 ngày | Hệ thống |
| `command.device_id` | Máy nhận lệnh | 90 ngày | Hệ thống |
| `command.type` | `lock_now`/`unlock`/`add_minutes`/`take_break`/`lift_limit`/`wipe_local` | 90 ngày | PH |
| `command.minutes` | Số phút cộng thêm (`add_minutes`) hoặc số phút nghỉ (`take_break`) | 90 ngày | PH |
| `command.created_at`, `.delivered_at`, `.acked_at` | Theo dõi giao lệnh; đo độ trễ lệnh khẩn (M4) | 90 ngày | PH, Hệ thống |
| `kid_request.id` | Khóa chính | 90 ngày; xóa theo trẻ | Hệ thống |
| `kid_request.child_id`, `.device_id` | Yêu cầu của trẻ nào, từ máy nào | 90 ngày | PH, Trẻ |
| `kid_request.type` | `more_time` / `wrong_block` (NT3) | 90 ngày | PH, Trẻ |
| `kid_request.subject` | Tên miền bị chặn nhầm, hoặc **lý do trẻ tự viết** khi xin thêm giờ (tối đa 253 ký tự; lưu dạng rõ, không mã hóa như `reply_enc`) | 90 ngày | PH, Trẻ |
| `kid_request.minutes` | Số phút xin thêm | 90 ngày | PH, Trẻ |
| `kid_request.status` | `pending`/`approved`/`denied` | 90 ngày | PH, Trẻ |
| `kid_request.reply_enc` | Lời phản hồi của PH gửi trẻ; mã hóa AES-GCM | 90 ngày | PH, Trẻ |
| `kid_request.created_at`, `.resolved_at` | Dòng thời gian yêu cầu | 90 ngày | PH, Trẻ |
| `audit_log.id` | Khóa chính | 90 ngày (D9) | Hệ thống |
| `audit_log.ts` | Thời điểm thay đổi | 90 ngày | PH, Trẻ (NT5) |
| `audit_log.actor` | `parent:<id>`/`device:<id>`/`system` — ai làm | 90 ngày | PH, Trẻ |
| `audit_log.ip` | Địa chỉ IP nguồn thao tác — yêu cầu "ai, lúc nào, từ IP nào" của đề bài; chống chối bỏ (STRIDE R). Là dữ liệu cá nhân, nên chỉ lưu 90 ngày | 90 ngày | PH; **chưa quyết định có hiển thị cho trẻ không** (xem mục 7) |
| `audit_log.action` | Hành động (sửa luật, `clock_tamper`, `policy_fallback`, `uninstall`, `uninstall_denied`, `tray_missing`, `safe_mode_boot`, `dns_reset`, …) | 90 ngày | PH, Trẻ |
| `audit_log.child_id` | Gắn nhật ký với trẻ | 90 ngày | PH, Trẻ |
| `audit_log.target` | Đối tượng bị tác động | 90 ngày | PH, Trẻ |
| `audit_log.old_json`, `.new_json` | Giá trị cũ/mới của thay đổi | 90 ngày | PH, Trẻ |
| `category.domain`, `.category` | Bảng phân loại miền nạp từ CSV; không phải dữ liệu cá nhân | Dữ liệu tham chiếu, không tự xóa | Mọi người dùng ứng dụng |
| `app_signature.sha256`, `.name`, `.category` | Bảng băm ứng dụng đã biết; không phải dữ liệu cá nhân | Dữ liệu tham chiếu | Mọi người dùng ứng dụng |

## 2. Bảng dữ liệu phía agent (spec 2.3) — `ProgramData\OGK\agent.db`

ACL: SYSTEM + Administrators ghi. Tài khoản trẻ là Standard User.

| Bảng.cột | Mục đích | Thời hạn lưu | Ai xem được |
|---|---|---|---|
| `policy_cache.version`, `.body`, `.signature`, `.received_server_time` | Áp chính sách khi offline; kiểm chữ ký, chống quay lui; `received_server_time` là lần cuối server xác nhận bản này còn mới nhất, dùng tính hạn 7 ngày | Đến khi có bản mới thay thế | Dịch vụ agent; thư mục có ACL |
| `usage.day_key` | Ngày tính theo giờ tin cậy, múi giờ Asia/Ho_Chi_Minh | Spec chưa quy định thời hạn dọn; xóa bởi `wipe_local` | Dịch vụ agent; trẻ thấy qua tray/`/kid` |
| `usage.group` | Nhóm ứng dụng (ngân sách theo nhóm) | Như trên | Như trên |
| `usage.used_sec` | Giây đã dùng, bộ đếm quota; gồm cả tổng trong ngày của các máy khác của trẻ (chỉ số giây, không có tên máy hay ứng dụng) | Như trên | Như trên |
| `event_queue.idem_key` | UUIDv4 chống trùng khi gửi lại | Dòng đã gửi thành công bị xóa khỏi hàng đợi; phần còn lại xóa bởi `wipe_local` | Dịch vụ agent |
| `event_queue.json` | Nội dung sự kiện chờ đồng bộ (cùng lược đồ `event`) | Như trên | Dịch vụ agent |
| `event_queue.sent` | Cờ đã gửi | Như trên | Dịch vụ agent |
| `clock.server_time_at_sync`, `.monotonic_at_sync` | Hai mốc để tính `trusted_now` (M6) | Ghi đè mỗi lần đồng bộ | Dịch vụ agent |
| `clock.last_trusted_time` | Mốc không lùi khi khởi động lại offline | Ghi đè liên tục | Dịch vụ agent |
| `secrets.device_id`, `.refresh_token`, `.policy_pubkey` | Xác thực thiết bị với server; khóa công khai kiểm chữ ký. Mã hóa DPAPI phạm vi máy | Đến khi gỡ cài đặt/thu hồi | SYSTEM, Administrators (DPAPI phạm vi máy; trẻ không đọc được tệp nhờ ACL) |
| `processed_cmds.cmd_id` | Chống thực thi lệnh hai lần | Spec chưa quy định | Dịch vụ agent |
| `pending_requests` | Yêu cầu của trẻ (xin thêm giờ, báo chặn nhầm) chưa gửi được lên server | Xóa khi gửi xong hoặc khi server từ chối | Dịch vụ agent |
| Tệp `tray.token` | Mã để tray gọi Local API 127.0.0.1 | Tạo lại mỗi lần service khởi động | SYSTEM, phiên đăng nhập của trẻ (chỉ đọc) |
| Tệp `upstreams.json`, `dns_dhcp_sources.json` | Địa chỉ DNS gốc của máy và card nào dùng DHCP, để trả mạng về như cũ | Đến khi service dừng bình thường/gỡ cài đặt | SYSTEM, Administrators |
| Tệp `service.log` (tối đa 2 × 1 MB) | Cảnh báo và lỗi của service (ví dụ sai ghim chứng chỉ); không ghi tên miền hay tên ứng dụng | Ghi đè xoay vòng; xóa khi gỡ | SYSTEM, Administrators |
| `%LOCALAPPDATA%\OGK\tray.log` (trong hồ sơ của trẻ) | Lỗi của tray | Đến khi gỡ/xóa tay | Trẻ, Administrators |

Tệp cấu hình `config.json` (`server_url`, `spki_sha256`) không chứa dữ liệu cá nhân.

## 3. Chúng tôi KHÔNG thu thập

- URL đầy đủ (chỉ ghi tên miền gộp ở mức eTLD+1).
- Tiêu đề cửa sổ.
- Nội dung gõ phím.
- Ảnh chụp màn hình.
- Nội dung tin nhắn, email, tài liệu.
- Vị trí địa lý.

Chặn tên miền chỉ đối chiếu *tên miền* trong truy vấn DNS; agent không đọc nội dung trang. Agent không có chế độ ẩn: biểu tượng khay luôn hiển thị và có thông báo khi khởi động (spec 5.2, 3.7).

## 4. Lưu trữ, tự xóa và quyền xóa

- **Tự xóa:** `server/app/jobs/retention.py` chạy hằng ngày, xóa `event`, `kid_request`, `command`, `audit_log`, `daily_usage` quá **90 ngày** (spec 2.4, D9).
- **Nút "Xóa toàn bộ dữ liệu của con tôi"** (`DELETE /api/children/{id}/data`):
  1. Server xóa `event`, `kid_request`, `daily_usage` của trẻ.
  2. Server tạo `command` kiểu `wipe_local` cho mọi thiết bị của trẻ (giao qua WebSocket, hoặc qua heartbeat nếu máy offline).
  3. Agent xóa `usage` và `event_queue` trong `agent.db`.
  4. Ghi đúng **một** dòng `audit_log` cho thao tác này.
  Lưu ý: xóa `usage` cũng đặt lại bộ đếm giờ **hôm nay** trên máy trẻ (trẻ có lại đủ hạn mức của ngày).
  Lưu ý: theo spec, thao tác này **không** xóa `audit_log`, `command`, `policy` — nhật ký còn lại tối đa 90 ngày.
- **Chưa có tự xóa:** `session` và `enroll_code` hết hạn, các phiên bản `policy` cũ (server) và bảng `usage` (agent: mỗi ngày một dòng tổng số giây) không nằm trong tác vụ 90 ngày; chúng chỉ mất khi xóa trẻ/gỡ agent. Đây là điểm cần bổ sung nếu triển khai lâu dài.
- **Ứng dụng nào được ghi nhận:** chỉ ứng dụng có cửa sổ **đang ở phía trước** khi trẻ đang dùng máy (máy không khóa, có thao tác trong 5 phút gần nhất). Mỗi 5 giây tray báo cho service số hiệu tiến trình (PID) của cửa sổ đó; service tự tra ra tên tệp exe rồi cộng số giây. **Không** ghi tiêu đề cửa sổ, nội dung hay tên tài liệu đang mở. Ứng dụng chạy nền và thành phần của Windows (Explorer, màn hình khóa, ô tìm kiếm) không được ghi. Số giây gộp theo từng đoạn tối đa 5 phút.
- **Không rời máy chủ của gia đình/nhóm:** server chạy trong LAN sau Caddy; không dùng dịch vụ phân tích, quảng cáo, đám mây hay bên thứ ba nào. Danh mục cấm của đề bài cấm gửi dữ liệu cho bên thứ ba.

## 5. Biện pháp bảo vệ (spec 5.1–5.2)

| Biện pháp | Chi tiết |
|---|---|
| TLS + ghim chứng chỉ | Caddy kết thúc TLS 1.2+ bằng CA lab; agent chỉ tin CA lab và so `spki_sha256` của chứng chỉ server, không khớp thì từ chối |
| Mã hóa trường nhạy cảm | AES-GCM cho `child.nickname_enc`, `kid_request.reply_enc` (khóa `OGK_DATA_KEY`, không hardcode) |
| Bí mật phía agent | DPAPI phạm vi máy cho `secrets`; ACL thư mục `ProgramData\OGK` |
| Băm bí mật | Mật khẩu argon2id (≥ 10 ký tự); mã ghép, token phiên, refresh token chỉ lưu băm; `fingerprint_hash` là băm có salt |
| Phân quyền 3 vai trò | `parent` / `child-view` (đọc + gửi yêu cầu, xác nhận của chính trẻ) / `admin`; kiểm tra sở hữu ở tầng truy vấn |
| Chính sách ký | Ed25519, khóa riêng ở biến môi trường `OGK_POLICY_SK` |

Trạng thái kiểm thử các biện pháp này: xem `docs/THREATMODEL.md` (cột "Đã kiểm thử").

## 6. Cơ sở pháp lý và ánh xạ vào thiết kế (LO5)

> Lưu ý trung thực: đây là bản đối chiếu của sinh viên, không phải tư vấn pháp lý. Nội dung chính của từng văn bản được nêu theo hiểu biết chung; mọi số điều khoản ghi kèm `[cần đối chiếu văn bản gốc]` cần được nhóm tra lại trên nguồn chính thức (Cơ sở dữ liệu quốc gia về văn bản pháp luật) trước khi nộp. Nhóm không đưa ra kết luận pháp lý rằng OGK "tuân thủ đầy đủ".

| Văn bản | Nội dung liên quan | Quyết định thiết kế trong OGK |
|---|---|---|
| Luật Trẻ em 2016 (Luật số 102/2016/QH13) `[cần đối chiếu số hiệu]` | Quyền được bảo vệ bí mật đời sống riêng tư của trẻ; trẻ có quyền được tham gia ý kiến vào việc liên quan đến mình; cha mẹ có trách nhiệm bảo vệ, chăm sóc trẻ (số điều cụ thể: `[cần đối chiếu văn bản gốc]`) | Chỉ thu siêu dữ liệu, không thu nội dung (mục 3); màn hình `/kid` và nhật ký luật cho trẻ xem (NT5); nút "Xin thêm giờ"/"Em nghĩ trang này bị chặn nhầm" (NT3, `kid_request`) |
| Nghị định 56/2017/NĐ-CP (hướng dẫn Luật Trẻ em, có quy định bảo vệ trẻ em trên môi trường mạng) | Trách nhiệm của gia đình, nhà trường, doanh nghiệp trong bảo vệ trẻ em trên môi trường mạng; Tổng đài quốc gia bảo vệ trẻ em 111 (số điều: `[cần đối chiếu văn bản gốc]`) | Danh sách miễn chặn vĩnh viễn gồm Tổng đài 111, cổng thông tin trường học, dịch vụ cứu hộ (`ogk_core/exempt.py`, NT6); lọc nhóm `inappropriate`, SafeSearch; `PRIVACY_KID.md` nêu số 111 |
| Luật An ninh mạng 2018 (Luật số 24/2018/QH14) `[cần đối chiếu số hiệu]` | Bảo vệ thông tin cá nhân trên không gian mạng; hành vi bị cấm như thu thập, sử dụng thông tin trái phép (số điều: `[cần đối chiếu văn bản gốc]`) | Không thu thập ngoài phạm vi nêu ở mục 1–2; không gửi dữ liệu ra ngoài; không ẩn agent; không có chức năng nghe lén/ghi phím/chụp màn hình |
| Nghị định 13/2023/NĐ-CP (bảo vệ dữ liệu cá nhân) | Nguyên tắc xử lý dữ liệu cá nhân (đồng ý, mục đích rõ ràng, tối thiểu, bảo mật); với dữ liệu của trẻ em cần có sự đồng ý của cha mẹ/người giám hộ, và của trẻ từ đủ 7 tuổi trở lên (điều khoản cụ thể: `[cần đối chiếu văn bản gốc]`); quyền của chủ thể dữ liệu như được biết, truy cập, xóa | (a) Mã ghép đôi chỉ tạo sau khi PH xác nhận là người giám hộ → ghi `enroll_code.guardian_confirmed` = điểm ghi nhận đồng ý của cha mẹ; trẻ bấm "Em đã hiểu và đồng ý" → `child.consent_at` = điểm ghi nhận đồng ý của trẻ; (b) thông báo khi agent khởi động + biểu tượng khay + màn hình "Ứng dụng này ghi nhận gì về em" = cung cấp thông tin cho trẻ; (c) bảng ở mục 1–2 = mục đích rõ ràng và tối thiểu; (d) quyền xem = báo cáo + `/kid`; quyền xóa = nút xóa (mục 4) và job 90 ngày; (e) chỉ lưu `birth_year` |
| Luật Bảo vệ dữ liệu cá nhân 2025 `[cần đối chiếu số hiệu, ngày hiệu lực và mối quan hệ với NĐ 13/2023]` | Luật cấp cao hơn nghị định về bảo vệ dữ liệu cá nhân, có hiệu lực sau thời điểm xây dựng đề tài (ngày hiệu lực: `[cần đối chiếu văn bản gốc]`) | Nhóm chưa phân tích chi tiết các thay đổi so với NĐ 13/2023; các quyết định thiết kế ở trên được giả định là còn phù hợp. **Việc này cần nhóm kiểm tra** |

## 7. Điểm hở cần nhóm quyết định

1. **Sự đồng ý của trẻ từ đủ 7 tuổi** — *đã bổ sung.* Màn hình `/kid` (tray mở bằng cửa sổ web) hiện thẻ "OGK kể em nghe" với bốn điều OGK làm/không làm và nút **"Em đã hiểu và đồng ý"**; lần bấm đầu ghi `child.consent_at` và một dòng `audit_log` (`child.consent`, actor `child:{id}`); phụ huynh thấy ngày đồng ý dưới tên trẻ, trẻ xem lại ở trang "OGK làm gì?". Còn để nhóm quyết định: (a) có chặn kiểm soát cho tới khi trẻ đồng ý hay không (hiện không chặn: OGK vẫn chạy, thẻ hiện mãi tới khi bấm); (b) điều khoản cụ thể của NĐ 13/2023 `[cần đối chiếu văn bản gốc]`; (c) trẻ dưới 7 tuổi cũng thấy thẻ này (không phân biệt theo tuổi).
2. **Thời hạn của dữ liệu spec chưa quy định:** `policy` (lịch sử các phiên bản), `device` (sau khi thu hồi), `enroll_code`, `session` hết hạn, `agent.db` (`usage`, `event_queue` đã gửi, `processed_cmds`). Cần chốt thời hạn hoặc xác nhận xóa theo `DELETE /api/children/{id}`.
3. **`audit_log.ip` có hiển thị cho trẻ không** (đề bài cho trẻ xem nhật ký thay đổi luật; IP của phụ huynh là dữ liệu cá nhân của phụ huynh). Cân nhắc ẩn IP khỏi `/kid`.
4. **Ứng viên loại bỏ:** `session.ip`, `daily_usage.child_id` (xem bảng).
5. Nút xóa không xóa `audit_log` trong 90 ngày — cần nói rõ với phụ huynh trên giao diện.
