# OGK — Mô hình mối đe dọa (F5)

Nguồn: spec `docs/superpowers/specs/2026-11-11-ogk-architecture-design.md` mục 3, 4.5, 5. Đường dẫn module lấy từ spec mục 1.

> Trạng thái: tài liệu này mô tả **thiết kế**. Cột "Đã kiểm thử" và mọi nhận định "đã chống được" chưa có bằng chứng thực nghiệm cho đến khi nhóm điền các ô `[NHÓM ĐIỀN]`.
> [NHÓM ĐIỀN: sau khi chạy `pytest` (server, agent, integration) và `tests/windows_manual.md` trên VM Windows 11, ghi vào từng dòng: tên test/bước thủ công, ngày chạy, kết quả đạt/không đạt. Không điền nếu chưa chạy.]

## 1. Sơ đồ ranh giới tin cậy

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

Tác nhân đối kháng chính: **(A) chính trẻ** trên máy (có quyền Standard User, có thể có kiến thức kỹ thuật); **(B) người lạ trong LAN**; **(C) phụ huynh sai mục đích** (muốn dùng OGK theo dõi người lớn); **(D) phụ huynh A đối với dữ liệu phụ huynh B**.

## 2. Bảng STRIDE

Ký hiệu: S giả mạo, T sửa đổi, R chối bỏ, I lộ thông tin, D từ chối dịch vụ, E leo quyền. "Rủi ro còn lại" là đánh giá của người soạn theo thiết kế, chưa kiểm chứng thực nghiệm.

