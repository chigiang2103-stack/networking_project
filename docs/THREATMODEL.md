# OGK: mô hình mối đe dọa

Tài liệu gồm 13 mối đe dọa theo STRIDE và 28 mục kiểm tra chọn từ OWASP ASVS mức 1. Đây là đánh giá của nhóm, chưa có bên nào kiểm tra độc lập.

Kiểm thử tự động chạy ngày 29/12/2026 trên macOS: 469 ca đều đạt ([ảnh chụp](anh/kiem-thu.png)). Những gì ghi ngày 25/12 và 29/12/2026 là thử trên laptop Windows của nhóm. Chỗ ghi "mô phỏng" chạy trên macOS với lớp Windows giả lập.

## 1. Ranh giới tin cậy

```
 MÁY TRẺ (Windows 11, trẻ = Standard User)
 ┌──────────────────────────────────────────────────────────────────────┐
 │  [Phiên người dùng - KHÔNG tin cậy]      [Service LocalSystem - tin cậy] │
 │   trình duyệt, app, trẻ                    dns_proxy 127.0.0.1:53       │
 │   tray (pystray, tkinter)  ──HTTP 127.0.0.1:47600──►  local_api         │
 │        ▲  header X-OGK-Local (tray.token)             enforcer, sync     │
 │        │                                              ProgramData\OGK    │
 │   ═══ ranh giới 1: quyền người dùng | SYSTEM ═══      (ACL, DPAPI)       │
 └───────────────────────────────┬──────────────────────────────────────┘
                                 │ HTTPS/WSS, TLS pin (CA lab + spki_sha256)
              ═══ ranh giới 2: mạng LAN (không tin cậy) ═══
                                 │
 ┌───────────────────────────────▼──────────────────────────────────────┐
 │ MÁY CHỦ (Mac, LAN)                                                    │
 │  Caddy :443 (TLS 1.2+) ──► Next.js 127.0.0.1:3000 (chỉ UI)           │
 │                        └─► Uvicorn/FastAPI 127.0.0.1:8000 + SQLite    │
 │  ═══ ranh giới 3: loopback, chỉ Caddy truy cập được ═══               │
 └───────────────────────────────▲──────────────────────────────────────┘
                                 │ HTTPS, cookie phiên + CSRF
              ═══ ranh giới 4: trình duyệt phụ huynh / điện thoại ═══
                       Phụ huynh (parent)      Trẻ xem /kid (child-view)
```

Nhóm xét bốn kiểu người có thể gây hại: trẻ dùng máy (tài khoản Standard User, có thể rành kỹ thuật), người lạ trong cùng mạng LAN, phụ huynh dùng OGK để theo dõi người lớn, và phụ huynh muốn xem dữ liệu của nhà khác.

## 2. Bảng STRIDE

S giả mạo, T sửa đổi, R chối bỏ, I lộ thông tin, D từ chối dịch vụ, E leo quyền.