| # | Loại | Tài sản | Tác nhân | Kịch bản tấn công (từng bước) | Biện pháp trong thiết kế (spec · module) | Rủi ro còn lại |
|---|---|---|---|---|---|---|
| 1 | S | Tính toàn vẹn sự kiện/báo cáo | Trẻ (A) hoặc người lạ LAN (B) | 1) Đọc cấu hình agent, thấy `server_url`. 2) Tự viết script gọi `POST /api/device/events` với dữ liệu giả để làm đẹp báo cáo. 3) Hoặc dựng server giả để agent gửi tới | Mọi API thiết bị yêu cầu JWT EdDSA 15 phút gắn `device_id`; refresh xoay vòng; agent kiểm tra pin trước mọi request, chỉ tin CA lab (spec 3.1, 5.1, 5.2 · `server/app/security/device_auth.py`, `agent/service/sync.py`). Token nằm trong `secrets` mã hóa DPAPI (`ogk_win/dpapi.py`) | Trẻ là admin cục bộ hoặc chiếm được SYSTEM thì đọc được token (xem dòng 9). Thấp với Standard User |
| 2 | T | Chính sách trong `policy_cache` | **Trẻ (A)** | 1) Tìm `ProgramData\OGK\agent.db`. 2) Sửa `body` để bỏ chặn/tăng quota, hoặc thay bằng bản cũ nới lỏng hơn (quay lui version). 3) Khởi động lại agent | ACL thư mục `OGK` chỉ SYSTEM + Administrators ghi (`ogk_win/acl.py`); chính sách ký **Ed25519**, agent chỉ giữ public key nên không giả được kể cả khi đọc được cấu hình; chấp nhận khi chữ ký hợp lệ ∧ `child_id` khớp ∧ `version` lớn hơn bản đang giữ; sai thì giữ bản cũ + audit (spec D2, 3.2 · `ogk_core/policy.py`) | Nếu trẻ có quyền admin có thể xóa cả `agent.db` hoặc gỡ agent: ngoài khả năng phần mềm, cần Standard User |
| 3 | T | Bộ đếm thời gian, `day_key`, lịch | **Trẻ (A)** | 1) Lùi đồng hồ Windows 3 giờ để quota "reset" hoặc để lách khung giờ. 2) Hoặc tiến đồng hồ để sang ngày mới. 3) Tắt mạng để agent không đối chiếu giờ server | `trusted_now = server_time_at_sync + (monotonic() − monotonic_at_sync)`; quota/`day_key`/lịch dùng `trusted_now`; lệch > 120s → audit `clock_tamper` + `device.clock_skew_sec`; offline khởi động lại: mốc = `max(wall_time, last_trusted_time)` (spec 3.4, M6 · `ogk_core/clock.py`) | Thấp khi agent chạy liên tục. Còn lại: tắt máy lâu khi offline rồi tiến đồng hồ (xem `BaoCaoKyThuatMang.md` M6) |
| 4 | R | Bằng chứng ai đã sửa luật | Phụ huynh (C/D) | 1) PH đổi luật nghiêm hơn. 2) Sau đó chối là không làm / trẻ nói bị đổi mà không báo | Mỗi `PUT policy` tạo version mới bất biến, ký, ghi `audit_log` (ts, actor, **ip**, action, old_json/new_json); trẻ xem được nhật ký (NT5, spec 2.1, 3.5 · `server/app/routers/reports.py`) | Nhật ký chỉ giữ 90 ngày (D9). Người có quyền ghi DB trực tiếp vẫn sửa được (không có chuỗi băm chống sửa trong spec) |
| 5 | I | Dữ liệu trẻ của PH khác | Phụ huynh A (D) | 1) Đăng nhập tài khoản A. 2) Gọi `GET /api/children/{id_của_B}/reports`, đổi `id` hàng loạt (IDOR). 3) Thử với `PATCH /api/requests/{id}`, `DELETE /api/devices/{id}` | Mọi hàm service nhận `owner_id` và lọc trong `WHERE`; không sở hữu → **404** (không phân biệt "không tồn tại"/"không có quyền") (spec 3.5 · `server/app/services/`). Test dự kiến: IDOR → 404 (spec 6.1) | Lỗi lập trình ở endpoint mới quên lọc `owner_id` |
| 6 | I | File DB SQLite, bản sao lưu | Người lạ có quyền đọc file (B) | 1) Lấy được file `.db` (máy chủ bị truy cập, sao lưu để lộ). 2) Đọc dữ liệu trẻ | Tối thiểu dữ liệu (không URL/tiêu đề/nội dung); chỉ `birth_year`; `nickname_enc`, `reply_enc` AES-GCM (khóa `OGK_DATA_KEY` ngoài DB); mật khẩu argon2id; token/mã chỉ lưu băm (spec 5.2 · `security/field_crypto.py`, `passwords.py`) | `event`, `audit_log` (gồm IP) không mã hóa → lộ lịch sử sử dụng 90 ngày. Khuyến nghị mã hóa đĩa máy chủ |
| 7 | D | Dịch vụ giám sát (DNS proxy, enforcer) | **Trẻ (A)** | 1) Mở Task Manager, "End task" tiến trình tray/service. 2) Hoặc `taskkill`, `sc stop`. 3) Hoặc kill tray để không bị tính giờ | Service chạy SYSTEM — Standard User không dừng được; Service Recovery khởi động lại sau 5s; `tray_supervisor` chạy lại tray ngay; tray bị kill chỉ làm đếm giờ chặt hơn (tray im lặng = đang dùng); tray khởi động 3 lần mà không lần nào trụ được 30 giây (kể cả khi khởi động xong rồi tự thoát) → tạm dừng kiểm soát + audit `tray_missing` + cảnh báo đỏ trên dashboard (spec 4.3, 4.5, 3.7 · `service/win_service.py`, `tray_supervisor.py`) | Thấp. Lưu ý: khi tray hỏng, agent cố ý **ngừng** kiểm soát (ưu tiên minh bạch) — đây là điểm có thể bị lợi dụng nếu trẻ làm tray không khởi động được; mức độ khả thi cần nhóm thử |
| 8 | D | API đăng nhập, tài khoản PH | Người lạ LAN (B) | 1) Dò mật khẩu `POST /api/auth/login`. 2) Flood API làm nghẽn / khóa tài khoản PH | argon2id, ≥ 10 ký tự; 5 lần sai → khóa 15 phút; `/api/auth/*` giới hạn theo IP bằng token bucket (10 token, nạp lại 10/phút — phút đầu có thể tới khoảng 20 request; lưu trong RAM, chỉ đúng với 1 tiến trình Uvicorn); Caddy là cổng duy nhất (spec 5.2 · `security/ratelimit.py`) | Khóa tạm có thể bị lợi dụng để khóa PH (DoS tài khoản). Rate limit mất khi khởi động lại; không chống DDoS thật |
| 9 | E | Quyền SYSTEM trên máy, cấu hình agent | **Trẻ (A)** | 1) Khởi động Safe Mode để service không chạy. 2) Hoặc boot USB (Linux live) đọc/sửa ổ đĩa. 3) Hoặc dùng tài khoản Windows khác / Guest. 4) Hoặc cố cài driver (VPN TAP) | Tài khoản trẻ là Standard User; service đăng ký ở `SafeBoot\Network`, Safe Mode tối thiểu không có mạng, lần khởi động thường sau phát hiện → audit `safe_mode_boot`; chính sách áp cho mọi phiên không phải admin, khuyến nghị tắt Guest; USB: khuyến nghị BitLocker + mật khẩu BIOS (spec 4.5, 5.3 dòng 9) | Safe Mode: Trung bình. USB: ngoài khả năng phần mềm (chấp nhận). Mọi thứ sụp đổ nếu trẻ biết mật khẩu admin Windows |
| 10 | — | Quyền riêng tư của người lớn | Phụ huynh sai mục đích (C) | 1) Cài OGK lên máy của vợ/chồng/đồng nghiệp rồi dùng để theo dõi. 2) Tạo hồ sơ "trẻ" với `birth_year` của người lớn. 3) Mong muốn agent chạy ẩn | Không có chế độ ẩn; biểu tượng khay bắt buộc và thông báo khởi động; tray không chạy thì agent không kiểm soát (spec 3.7); không thu nội dung/URL/ảnh/phím; ghép đôi cần xác nhận giám hộ (`enroll_code.guardian_confirmed`); server **từ chối khi `birth_year` cho thấy ≥ 18 tuổi**; README nêu phạm vi sử dụng hợp pháp (spec 5.2, 5.3 dòng 10) | `birth_year` do PH tự khai nên khai sai vẫn qua; người dùng thành thạo có thể sửa mã nguồn (mã mở). Biện pháp chỉ làm khó lạm dụng chứ không ngăn tuyệt đối |
| 11 | T/E | Bộ lọc DNS (bypass mạng) | **Trẻ (A)** | 1) Đổi DNS card mạng sang 8.8.8.8 (cần quyền admin nên thường thất bại). 2) Bật DoH trong trình duyệt. 3) Dùng DoT cổng 853. 4) Cài/dùng VPN hoặc proxy web công cộng | Watchdog 30s đặt lại DNS + audit `dns_reset`; Windows Firewall chặn cổng 53 tới mọi địa chỉ **trừ các IP DNS gốc** đã ghi lúc chiếm DNS (áp cho mọi tiến trình) và chặn cổng 853 (D8); canary `use-application-dns.net` + NXDOMAIN điểm cuối DoH; registry `DnsOverHttpsMode=off` (Chrome/Edge), registry `HKLM\SOFTWARE\Policies\Mozilla\Firefox\DNSOverHTTPS` (Firefox); nhóm `vpn_proxy` chặn theo tên miền (không có danh sách hash VPN client dựng sẵn — PH tự thêm tên tệp/SHA-256 vào danh sách ứng dụng chặn); không phải admin → không cài driver TAP (spec 4.1, 4.5 · `service/dns_proxy.py`, `ogk_win/netcfg.py`, `firewall.py`, `browser_policy.py`) | DoH tự dựng trên IP lạ, proxy web lạ, truy cập bằng IP, hỏi thẳng IP DNS gốc cổng 53 (`nslookup <miền> <IP DNS gốc>`): chấp nhận (mục 3). Hiệu quả thực tế: `[NHÓM ĐIỀN]` ở `BaoCaoKyThuatMang.md` M3 |
| 12 | S/E | Phiên đăng nhập, tài khoản thiết bị | Người lạ LAN (B) | 1) Đánh cắp refresh token (ví dụ từ bản sao đĩa) rồi dùng song song với agent thật. 2) Hoặc đánh cắp cookie phiên PH | Refresh xoay vòng, lưu `prev_refresh_hash`; dùng lại token cũ → thu hồi thiết bị + audit. Ngoại lệ: khi cặp token mới chưa từng được dùng (`pending_jti` còn), server coi là máy trẻ mất phản hồi và cấp lại cặp khác, cặp bị mất hết hiệu lực làm mới; `DELETE /api/devices/{id}` đặt `revoked_at`; cookie `HttpOnly; Secure; SameSite=Lax`, hạn 12 giờ, logout xóa phía server; CSRF token + `Origin` (spec 3.1, 5.2) | Kẻ trộm dùng token trước agent thật vẫn hợp lệ cho đến khi lần dùng lại của bên còn lại kích hoạt thu hồi |
| 13 | T | Bộ đếm thời gian (báo cáo nhàn rỗi của tray) | **Trẻ (A)** | 1) Đọc `tray.token` (phiên của trẻ đọc được, vì tray chạy bằng tài khoản trẻ). 2) Tự gửi `POST /idle` tới Local API với `idle_sec` rất lớn để agent tưởng máy đang nhàn rỗi và không trừ giờ, hoặc `fg_pid` của ứng dụng khác để báo cáo ghi sai tên. 3) Hoặc treo (suspend) tiến trình tray thật rồi gửi báo cáo giả | Local API chỉ nghe 127.0.0.1 và cần token; `IdleTracker` không cho "thời điểm nhập liệu cuối" lùi lại, nên số giây nhàn rỗi tăng nhanh hơn thời gian thực bị kẹp lại; tray im lặng = đang dùng (`service/enforcer.py`, `service/local_api.py`) | **Trung bình.** Mọi thứ tray báo đều do phiên của trẻ kiểm soát: treo tray thật rồi gửi báo cáo giả tăng đều theo thời gian thực thì sau 5 phút vẫn được coi là nhàn rỗi. Báo sai `fg_pid` chỉ làm lệch mục ứng dụng dùng nhiều (service chỉ nhận PID của tiến trình đang chạy thật), không đổi số phút đã dùng hay việc chặn. Chặn triệt để cần đo nhập liệu từ tiến trình SYSTEM — ngoài phạm vi |

Số dòng "chính trẻ là kẻ tấn công": 2, 3, 7, 9, 11 (5 dòng). Số dòng "lạm dụng làm stalkerware": 10.

## 3. Rủi ro chấp nhận

| Rủi ro | Lý do chấp nhận | Khuyến nghị |
|---|---|---|
| Truy cập trực tiếp bằng địa chỉ IP (không qua DNS) | Bộ lọc ở tầng DNS không thấy truy vấn tên miền; chặn đúng cần WFP, chi phí hiện thực cao, thuộc "CÓ THÌ TỐT"/ngoài phạm vi (spec 0, 4.5) | Nhóm có thể mô tả WFP như hướng mở rộng; PH cân nhắc kiểm tra thủ công |
| Khởi động từ USB | Ngoài khả năng của phần mềm chạy trong Windows | BitLocker + mật khẩu BIOS/UEFI |
| Safe Mode | Giảm thiểu bằng `SafeBoot\Network` và phát hiện lần khởi động sau, không ngăn được hoàn toàn | Mật khẩu BIOS; tài khoản trẻ Standard User |
| DoH tự dựng trên IP lạ | Không thể liệt kê mọi IP; chặn cổng 443 theo IP không khả thi | Danh sách IP DoH phổ biến trong firewall; theo dõi `domain_query` bất thường |
| Proxy web / dịch vụ vượt lọc lạ | Danh mục không bao giờ đầy đủ | Nhóm `vpn_proxy` cập nhật `categories.csv`; PH xem báo cáo |
| Hỏi thẳng IP của DNS gốc ở cổng 53 | Bộ chuyển tiếp của agent phải tới được DNS gốc; Windows Firewall ưu tiên luật chặn hơn luật cho phép nên không thể "chặn tất cả trừ tiến trình service", luật chặn vì vậy chừa các IP DNS gốc cho mọi tiến trình (`ogk_win/firewall.py`) | Trình duyệt dùng DNS hệ thống (127.0.0.1) nên vẫn bị lọc; hướng mở rộng: WFP lọc theo tiến trình |
| Đổi mạng khi service đang chạy | DNS gốc được ghi một lần lúc chiếm DNS; sang mạng khác thì DNS gốc cũ không tới được → mất phân giải tên cho tới khi khởi động lại service | `Restart-Service OGKAgent` sau khi đổi mạng; phù hợp máy bàn/VM của đồ án |
| Báo cáo nhàn rỗi giả (dòng 13) | Tray chạy trong phiên của trẻ nên không thể tin tuyệt đối | PH đối chiếu thời lượng trong báo cáo với thực tế |
| Trẻ có quyền admin Windows | Mọi biện pháp cục bộ đều có thể bị vô hiệu | Dùng tài khoản Standard User; PH giữ mật khẩu admin |
| Không cho người lớn tắt agent trái ý (không có anti-uninstall) | Danh mục cấm: không chống gỡ kiểu mã độc | Gỡ hợp pháp cần mật khẩu PH (online) hoặc quyền admin Windows (offline) |