| # | Loại | Ai làm gì | OGK chống bằng cách nào | Còn hở ở đâu |
|---|---|---|---|---|
| 1 | S | Trẻ hoặc người lạ trong LAN gọi thẳng `POST /api/device/events` để gửi số liệu giả, hoặc dựng máy chủ giả cho agent gửi tới | Mỗi máy có token riêng hạn 15 phút, gắn với `device_id`. Refresh token đổi sau mỗi lần dùng, cất trong `secrets` và mã hóa bằng DPAPI. Agent chỉ tin CA của nhóm và kiểm mã ghim trước mọi request | Ai chiếm được quyền SYSTEM thì đọc được token. Với Standard User rủi ro thấp |
| 2 | T | Trẻ sửa bản luật lưu trong `agent.db`, hoặc chép đè bản cũ dễ hơn | Chỉ SYSTEM và Administrators ghi được thư mục `OGK`. Luật ký Ed25519, agent chỉ giữ khóa công khai. Bản mới phải đúng chữ ký, đúng `child_id` và có số phiên bản lớn hơn; không đạt thì agent giữ bản cũ và ghi nhật ký (`ogk_core/policy.py`). Thử 29/12/2026: tài khoản con không đọc được `agent.db` và `secrets`, không sửa được tệp hosts | Trẻ có quyền quản trị thì xóa được `agent.db` hoặc gỡ cả agent |
| 3 | T | Trẻ lùi đồng hồ để có thêm giờ, tua tới để sang ngày mới, hoặc ngắt mạng để agent không đối chiếu được giờ | Hạn mức, ngày và lịch tính theo giờ máy chủ cộng thời gian trôi của đồng hồ đơn điệu, không theo đồng hồ Windows (`ogk_core/clock.py`). Lệch quá 120 giây thì ghi `clock_tamper`. Thử 29/12/2026: lùi 3 giờ, thời gian còn lại không tăng, nhật ký ghi lệch −10.799 giây | Tắt máy, ngắt mạng rồi tua đồng hồ tới thì sang ngày sớm được, cho tới khi có mạng lại (phụ lục mạng, M6) |
| 4 | R | Phụ huynh đổi luật rồi chối | Mỗi lần lưu tạo một phiên bản luật mới có chữ ký và một dòng `audit_log` gồm thời điểm, người làm, IP, giá trị cũ và mới. Trẻ cũng xem được nhật ký này | Nhật ký chỉ giữ 90 ngày. Ai ghi thẳng được vào tệp cơ sở dữ liệu thì sửa được nhật ký |
| 5 | I | Phụ huynh nhà A đổi `id` trong địa chỉ API để xem báo cáo, yêu cầu hoặc thiết bị của nhà B (IDOR) | Truy vấn nào cũng lọc theo `owner_id`. Dữ liệu của người khác trả 404, giống như không tồn tại | Viết thêm API mà quên lọc `owner_id` |
| 6 | I | Người lạ lấy được tệp cơ sở dữ liệu hoặc bản sao lưu | Trong đó không có URL, tiêu đề cửa sổ hay nội dung. Về trẻ chỉ có tên gọi và năm sinh. Tên gọi và lời nhắn của phụ huynh mã hóa AES-GCM, khóa để ngoài cơ sở dữ liệu. Mật khẩu băm argon2id; token và mã ghép chỉ lưu bản băm | `event` và `audit_log` (có IP) không mã hóa nên lộ lịch sử 90 ngày. Nên mã hóa ổ đĩa máy chủ |
| 7 | D | Trẻ dùng Task Manager tắt service, hoặc tắt biểu tượng OGK nhiều lần | Service chạy quyền SYSTEM nên Standard User không dừng được; service chết thì Windows chạy lại sau 5 giây. Biểu tượng bị tắt thì service mở lại, trong lúc đó vẫn tính là đang dùng máy. Mở lại ba lần mà không lần nào trụ được 30 giây thì OGK tạm ngưng, ghi `tray_missing` và báo đỏ cho phụ huynh. Thử 29/12/2026: tài khoản con không dừng được service; quản trị tắt service 10 lần, lọc web chạy lại sau 16,4 đến 19,3 giây | Tắt biểu tượng đủ số lần thì OGK ngưng kiểm soát thật. Thử 25/12 và 29/12/2026: sau lần mở lại thứ ba thì ngưng, phụ huynh thấy cảnh báo. Nhóm chấp nhận điều này vì đề bài buộc agent dừng khi trẻ không thấy biểu tượng |
| 8 | D | Người lạ trong LAN dò mật khẩu hoặc gọi API dồn dập | Mật khẩu từ 10 ký tự, sai 5 lần thì khóa 15 phút. `/api/auth/*` giới hạn theo IP: 10 lượt, nạp lại 10 lượt mỗi phút. Từ LAN chỉ vào được qua Caddy | Người biết email có thể cố nhập sai để khóa tài khoản phụ huynh. Phút đầu có thể lọt khoảng 20 lượt. Bộ đếm nằm trong RAM nên mất khi khởi động lại và chỉ đúng với một tiến trình. Không chống được DDoS |
| 9 | E | Trẻ vào Safe Mode, khởi động từ USB, dùng tài khoản Windows khác hoặc cài driver VPN | Standard User không cài được driver. Service đăng ký chạy cả ở Safe Mode có mạng, lần khởi động sau ghi `safe_mode_boot`. Luật áp cho mọi phiên không phải quản trị | Safe Mode ở mức trung bình. Khởi động từ USB thì phần mềm không can thiệp được. Trẻ biết mật khẩu quản trị thì các biện pháp trên máy đều mất tác dụng. Tài khoản Windows khác mới thử bằng mô phỏng; Safe Mode, USB và driver VPN thì chưa thử |
| 10 | Lạm dụng | Người lớn cài OGK lên máy của vợ, chồng hay đồng nghiệp để theo dõi | Không có chế độ ẩn; biểu tượng không hiện thì agent không kiểm soát. Không ghi nội dung, URL, ảnh hay phím gõ. Phải xác nhận là người giám hộ mới lấy được mã ghép đôi. Máy chủ từ chối hồ sơ từ 18 tuổi. README ghi rõ phạm vi được dùng | Năm sinh do người dùng tự khai. Người rành kỹ thuật sửa được mã nguồn |
| 11 | T, E | Trẻ đổi DNS, bật DoH trong trình duyệt, dùng DoT, VPN hoặc proxy web | Cứ 30 giây agent kiểm tra và đặt lại DNS. Tường lửa chặn cổng 853 và chặn cổng 53 tới mọi nơi trừ DNS gốc của mạng. Tên miền canary và các máy chủ DoH đã biết trả NXDOMAIN, Chrome, Edge và Firefox bị tắt DoH bằng policy. Nhóm `vpn_proxy` chặn theo tên miền; phần mềm VPN thì phụ huynh tự thêm vào danh sách chặn | DoH tự dựng, proxy lạ, vào web bằng IP, hỏi thẳng DNS gốc. Thử 29/12/2026: proxy ngoài danh sách không bị chặn, vào thẳng bằng IP thì được; 8.8.8.8 bị chặn, nhưng ngày 25/12 trên một mạng Wi-Fi khác vẫn trả lời. Kết quả thử từng cách nằm ở phụ lục mạng, M3 |
| 12 | S, E | Người lạ trộm refresh token hoặc cookie của phụ huynh | Token cũ bị dùng lại thì máy chủ thu hồi thiết bị và ghi nhật ký; riêng khi cặp token mới chưa từng được dùng, máy chủ coi là máy trẻ mất phản hồi và cấp cặp khác. Phụ huynh gỡ thiết bị thì token hết hiệu lực. Cookie có `HttpOnly; Secure; SameSite=Lax`, hạn 12 giờ, đăng xuất thì xóa ở máy chủ | Kẻ trộm dùng token trước máy thật thì vẫn vào được, cho tới khi máy thật dùng lại token cũ |
| 13 | T | Trẻ đọc `tray.token` rồi tự gửi báo cáo "máy đang rảnh" để khỏi bị trừ giờ, hoặc báo sai ứng dụng đang mở | Local API chỉ nghe 127.0.0.1 và cần token. Số giây rảnh không được tăng nhanh hơn thời gian thật. Biểu tượng im lặng thì tính là đang dùng (`service/enforcer.py`) | Mức trung bình. Treo tray thật rồi gửi báo cáo giả đều đặn thì sau 5 phút vẫn được tính là rảnh. Báo sai ứng dụng chỉ làm lệch báo cáo, không đổi số phút hay việc chặn. Muốn chặn hẳn phải đo thao tác từ tiến trình SYSTEM |

Trẻ là người tấn công ở các dòng 2, 3, 7, 9, 11 và 13. Dòng 10 là trường hợp OGK bị dùng để theo dõi người lớn.

## 3. Rủi ro nhóm chấp nhận

| Rủi ro | Vì sao chưa xử lý | Cách giảm bớt |
|---|---|---|
| Vào web bằng địa chỉ IP | Lọc ở tầng DNS không thấy kết nối này, muốn chặn phải viết bộ lọc WFP | Hướng phát triển tiếp |
| Hỏi thẳng DNS gốc ở cổng 53 | Agent cũng phải hỏi DNS gốc. Windows Firewall ưu tiên luật chặn nên không thể chặn tất cả mà chừa riêng service | Trình duyệt dùng DNS của Windows nên vẫn bị lọc. WFP lọc được theo tiến trình |
| DoH tự dựng, proxy web lạ | Không có danh sách nào đủ | Cập nhật `categories.csv`, xem tên miền lạ trong báo cáo |
| Safe Mode, khởi động từ USB | OGK chỉ chạy được bên trong Windows | Đặt mật khẩu BIOS, bật BitLocker |
| Đổi mạng khi service đang chạy | DNS gốc chỉ được ghi một lần, sang mạng khác có thể mất phân giải tên miền | Chạy `Restart-Service OGKAgent` |
| Trẻ có quyền quản trị Windows | Phần mềm chạy trên máy không cản được quản trị viên | Cho trẻ dùng Standard User, phụ huynh giữ mật khẩu quản trị |
| Người có quyền gỡ được OGK | Đề bài cấm chống gỡ kiểu mã độc | Gỡ từ biểu tượng cần mật khẩu phụ huynh, gỡ bằng script cần quyền quản trị |