## 4. Checklist OWASP ASVS (mức 1, chọn lọc)

> Ghi chú: chương ASVS ghi theo nhóm V2/V3/…; người soạn **không** ghi số mục chi tiết vì chưa đối chiếu với bản ASVS nhóm sử dụng `[cần đối chiếu văn bản gốc: phiên bản ASVS 4.0.x hay 5.0 và số mục]`. Cột "Đã kiểm thử" để trống cho nhóm: test dự kiến trong spec 6.1 chưa có kết quả chạy trong tài liệu này.

| # | Chương ASVS | Yêu cầu (rút gọn) | Cách đáp ứng trong thiết kế | Trạng thái | Đã kiểm thử |
|---|---|---|---|---|---|
| 1 | Xác thực | Mật khẩu có độ dài tối thiểu | ≥ 10 ký tự | Đã thiết kế | `[NHÓM ĐIỀN]` |
| 2 | Xác thực | Lưu mật khẩu bằng băm có salt, chậm | argon2id (`argon2-cffi`) | Đã thiết kế | `[NHÓM ĐIỀN]` |
| 3 | Xác thực | Chống dò mật khẩu | Khóa 15 phút sau 5 lần sai (`parent.failed_count`, `locked_until`). Ô gỡ cài đặt trên máy trẻ đếm riêng theo máy (`uninstall_denied` trong `audit_log`), nên trẻ không khóa được đăng nhập của phụ huynh | Đã thiết kế | `[NHÓM ĐIỀN]` |
| 4 | Xác thực | Giới hạn tần suất trên điểm đăng nhập | ≤ 10 req/phút/IP | Đã thiết kế | `[NHÓM ĐIỀN]` |
| 5 | Xác thực | Không tài khoản mặc định ẩn / bí mật trong mã | Khóa từ biến môi trường (`OGK_POLICY_SK`, `OGK_DATA_KEY`); `seed.py` tạo mật khẩu ngẫu nhiên và chỉ in một lần; mật khẩu công khai chỉ có khi chạy `--demo-data`; tài khoản cũ còn mật khẩu công khai thì được nhắc đổi bằng `--new-passwords` | Đã thiết kế | `[NHÓM ĐIỀN]` |
| 6 | Phiên | Token phiên ngẫu nhiên, đủ entropy | 32 byte ngẫu nhiên | Đã thiết kế | `[NHÓM ĐIỀN]` |
| 7 | Phiên | Không lưu token phiên dạng rõ ở server | DB lưu SHA-256 (`session.id_hash`) | Đã thiết kế | `[NHÓM ĐIỀN]` |
| 8 | Phiên | Cookie có cờ bảo vệ | `HttpOnly; Secure; SameSite=Lax` | Đã thiết kế | `[NHÓM ĐIỀN]` |
| 9 | Phiên | Hết hạn và logout vô hiệu hóa phiên | 12 giờ; logout xóa dòng | Đã thiết kế | `[NHÓM ĐIỀN]` |
| 10 | Phiên | Chống CSRF | `X-CSRF-Token` + kiểm tra `Origin` cho POST/PUT/PATCH/DELETE | Đã thiết kế | `[NHÓM ĐIỀN]` |
| 11 | Kiểm soát truy cập | Kiểm tra quyền ở phía server, mặc định từ chối | 3 vai trò `parent`, `child-view`, `admin`. API phụ huynh yêu cầu đúng vai trò `parent` (403) rồi kiểm tra sở hữu tại tầng truy vấn (404); `admin` chỉ quản lý tài khoản phụ huynh, gọi API về trẻ nhận 403 (`security/sessions_csrf.py`, `tests/server/test_admin.py`) | Đã thiết kế | `[NHÓM ĐIỀN]` |
| 12 | Kiểm soát truy cập | Chống IDOR | `owner_id` trong `WHERE`; 404 | Đã thiết kế | `[NHÓM ĐIỀN]` |
| 13 | Kiểm soát truy cập | Vai trò hạn chế chỉ làm được việc của mình | `child-view` chỉ đọc dữ liệu của chính trẻ và chỉ ghi được sự đồng ý + yêu cầu của chính trẻ (`/api/kid/consent`, `/api/kid/requests`; cookie SameSite=Lax + kiểm tra `Origin`); không sửa được luật, không gọi được API phụ huynh | Đã thiết kế | `[NHÓM ĐIỀN]` |
| 14 | Kiểm soát truy cập | Thu hồi quyền hiệu lực ngay | `device.revoked_at`; token bị từ chối | Đã thiết kế | `[NHÓM ĐIỀN]` |
| 15 | Kiểm tra đầu vào | Kiểm tra và ràng buộc dữ liệu đầu vào phía server | Lược đồ kiểm tra dữ liệu (`server/app/schemas.py`); `events[≤100]` | Đã thiết kế | `[NHÓM ĐIỀN]` |
| 16 | Kiểm tra đầu vào | Truy vấn tham số hóa, chống SQL injection | SQLAlchemy 2 (ORM/bind parameters) | Đã thiết kế | `[NHÓM ĐIỀN]` |
| 17 | Kiểm tra đầu vào | Chống ghi đè đồng thời | `PUT policy` với `base_version`, lệch → 409 | Đã thiết kế | `[NHÓM ĐIỀN]` |
| 18 | Kiểm tra đầu vào | Chống phát lại/trùng lặp | `idem_key` UNIQUE + `INSERT OR IGNORE`; `processed_cmds` | Đã thiết kế | `[NHÓM ĐIỀN]` |
| 19 | Mật mã | Thuật toán chuẩn, không tự chế | Ed25519, AES-GCM, SHA-256, argon2id | Đã thiết kế | `[NHÓM ĐIỀN]` |
| 20 | Mật mã | Quản lý khóa, không hardcode | Biến môi trường; DPAPI phạm vi máy phía agent | Đã thiết kế | `[NHÓM ĐIỀN]` |
| 21 | Mật mã | Giá trị ngẫu nhiên dùng CSPRNG | Token 32 byte, UUIDv4 `idem_key`, mã ghép 8 ký tự (nhóm cần xác nhận dùng `secrets`) | Đã thiết kế | `[NHÓM ĐIỀN]` |
| 22 | Ghi log | Ghi sự kiện bảo mật quan trọng | `audit_log`: sửa luật (cũ/mới), `clock_tamper`, `dns_reset`, `uninstall`, `uninstall_denied`, `tray_missing`, `safe_mode_boot`, `policy_fallback`, thu hồi thiết bị | Đã thiết kế | `[NHÓM ĐIỀN]` |
| 23 | Ghi log | Log có ai/khi nào/từ đâu | `actor`, `ts`, `ip` | Đã thiết kế | `[NHÓM ĐIỀN]` |
| 24 | Ghi log | Không ghi dữ liệu nhạy cảm vào log | Thiết kế chỉ lưu băm (`pw_hash`, `id_hash`, `refresh_hash`); nhóm cần rà log thực tế để chắc không in mật khẩu/token | Đã thiết kế | `[NHÓM ĐIỀN]` |
| 25 | Cấu hình TLS | Mã hóa mọi kênh, phiên bản TLS an toàn | Caddy TLS 1.2+; Next/Uvicorn chỉ loopback | Đã thiết kế | `[NHÓM ĐIỀN]` |
| 26 | Cấu hình TLS | Xác thực máy chủ phía client | Agent chỉ tin CA lab + ghim `spki_sha256` | Đã thiết kế | `[NHÓM ĐIỀN]` |
| 27 | Toàn vẹn dữ liệu | Cập nhật cấu hình có chữ ký | Chính sách Ed25519, chống quay lui | Đã thiết kế | `[NHÓM ĐIỀN]` |
| 28 | Bảo vệ dữ liệu | Không thu dữ liệu không cần thiết | Mục "KHÔNG thu thập" trong `PRIVACY.md`; thời hạn 90 ngày | Đã thiết kế | `[NHÓM ĐIỀN]` |

## 5. Việc nhóm cần làm để tài liệu này đủ sức vấn đáp

1. Chạy các test được liệt kê và điền cột "Đã kiểm thử".
2. Thử từng dòng "chính trẻ là kẻ tấn công" (2, 3, 7, 9, 11) trên VM Windows bằng tài khoản Standard User, ghi kết quả thật (kể cả khi vượt được).
3. Tự trả lời: vì sao dòng 7 để agent *ngừng kiểm soát* khi tray hỏng, và đánh đổi đó nằm ở đâu?