## 4. Checklist OWASP ASVS

Cả 28 mục đã có trong mã. Cột cuối là tên ca kiểm thử trong `tests/`, đều đạt ngày 29/12/2026. Các mục 6, 7, 16, 21 và 24 chưa có ca riêng, mới đối chiếu bằng cách đọc mã. Nhóm ghi theo nhóm yêu cầu, không ghi số mục của ASVS.

| # | Nhóm | Yêu cầu | OGK làm gì | Kiểm chứng |
|---|---|---|---|---|
| 1 | Xác thực | Độ dài mật khẩu tối thiểu | Từ 10 ký tự | `test_password_policy_min_10`, `test_duplicate_email_409_and_weak_password_422` |
| 2 | Xác thực | Băm mật khẩu có salt, chậm | argon2id | `test_password_hash_is_argon2id_and_verifies` |
| 3 | Xác thực | Chống dò mật khẩu | Sai 5 lần khóa 15 phút. Ô gỡ cài đặt trên máy trẻ đếm riêng nên trẻ không khóa được tài khoản phụ huynh | `test_five_wrong_passwords_lock_15_minutes`, `test_login_locked_returns_423`, `test_wrong_uninstall_passwords_never_lock_the_parent_login` |
| 4 | Xác thực | Giới hạn tần suất đăng nhập | 10 lượt mỗi phút cho mỗi IP | `test_eleventh_login_in_a_minute_429` |
| 5 | Xác thực | Không để mật khẩu, khóa trong mã | Khóa lấy từ biến môi trường. `seed.py` tạo mật khẩu ngẫu nhiên, in một lần; mật khẩu công khai chỉ có khi chạy `--demo-data` | `test_real_install_gets_random_passwords_shown_once`, `test_missing_key_env_raises` |
| 6 | Phiên | Token phiên khó đoán | 32 byte ngẫu nhiên | Đọc mã: `server/app/security/tokens.py` |
| 7 | Phiên | Không lưu token dạng rõ | Cơ sở dữ liệu chỉ có SHA-256 của token | Đọc mã: `server/app/security/sessions_csrf.py` |
| 8 | Phiên | Cờ bảo vệ cookie | `HttpOnly; Secure; SameSite=Lax` | `test_login_sets_secure_httponly_lax_cookie`, `test_session_cookie_secure_even_on_http_origin`, `test_kid_cookie_flags` |
| 9 | Phiên | Phiên hết hạn, đăng xuất có hiệu lực | Hạn 12 giờ, đăng xuất thì xóa phiên ở máy chủ | `test_expired_session_401`, `test_logout_kills_session_server_side` |
| 10 | Phiên | Chống CSRF | Mọi thao tác ghi cần `X-CSRF-Token` và đúng `Origin` | `test_write_without_csrf_403`, `test_write_with_wrong_origin_403`, `test_every_parent_write_route_requires_csrf` |
| 11 | Phân quyền | Kiểm tra quyền ở máy chủ | Ba vai trò phụ huynh, trẻ, quản trị. Quản trị chỉ quản lý tài khoản, gọi API về trẻ thì nhận 403 | `test_parent_cannot_use_admin_api`, `test_admin_has_no_access_to_child_data` |
| 12 | Phân quyền | Chống IDOR | Lọc `owner_id` ngay trong truy vấn, trả 404 | `test_other_parent_gets_404`, `test_other_parent_cannot_list_or_delete_device_404`, `test_command_other_parent_404`, `test_wipe_other_parent_404` |
| 13 | Phân quyền | Vai trò trẻ chỉ làm được việc của trẻ | Trẻ chỉ xem dữ liệu của mình, gửi yêu cầu, báo xong nhiệm vụ và bấm đồng ý; không sửa được luật, không tự cộng giờ được | `test_kid_has_no_write_routes`, `test_kid_cookie_cannot_call_parent_api_401` |
| 14 | Phân quyền | Thu hồi có hiệu lực ngay | Gỡ thiết bị thì token bị từ chối, kết nối đang mở bị đóng | `test_revoked_device_token_401`, `test_revoked_device_token_rejected_on_ws`, `test_delete_device_closes_open_ws` |
| 15 | Đầu vào | Kiểm tra dữ liệu ở máy chủ | Lược đồ trong `server/app/schemas.py`, tối đa 100 sự kiện mỗi lô | `test_events_over_100_422`, `test_event_type_not_in_enum_422`, `test_invalid_schedule_422`, `test_domain_with_scheme_422` |
| 16 | Đầu vào | Chống SQL injection | Truy vấn đều qua SQLAlchemy, không ghép chuỗi SQL từ dữ liệu người dùng | Đọc mã: `server/app` |
| 17 | Đầu vào | Chống ghi đè khi hai người cùng sửa | Gửi kèm `base_version`, lệch thì trả 409 | `test_stale_base_version_409` |
| 18 | Đầu vào | Chống gửi trùng | `idem_key` duy nhất cho mỗi sự kiện; lệnh đã làm thì bỏ qua | `test_events_resend_same_batch_counts_duplicates`, `test_duplicate_cmd_id_executes_once` |
| 19 | Mật mã | Dùng thuật toán chuẩn | Ed25519, AES-GCM, SHA-256, argon2id | `test_password_hash_is_argon2id_and_verifies`, `test_policy_signature_detects_tamper`, `test_field_crypto_roundtrip_and_random_nonce` |
| 20 | Mật mã | Quản lý khóa | Máy chủ đọc khóa từ biến môi trường, agent cất khóa bằng DPAPI | `test_missing_key_env_raises`, `test_gen_env_has_three_32_byte_keys`, `test_store_secrets_go_through_protect` (DPAPI giả lập) |
| 21 | Mật mã | Số ngẫu nhiên an toàn | Token và mã ghép dùng `secrets`, nonce dùng `os.urandom` | Đọc mã: `random` chỉ dùng để giãn thời gian nối lại WebSocket |
| 22 | Nhật ký | Ghi sự kiện bảo mật | Sửa luật, chỉnh đồng hồ, đổi DNS, gỡ cài đặt, mất biểu tượng, vào Safe Mode, thu hồi thiết bị | `test_put_policy_increments_version_and_audits_old_new`, `test_refresh_reuse_is_audited`, `test_device_audit_recorded` |
| 23 | Nhật ký | Biết ai, lúc nào, từ đâu | `actor`, `ts`, `ip` | `test_enroll_refresh_reuse_and_child_delete_audits_have_ip` |
| 24 | Nhật ký | Không ghi bí mật vào log | Log chỉ có mã lỗi, PID, số phiên, tên card mạng và tên tài khoản Windows | Đọc mã: các lệnh ghi log; `Caddyfile` không bật nhật ký truy cập |
| 25 | TLS | Mã hóa mọi kênh qua mạng | Caddy chỉ nhận TLS 1.2 và 1.3; Next.js và Uvicorn chỉ nghe 127.0.0.1 | `test_strict_tls_client_accepts_generated_chain`. Chưa quét bằng công cụ TLS |
| 26 | TLS | Agent kiểm tra máy chủ | Chỉ tin CA của nhóm và ghim `spki_sha256` | `test_correct_pin_request_succeeds`, `test_wrong_pin_server_receives_nothing`, `test_websocket_pinned` |
| 27 | Toàn vẹn | Luật có chữ ký | Ed25519, từ chối phiên bản cũ | `test_policy_signature_detects_tamper`, `test_old_or_equal_version_rejected`, `test_tampered_policy_signature_is_rejected_and_old_policy_kept` |
| 28 | Dữ liệu | Không thu thừa | Không nhận URL đầy đủ, tự xóa sau 90 ngày (`PRIVACY.md`) | `test_event_subject_full_url_422`, `test_purge_removes_91_day_old_keeps_89_day_old`, `test_wipe_deletes_only_that_child` |
