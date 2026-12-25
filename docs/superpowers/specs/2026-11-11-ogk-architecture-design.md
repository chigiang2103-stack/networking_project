# OGK — Kiến trúc hệ thống hỗ trợ quản lý việc sử dụng máy tính của trẻ em

- **Ngày:** 2026-11-11
- **Nguồn yêu cầu:** `content/QuanLyMayTinhTreEm.docx` (đề bài đồ án, 6 tuần)
- **Trạng thái:** Đã duyệt từng phần trong buổi brainstorming; chờ duyệt bản viết.

---

## 0. Bối cảnh và quyết định đã chốt

**Mục tiêu:** Sản phẩm đồng hành cùng cha mẹ — *"công cụ đồng hành, không phải phần mềm theo dõi lén"* — đạt toàn bộ yêu cầu **BẮT BUỘC + NÊN CÓ** của đề bài, kèm báo cáo kỹ thuật mạng M1–M6.

| # | Quyết định | Lý do ngắn |
|---|---|---|
| D1 | Agent: **1 Windows Service (asyncio) + 1 tiến trình Tray**; lõi logic thuần Python `ogk_core` tách khỏi adapter Windows `ogk_win` | Đơn giản, unit test chạy được trên Mac |
| D2 | Chính sách ký bằng **Ed25519**; agent chỉ giữ public key | Trẻ đọc được cấu hình agent cũng không giả mạo được chính sách (HMAC thì giả được) |
| D3 | Dashboard: **Next.js 16** (thư mục `next-app/` đổi tên thành `dashboard/`) chỉ làm UI; toàn bộ logic/auth ở **FastAPI** | Dùng lại dự án có sẵn; một nguồn sự thật |
| D4 | Tray: **pystray + pywebview** (mở trang `/kid`); overlay khóa/chặn/đếm ngược bằng **tkinter** cục bộ | Tái dùng UI báo cáo (NT5); overlay chạy được khi mất mạng |
| D5 | Chính sách hết hạn: **lai, N = 7 ngày** → chuyển sang *chính sách an toàn mặc định 6–11 tuổi* nhúng sẵn trong agent | Không thành khóa vĩnh viễn (NT6), không mở toang khi trẻ rút mạng |
| D6 | Môi trường: code trên macOS, agent chạy trên **VM Windows 11**, server + dashboard trên Mac trong **LAN**, CA tự ký | Theo hạ tầng hiện có |
| D7 | **Caddy** làm lớp TLS duy nhất trước Next.js và Uvicorn (một origin) | `next start` không hỗ trợ HTTPS; cookie `Secure` cần HTTPS trên điện thoại |
| D8 | Chặn cổng 53/853 ra ngoài bằng **Windows Firewall** (trừ tiến trình service) | Biện pháp mạnh nhất chống đổi DNS/DoT trong phạm vi NÊN CÓ |
| D9 | Mọi dữ liệu (kể cả `audit_log`) lưu **90 ngày** | Đồng nhất, tối thiểu dữ liệu |
| D10 | Kế hoạch triển khai **tuần tự** (chưa chia người) | Chưa xác định phân công |

**Ngoài phạm vi (CÓ THÌ TỐT, không lên kế hoạch):** thưởng giờ theo nhiệm vụ, TOTP, nghỉ mắt 20-20-20, chế độ tạm nghỉ của phụ huynh, proxy HTTP(S)/WFP. Kiến trúc không chặn việc thêm sau.

**Danh mục cấm (tuân thủ tuyệt đối):** không đọc nội dung tin nhắn/email/tài liệu; không ẩn tiến trình/dịch vụ, không rootkit, không chống gỡ kiểu mã độc; không gửi dữ liệu cho bên thứ ba; không thử trên trẻ thật hoặc máy người khác khi chưa đồng ý; bộ tên miền kiểm thử không chứa nội dung người lớn thật.

---

## 1. Thành phần và cấu trúc thư mục

```
networking_project/
├── agent/                      # Python 3.11+, chạy trên Windows 10/11 x64
│   ├── ogk_core/               # THUẦN PYTHON – không import pywin32; test trên Mac
│   │   ├── clock.py            # đồng hồ tin cậy: monotonic + giờ server (M6)
│   │   ├── screentime.py       # bộ đếm theo ngày + theo nhóm app, cảnh báo 10/5/1', ân hạn 60s
│   │   ├── schedule.py         # ma trận 7×48 → cho phép/khóa tại thời điểm t
│   │   ├── domain_rules.py     # khớp miền + miền con, SafeSearch, DoH, miễn chặn NT6
│   │   ├── app_rules.py        # khớp SHA-256 trước, tên tiến trình sau
│   │   ├── policy.py           # verify Ed25519, chống quay lui version, hết hạn 7 ngày → mặc định
│   │   ├── exempt.py           # danh sách miễn chặn vĩnh viễn NT6 (hardcode)
│   │   ├── events.py           # schema sự kiện + idempotency key
│   │   └── dns_packet.py       # parse/build gói DNS (dnslib)
│   ├── ogk_win/                # ADAPTER WINDOWS (pywin32 / psutil / ctypes)
│   │   ├── sessions.py         # WTS: liệt kê phiên, WTSDisconnectSession
│   │   ├── processes.py        # liệt kê tiến trình theo phiên, hash exe, kill tree
│   │   ├── netcfg.py           # đọc/đặt DNS card mạng, DnsFlushResolverCache
│   │   ├── firewall.py         # luật OGK-* (netsh advfirewall)
│   │   ├── browser_policy.py   # registry Chrome/Edge DoH off, Firefox policies.json
│   │   ├── acl.py              # ACL ProgramData\OGK
│   │   └── dpapi.py            # CryptProtectData phạm vi máy
│   ├── service/                # tiến trình LocalSystem
│   │   ├── main.py             # win32serviceutil + vòng lặp asyncio; SvcOtherEx nhận SESSIONCHANGE
│   │   ├── dns_proxy.py        # UDP + TCP 127.0.0.1:53 / [::1]:53 → upstream
│   │   ├── enforcer.py         # quét tiến trình 1s, tick đếm giờ, khóa phiên
│   │   ├── sync.py             # heartbeat 60s, GET /policy, đẩy sự kiện theo lô
│   │   ├── ws_client.py        # lệnh khẩn
│   │   ├── local_api.py        # HTTP 127.0.0.1:47600 cho Tray
│   │   ├── tray_supervisor.py  # khởi chạy lại tray trong phiên người dùng
│   │   └── store.py            # SQLite ProgramData\OGK\agent.db
│   ├── tray/                   # tiến trình chạy quyền người dùng
│   │   ├── main.py             # pystray: icon, menu, toast, báo idle_sec mỗi 5s
│   │   ├── overlay.py          # tkinter: màn khóa, "vì sao bị chặn", đếm ngược ân hạn
│   │   └── webview.py          # pywebview mở /kid
│   ├── config.example.json     # server_url, spki_sha256
│   ├── install.ps1 / uninstall.ps1
│   └── requirements.txt
├── server/                     # FastAPI + SQLAlchemy 2 + Alembic + SQLite (WAL) + Uvicorn
│   ├── app/
│   │   ├── main.py
│   │   ├── routers/            # auth, enroll, device, children, devices, policy, commands,
│   │   │                       # reports, requests, audit, kid
│   │   ├── models/  schemas/  services/
│   │   ├── security/           # passwords, sessions_csrf, device_jwt, policy_sign,
│   │   │                       # field_crypto (AES-GCM), ratelimit
│   │   ├── ws/hub.py           # WebSocket hub theo device_id (cùng tiến trình)
│   │   └── jobs/retention.py   # xóa dữ liệu > 90 ngày, chạy hằng ngày
│   ├── migrations/             # Alembic
│   ├── seed.py                 # tài khoản (mật khẩu ngẫu nhiên; công khai khi --demo-data) + categories
│   └── requirements.txt
├── dashboard/                  # Next.js 16 + React 19 + shadcn (base-nova) + Tailwind 4
│   └── app/
│       ├── (parent)/…          # login, children, devices, schedule, rules, requests, reports, audit
│       └── kid/…               # "Hôm nay em đã dùng gì", nhật ký luật, "Ứng dụng ghi nhận gì về em"
├── deploy/Caddyfile
├── scripts/
│   ├── make_ca.py              # CA lab + cert server (SAN: IP LAN, ogk.lab)
│   └── bench/                  # đo M4
├── data/                       # dùng chung cho server và agent (agent đóng gói bản sao khi cài)
│   ├── categories.csv          # ≥ 200 miền, 6 nhóm (+ nhóm phụ vpn_proxy, doh)
│   ├── default_policy.json     # chính sách an toàn mặc định 6–11 tuổi (v1 của trẻ mới + fallback 7 ngày)
│   └── testset_domains.csv     # bộ kiểm thử 50 + 20 miền theo Phụ lục đề bài
├── tests/  agent/  server/  integration/  windows_manual.md
└── docs/   BaoCao.docx  BaoCaoKyThuatMang.pdf  PRIVACY.md  PRIVACY_KID.md
            THREATMODEL.md  AI_USAGE.md  superpowers/
```

**Quy tắc ranh giới:** `ogk_core` không import gì từ `ogk_win`/`service`. `service` nhận adapter qua một đối tượng `WinAdapter` (Protocol); test dùng `FakeWinAdapter`.

### Đường kết nối

```
Điện thoại / trình duyệt PH ─┐                         ┌─ /         → Next.js  127.0.0.1:3000
                              ├─ https://ogk.lab:443 ───┤
Agent (máy trẻ) ─────────────┘  (Caddy, TLS1.2+, CA lab) └─ /api, /ws → Uvicorn  127.0.0.1:8000

Tray (phiên người dùng) ──HTTP 127.0.0.1:47600 + X-OGK-Local──► Service (SYSTEM)
```

### Phụ thuộc

- **Server:** fastapi, uvicorn, sqlalchemy, alembic, argon2-cffi, cryptography, pyjwt, pytest, httpx.
- **Agent:** pywin32, psutil, dnslib, cryptography, httpx, websockets, tldextract (snapshot offline, không tải mạng), pystray, pillow, pywebview, pytest.
- **Dashboard:** đã có; biểu đồ vẽ bằng HTML/CSS (`day-strip`, `week-bars`, `bar-list`), không cần thư viện.
- **Hạ tầng:** Caddy (`brew install caddy`).

---

## 2. Mô hình dữ liệu

### 2.1 Server

```
parent 1 ──< child 1 ──< device
   │           ├──< policy (bất biến, mỗi version 1 dòng)
   │           ├──< kid_request
   │           └──< event >── device
   └──< session        audit_log    command >── device    enroll_code >── child
```

| Bảng | Cột | Ghi chú |
|---|---|---|
| `parent` | id, email UNIQUE, pw_hash, failed_count, locked_until, role (`parent`/`admin`), created_at | argon2id |
| `session` | id_hash PK, parent_id, csrf_token, ip, expires_at | 12 giờ; logout xóa dòng |
| `child` | id, parent_id, nickname_enc, birth_year, created_at, consent_at | Chỉ năm sinh; nickname AES-GCM; `consent_at` = lần đầu trẻ bấm "Em đã hiểu và đồng ý" (NĐ 13/2023, migration 0002) |
| `daily_usage` | (device_id, day) PK, child_id, used_sec | Cập nhật từ heartbeat; nguồn cho biểu đồ thời lượng ngày/tuần |
| `device` | id, child_id, name, fingerprint_hash, refresh_hash, prev_refresh_hash, pending_jti, revoked_at, last_seen, applied_version, clock_skew_sec, paused | `paused` = agent đang tạm dừng kiểm soát (4.3), migration 0005 |
| `enroll_code` | code_hash, child_id, created_by, expires_at (+10'), used_at, guardian_confirmed | Điểm ghi nhận đồng ý (NĐ 13/2023) |
| `policy` | id, child_id, version, body_json, signature, created_by, created_at | UNIQUE(child_id, version) |
| `event` | id, idem_key UNIQUE, ts, device_id, child_id, type, subject, duration_sec, policy_id | Đúng lược đồ đề bài + idem_key |
| `command` | id, device_id, type, minutes, created_at, delivered_at, acked_at | type ∈ {lock_now, unlock, add_minutes, take_break (khóa N phút rồi tự mở), lift_limit (bỏ hạn mức thời gian của riêng hôm nay, khung giờ giữ nguyên), wipe_local} |
| `kid_request` | id, child_id, device_id, type, subject, minutes, status, reply_enc, created_at, resolved_at | type ∈ {more_time, wrong_block}; status ∈ {pending, approved, denied} |
| `audit_log` | id, ts, actor, ip, action, child_id, target, old_json, new_json | actor = `parent:<id>` / `device:<id>` / `system` |
| `category` | domain PK, category | nạp từ CSV |
| `app_signature` | sha256 PK, name, category | |

`event.type` ∈ {app_start, app_stop, domain_query, blocked_app, blocked_domain, quota_warning, locked, unlock_request, override_granted} — **không mở rộng**. Các tình huống khác (clock_tamper, policy_fallback, uninstall, uninstall_denied, tray_missing, safe_mode_boot, dns_reset) ghi vào `audit_log`.

### 2.2 Nội dung chính sách (được ký)

```json
{ "schema": 1, "child_id": 3, "version": 17, "issued_at": "2026-11-11T08:00:00Z",
  "expires_after_days": 7, "author": "Bố/Mẹ (parent:1)",
  "quota":   { "weekday_min": 90, "weekend_min": 120,
               "groups": { "game": 45, "education": null } },
  "schedule": ["<48 ký tự 0/1>", "… ×7, index 0 = Thứ Hai"],
  "apps":    { "block": [{"name": "game.exe", "sha256": "…"}], "allow": [],
               "group_of": { "<sha256>": "game" } },
  "domains": { "block": [], "allow": [], "block_categories": ["social", "inappropriate"],
               "safesearch": true, "block_doh": true } }
```

Chữ ký tính trên JSON chuẩn hóa (`sort_keys=True, separators=(",", ":")`, UTF-8). Danh sách miễn chặn NT6 **không nằm trong chính sách** — hardcode trong `ogk_core/exempt.py`.

### 2.3 Agent (`ProgramData\OGK\agent.db`, ACL: SYSTEM + Administrators ghi)

| Bảng | Nội dung |
|---|---|
| `policy_cache` | version, body, signature, received_server_time |
| `usage` | (day_key, group) → used_sec; `day_key` tính từ giờ tin cậy, múi giờ Asia/Ho_Chi_Minh |
| `event_queue` | idem_key (UUIDv4), json, sent |
| `clock` | server_time_at_sync, monotonic_at_sync, last_trusted_time |
| `secrets` | device_id, refresh_token, policy_pubkey — mã hóa DPAPI (máy) |
| `processed_cmds` | cmd_id (chống thực thi lệnh hai lần) |

`spki_sha256` và `server_url` đọc từ `config.json` cài kèm. `categories.csv` và `default_policy.json` được cài cùng agent từ `data/`; agent tra nhóm của tên miền từ bảng này khi áp `block_categories`.

### 2.4 Lưu trữ và xóa

- Job hằng ngày xóa `event`, `kid_request`, `command`, `audit_log`, `daily_usage` có thời điểm > 90 ngày, và xóa `session` đã hết hạn.
- "Xóa toàn bộ dữ liệu của con tôi": server xóa `event` + `kid_request` + `daily_usage` của trẻ, tạo `command wipe_local` cho mọi thiết bị của trẻ (giao qua WS, hoặc heartbeat nếu offline); agent xóa `usage` + `event_queue`; ghi đúng một dòng audit.

---

## 3. Giao thức và API

### 3.1 Vòng đời thiết bị

1. Phụ huynh `POST /api/children/{id}/enroll-codes` (xác nhận là người giám hộ) → mã 8 ký tự, hạn 10 phút.
2. Agent kết nối TLS, **kiểm tra pin trước mọi request** → `POST /api/enroll {code, fp_hash, device_name}` → `{device_id, access_token, refresh_token, policy_pubkey, server_time}`.
3. Agent mở WS `/ws/device`, gửi token trong tin nhắn đầu tiên.
4. Heartbeat mỗi 60s.
5. Refresh: `POST /api/device/token/refresh` xoay vòng; refresh cũ bị dùng lại sau khi cặp mới đã được dùng → thu hồi thiết bị + audit; cặp mới chưa từng được dùng (phản hồi bị mất) → cấp lại cặp khác (`device.pending_jti`, migration 0004).
6. Gỡ thiết bị: `DELETE /api/devices/{id}` → `revoked_at`; mọi token bị từ chối.

`fp_hash = SHA-256(MachineGuid ‖ salt_cố_định)`; server không thấy giá trị gốc. Access token: JWT EdDSA 15 phút, claim `sub=device_id`, `typ=device`.

### 3.2 API thiết bị (Bearer)

| Endpoint | Request | Response |
|---|---|---|
| `POST /api/device/heartbeat` | policy_version, day, used_today_sec, state, wall_time, queue_len | latest_version, server_time, commands[], replies[], elsewhere{used_sec, groups_sec, bonus_min, no_limit} (hôm nay, trên các máy khác của trẻ) |
| `POST /api/device/kid-link` | — | {url} — link `/kid?t=<token một lần, 5 phút>` |
| `GET /api/device/policy` | — | {body, signature} |
| `POST /api/device/events` | events[≤100] (có idem_key) | {accepted, duplicates} — `INSERT OR IGNORE` |
| `POST /api/device/requests` | type, subject, minutes | {id} |
| `POST /api/device/audit` | action, detail | — |
| `POST /api/device/uninstall` | parent_password | {ok} → ghi audit `uninstall`; sai → audit `uninstall_denied`, 5 lần trong 15 phút thì 423, không khóa đăng nhập của phụ huynh |

**Chấp nhận chính sách** khi: chữ ký hợp lệ ∧ `child_id` khớp ∧ `version` > bản đang giữ. Sai → giữ bản cũ + audit.

### 3.3 Lệnh khẩn (< 5 giây)

1. Server ghi `command` rồi đẩy `{cmd_id, type, minutes}` qua WS.
2. Agent thực thi → gửi `{ack: cmd_id}` → server đặt `acked_at`.
3. WS đứt → lệnh giao kèm heartbeat; agent bỏ qua `cmd_id` đã có trong `processed_cmds`. Lệnh hết hạn thì không giao nữa: `add_minutes`/`lift_limit` chỉ trong ngày gửi (giờ Việt Nam), `take_break` chỉ trong số phút nghỉ; `lock_now`/`unlock`/`wipe_local` chờ tới khi máy online.
4. Sửa chính sách → server đẩy `{type: "policy_changed"}` → agent `GET /policy` ngay (heartbeat 60s là dự phòng).
5. Ping 20s; reconnect backoff 1–30s có jitter.

### 3.4 Đồng bộ thời gian (M6)

```
trusted_now = server_time_at_sync + (monotonic() − monotonic_at_sync)
```

- Quota, `day_key`, lịch đều dùng `trusted_now`.
- `|wall_time − trusted_now| > 120s` → audit `clock_tamper`, gửi kèm heartbeat; server lưu `device.clock_skew_sec`.
- Khởi động lại khi offline: mốc = `max(wall_time, last_trusted_time)`; không bao giờ lùi về quá khứ so với `last_trusted_time`.

### 3.5 API phụ huynh (cookie phiên; `X-CSRF-Token` + kiểm tra `Origin` cho mọi thao tác ghi)

- Xác thực: `POST /api/auth/login`, `POST /api/auth/logout`, `GET /api/auth/me` (trả csrf_token).
- Trẻ: `GET|POST /api/children`, `GET|PATCH|DELETE /api/children/{id}`.
- Ghép đôi: `POST /api/children/{id}/enroll-codes`; thiết bị: `GET /api/children/{id}/devices`, `DELETE /api/devices/{id}`.
- Chính sách: `GET|PUT /api/children/{id}/policy` — PUT nhận `base_version` (khác bản hiện tại → 409, chống ghi đè giữa hai tab), tạo version mới, ký, audit (cũ/mới), đẩy `policy_changed`.
- Lệnh: `POST /api/devices/{id}/commands`.
- Báo cáo: `GET /api/children/{id}/reports?range=day|week[&format=csv]` (đề bài cho phép PDF **hoặc** CSV → chỉ làm CSV) — thời lượng theo ngày/tuần, top 10 app, top 10 miền, số lần chặn.
- Yêu cầu của trẻ: `GET /api/children/{id}/requests`, `PATCH /api/requests/{id}` (duyệt → tạo `add_minutes` hoặc thêm miền vào allow, ghi `override_granted`).
- Nhật ký: `GET /api/children/{id}/audit?page=`.
- Dữ liệu: `DELETE /api/children/{id}/data`; liên kết cho trẻ: `POST /api/children/{id}/kid-link` → `{url}` (cùng định dạng với `/api/device/kid-link`).

**Chống IDOR:** mọi hàm service nhận `owner_id` và lọc trong `WHERE`; không sở hữu → **404**.

### 3.6 Màn hình cho trẻ (vai trò `child-view`: đọc, và chỉ ghi hành động của chính trẻ)

Tray gọi local API `GET /kid-link` → service gọi `POST /api/device/kid-link` → server trả URL chứa **token một lần** (JWT `typ=kid_link`, `sub=child_id`, hạn 5 phút) → pywebview mở URL → trang gọi `POST /api/kid/session {token}` → cookie `ogk_kid` (JWT `typ=kid_session`, hạn 12 giờ, HttpOnly; Secure; SameSite=Lax) → `GET /api/kid/today | week | audit`. Không lưu token dài hạn nào; Cùng nguồn dữ liệu với báo cáo phụ huynh (NT5). Trẻ ghi được đúng hai việc của mình: `POST /api/kid/consent` (ghi `child.consent_at` một lần + audit `child.consent`) và `POST /api/kid/requests` (xin thêm giờ kèm lý do / báo chặn nhầm; gắn vào máy dùng gần nhất của trẻ, 409 nếu chưa có máy). Hai route ghi này cần cookie `ogk_kid` (SameSite=Lax) và header `Origin` trùng `OGK_ORIGIN`. Đọc thêm: `GET /api/kid/me` (tên, `consent_at`, đã dùng, hạn mức hôm nay, lịch hôm nay), `GET /api/kid/requests`.

### 3.7 Local API (service lắng nghe `127.0.0.1:47600`)

Header `X-OGK-Local` = nội dung `ProgramData\OGK\tray.token` (ACL: SYSTEM + người dùng tương tác được đọc).

| Endpoint | Mục đích |
|---|---|
| `GET /status` | còn lại bao lâu, khóa/không, lý do, ai đặt luật |
| `POST /idle {idle_sec, fg_pid}` | tray báo thời gian rảnh và PID của cửa sổ phía trước mỗi 5s |
| `GET /notices` | long-poll: các lần chặn để hiện cửa sổ giải thích |
| `POST /request` | "Xin thêm giờ" / "Em nghĩ trang này bị chặn nhầm" |
| `GET /kid-link` | token mở trang `/kid` |
| `POST /uninstall` | chuyển mật khẩu phụ huynh tới server |

**Giám sát tray (NT1):** tray bị kill → service chạy lại ngay. Tray không khởi động được 3 lần liên tiếp → service **tạm dừng kiểm soát**, audit `tray_missing`, heartbeat gửi `state = paused`, dashboard hiện cảnh báo đỏ cho phụ huynh. Agent không bao giờ kiểm soát khi trẻ không nhìn thấy biểu tượng.

---

## 4. Luồng thực thi

### 4.1 DNS proxy (M1, M2)

**Khởi động:** ghi lại DNS gốc từng card (làm upstream) → đặt DNS card = `127.0.0.1` / `::1` → tạo luật firewall `OGK-*` → flush cache. **Dừng hẳn / gỡ:** khôi phục DNS gốc, xóa luật `OGK-*`.

**Khung giờ nhóm** (`quota.windows[nhóm] = {days, start, end}`, thứ Hai đầu tiên, giờ Việt Nam): ngoài khung giờ, ứng dụng thuộc nhóm bị đóng và tên miền nhóm đó ở mức "Hạn chế" bị chặn, như khi hết ngân sách nhóm. Heartbeat gửi thêm `groups_sec` (giây theo nhóm hôm nay), server lưu ở `daily_usage.groups_json` (migration 0003) để hiện trạng thái nhóm và tỉ lệ theo nhóm trong báo cáo.

**Thứ tự quyết định** (chuẩn hóa: chữ thường, bỏ dấu chấm cuối; khớp miền con bằng duyệt hậu tố):

1. Miễn chặn NT6 → chuyển tiếp.
2. `use-application-dns.net` → NXDOMAIN.
3. Điểm cuối DoH/DoT (khi `block_doh`) → NXDOMAIN.
4. `allow` của phụ huynh → bỏ qua bước 5 (vẫn qua SafeSearch).
5. `block`, nhóm thuộc `block_categories`, hoặc nhóm thuộc `limit_categories` ("Hạn chế") đã dùng hết ngân sách `quota.groups` hôm nay → `0.0.0.0` / `::`, TTL 60; event `blocked_domain`; notice cho tray (≤ 1 lần/60s/miền). Chặn đứng trước SafeSearch để chặn nhóm Giải trí cũng chặn được youtube.com.
6. SafeSearch (khi `safesearch`): `google.*` (mọi tên miền quốc gia) → CNAME `forcesafesearch.google.com`; `www.bing.com`/`cn.bing.com` → `strict.bing.com`; `youtube.com`/`www.youtube.com`/`m.youtube.com` → `restrict.youtube.com`; `duckduckgo.com` → `safe.duckduckgo.com`. Proxy phân giải đích và trả CNAME + A.
7. Còn lại → chuyển tiếp; cache RAM theo TTL; timeout upstream 2s. Tên thuộc nhóm "Hạn chế" được trả TTL ≤ 60s và đánh dấu nhóm đó "đang dùng" trong 5 phút; enforcer cộng thời gian đó vào ngân sách nhóm như với ứng dụng. Ước lượng theo truy vấn DNS: một trang giữ một kết nối lâu sẽ bị tính thiếu.

**NT4 với HTTPS:** không thể hiện trang chặn mà không lỗi chứng chỉ → tray hiện cửa sổ giải thích ngay: tên miền, nhóm, ai đặt luật, ngày đặt, nút "Em nghĩ trang này bị chặn nhầm".

**Event `domain_query`:** gộp theo (eTLD+1, khung 5 phút); `subject` là eTLD+1.

**Lý do chọn DNS proxy (M2):** so với hosts (không hỗ trợ miền con/SafeSearch động), proxy HTTP(S) (phải MITM TLS), WFP (chi phí hiện thực cao) — DNS proxy cân bằng tốt nhất giữa độ chính xác, chi phí và hiệu năng; giới hạn: không chặn được truy cập bằng IP.

### 4.2 Kiểm soát ứng dụng

- Quét mỗi 1s (psutil), chỉ tiến trình thuộc phiên người dùng không phải admin.
- PID mới → SHA-256 exe, cache theo (path, size, mtime).
- Khớp **hash trước**, tên sau; hash cũng xác định nhóm cho ngân sách.
- Chặn → kill cây tiến trình, event `blocked_app`, notice cho tray. Event `app_start`/`app_stop` cho tiến trình có cửa sổ (lọc theo danh sách tiến trình hệ thống bỏ qua). *Triển khai thực tế:* service ở session 0 không thấy cửa sổ, nên tray báo PID của cửa sổ phía trước, service tra tên và chỉ cộng giờ khi máy không khóa và không nhàn rỗi; `app_stop.duration_sec` là số giây ở phía trước của một đoạn tối đa 5 phút; khóa của `group_of` là SHA-256 hoặc tên tệp chữ thường; khiếu nại "chặn nhầm" chỉ áp dụng cho tên miền.
- `# shortcut: polling 1s nên app có thể chạy ≤1s trước khi bị kill; nâng cấp lên WMI Win32_ProcessStartTrace nếu cần nhanh hơn.`

### 4.3 Đếm giờ và khóa máy

- Service (session 0) nhận lock/unlock/logon/logoff qua `SERVICE_CONTROL_SESSIONCHANGE`.
- Tray đọc `GetLastInputInfo`, gửi `idle_sec` mỗi 5s. **Tray im lặng → coi như đang dùng** (fail-safe: kill tray chỉ làm việc đếm chặt hơn).
- Mỗi tick (Δ theo monotonic): nếu phiên mở khóa ∧ idle < 300s → cộng Δ vào bộ đếm tổng và bộ đếm của mỗi nhóm có tiến trình đang chạy.
- Còn 10/5/1 phút → `quota_warning` + toast. Về 0 → overlay tkinter đếm ngược 60s → `WTSDisconnectSession` → event `locked`. Đăng nhập lại khi còn bị khóa → ngắt lại trong 1–2s.
- Lịch 7×48: ngoài khung cho phép → ngắt phiên trong ≤ 5s.
- Lệnh `add_minutes` → cộng vào quota hôm nay, event `override_granted`.
- **Hạn mức tính theo trẻ, không theo máy:** mỗi heartbeat mang về số giây, phút cộng thêm và lệnh bỏ hạn mức hôm nay của các máy khác; máy trừ chúng vào hạn mức của mình. Trễ tối đa một heartbeat (60s); máy offline dùng số cuối cùng đã nhận.
- **NT6:** dùng màn hình khóa của Windows (không thay thế) → cuộc gọi khẩn cấp và trợ năng của OS luôn khả dụng.

### 4.4 Chính sách hết hạn (D5)

`trusted_now − max(issued_at, lần cuối heartbeat xác nhận bản đang giữ là mới nhất) > 7 ngày` mà chưa nhận bản mới → dùng `default_policy.json` (lọc DNS nhóm `social` + `game` + `inappropriate` + `vpn_proxy`, quota 90/120 phút, lịch 06:00–21:00), thông báo cho trẻ qua tray, audit `policy_fallback`. Có mạng lại → nhận bản mới bình thường.

### 4.5 Chống vượt rào (M3)

| Kỹ thuật | Biện pháp | Rủi ro còn lại |
|---|---|---|
| Đổi DNS thủ công | Trẻ không phải admin; watchdog 30s đặt lại DNS + audit `dns_reset`; firewall chặn 53/853 ra ngoài trừ tiến trình service | Thấp |
| DNS-over-HTTPS | Canary + NXDOMAIN cho điểm cuối DoH; registry `DnsOverHttpsMode=off` (Chrome/Edge), `policies.json` (Firefox); firewall chặn 443 tới IP DoH phổ biến | DoH tự dựng trên IP lạ |
| DNS-over-TLS | Chặn cổng 853 | Thấp |
| VPN / proxy công cộng | Nhóm `vpn_proxy` trong bảng phân loại; chặn hash VPN client phổ biến; không phải admin → không cài được driver TAP | Proxy web lạ — chấp nhận, ghi tài liệu |
| Truy cập trực tiếp bằng IP | DNS không bắt được | Chấp nhận; WFP là hướng mở rộng |
| Safe Mode | Đăng ký service trong `SafeBoot\Network`; Safe Mode tối thiểu không có mạng; lần khởi động thường kế tiếp phát hiện → audit `safe_mode_boot` | Trung bình; khuyến nghị mật khẩu BIOS |
| Khởi động từ USB | Ngoài khả năng phần mềm | Khuyến nghị BitLocker + mật khẩu BIOS |
| Tài khoản Windows khác | Áp chính sách cho mọi phiên không phải admin; khuyến nghị tắt Guest | Thấp |
| Kết thúc tiến trình | Service SYSTEM; Service Recovery khởi động lại sau 5s; tray bị kill → chạy lại | Thấp |
| Chỉnh đồng hồ | Mục 3.4 | Thấp |

**Gỡ cài đặt hợp pháp:** tray hỏi mật khẩu phụ huynh → `POST /api/device/uninstall` → server kiểm tra → audit `uninstall` → `uninstall.ps1` khôi phục DNS, xóa luật firewall, xóa registry policy trình duyệt, gỡ service. Offline → bắt buộc quyền admin Windows (UAC).

---

## 5. Bảo mật

### 5.1 Kênh truyền

- Caddy kết thúc TLS 1.2+ bằng chứng chỉ từ CA lab (`scripts/make_ca.py`); Next.js và Uvicorn chỉ lắng nghe loopback.
- VM Windows và điện thoại cài CA lab.
- Agent: `SSLContext` **chỉ tin CA lab** (không dùng kho hệ thống) + so `spki_sha256` của chứng chỉ server; không khớp → từ chối, ghi log cục bộ.

### 5.2 Yêu cầu F5

| Hạng mục | Cách làm |
|---|---|
| Mật khẩu | argon2id (`argon2-cffi`); ≥ 10 ký tự; 5 lần sai → khóa 15 phút; `/api/auth/*` ≤ 10 req/phút/IP (token bucket trong RAM — `shortcut: chỉ đúng với 1 tiến trình Uvicorn; chuyển sang bảng DB nếu chạy nhiều worker`) |
| Phiên | Token 32 byte ngẫu nhiên, DB lưu SHA-256; cookie `HttpOnly; Secure; SameSite=Lax`; hạn 12 giờ; logout xóa phía server |
| CSRF | Token gắn phiên, header `X-CSRF-Token` cho POST/PUT/PATCH/DELETE + kiểm tra `Origin` |
| Thiết bị | JWT EdDSA 15 phút + refresh xoay vòng; phát hiện dùng lại; danh sách thu hồi qua `revoked_at` |
| Chính sách | Ed25519; private key ở `OGK_POLICY_SK` (biến môi trường) |
| Dữ liệu lưu | AES-GCM cho `nickname_enc`, `reply_enc` (khóa `OGK_DATA_KEY`); agent dùng DPAPI; băm bí mật thiết bị; không hardcode khóa |
| Phân quyền | `parent` / `child-view` / `admin`; kiểm tra sở hữu ở tầng truy vấn |
| Đặc quyền cục bộ | Tài khoản trẻ là Standard User; ACL thư mục agent |
| Chống lạm dụng | Không có chế độ ẩn; thông báo khi agent khởi động; tray bắt buộc (mục 3.7); README nêu phạm vi sử dụng hợp pháp |

### 5.3 STRIDE (chi tiết trong `docs/THREATMODEL.md`, kèm checklist OWASP ASVS L1)

| # | Loại | Mối đe dọa | Đối phó |
|---|---|---|---|
| 1 | S | Trẻ giả agent gửi sự kiện giả | JWT gắn thiết bị + TLS pin |
| 2 | T | Trẻ sửa chính sách trong cache | ACL + Ed25519 + chống quay lui |
| 3 | T | Trẻ chỉnh đồng hồ | Đồng hồ tin cậy (3.4) |
| 4 | R | Phụ huynh chối đã sửa luật | `audit_log` (IP, cũ/mới), trẻ xem được |
| 5 | I | PH A xem dữ liệu con PH B (IDOR) | Lọc `owner_id` trong truy vấn, 404 |
| 6 | I | Lộ file DB | Tối thiểu dữ liệu + AES-GCM + chỉ năm sinh |
| 7 | D | Trẻ kill service/tray | SYSTEM + Service Recovery + supervisor |
| 8 | D | Dò mật khẩu, flood API | Khóa tạm + rate limit |
| 9 | E | Trẻ leo quyền / Safe Mode / USB | Standard User, SafeBoot\Network, khuyến nghị BitLocker |
| 10 | — | Lạm dụng làm stalkerware theo dõi người lớn | Tray bắt buộc + thông báo khởi động + không thu nội dung/URL/ảnh + xác nhận giám hộ khi enroll + server từ chối khi `birth_year` cho thấy ≥ 18 tuổi |

---

## 6. Kiểm thử và đo đạc

### 6.1 Tự động (`pytest`, chạy trên Mac)

**Unit (~25, tối thiểu 15):**
- `clock`: lùi giờ 3h → `trusted_now` không đổi + cờ tamper; lệch < 120s không cảnh báo; khởi động lại offline không lùi thời gian.
- `screentime`: quota 3 phút khóa đúng hạn; idle ≥ 300s dừng đếm; hai nhóm độc lập; cảnh báo 10/5/1; ân hạn 60s.
- `schedule`: biên 30 phút; chuyển CN → T2; ngày thường/cuối tuần.
- `domain_rules`: khớp miền con; NT6 thắng luật chặn; CNAME SafeSearch đúng; NXDOMAIN canary.
- `app_rules`: đổi tên exe vẫn khớp hash.
- `policy`: sai chữ ký từ chối; version thấp từ chối; quá 7 ngày → mặc định.
- `events`: idem_key trùng bị bỏ.
- server: argon2 + khóa tạm; thiếu CSRF → 403; IDOR → 404; refresh dùng lại → thu hồi thiết bị.

**Tích hợp (6, tối thiểu 5)** — server thật trong tiến trình + `ogk_core` + `FakeWinAdapter`:
1. Enroll → token → heartbeat → nhận chính sách.
2. Sửa chính sách → WS `policy_changed` → agent áp dụng (đo độ trễ).
3. `lock_now` qua WS; WS đứt → lệnh tới qua heartbeat.
4. Offline: đếm giờ, đệm sự kiện → có mạng → đồng bộ lô, gửi lại không đếm trùng.
5. Xóa dữ liệu của con → `wipe_local` → agent xóa cục bộ.
6. DNS proxy thật trên cổng 5353 + client dnslib: chặn / SafeSearch / chuyển tiếp.

**Thủ công trên VM Windows:** `tests/windows_manual.md` (service, firewall, ngắt phiên, tray, tiêu chí nghiệm thu trong đề bài).

### 6.2 Hiệu năng (M4) — `scripts/bench/`, ≥ 30 mẫu/phép đo, xuất CSV

- CPU/RAM agent lúc rảnh và cao điểm: psutil mỗi 1s trong 5 phút.
- Độ trễ DNS p50/p95 có/không agent: 200 truy vấn × bộ 50 miền.
- Độ trễ áp dụng chính sách và lệnh khẩn: `created_at` → ack (giờ đã hiệu chỉnh).
- Độ chính xác đếm giờ so với đồng hồ bấm tay: mục tiêu ≤ ±30s/giờ.

### 6.3 Chịu lỗi (M5)

| Kịch bản | Mong đợi | Đo |
|---|---|---|
| Mất mạng | Áp cache, đếm giờ, đệm sự kiện | Ngắt NIC VM 10 phút → thời gian đồng bộ xong |
| Server ngừng | Như mất mạng; WS reconnect backoff | Từ lúc server lên → WS nối lại |
| Agent bị kết thúc | Recovery 5s, giữ quota đã dùng | `taskkill` (admin) → DNS proxy phục vụ lại |

### 6.4 Giao diện

- **Phụ huynh:** đăng nhập; trẻ & thiết bị; mã ghép đôi; quota & nhóm; lịch 7×48 dạng lưới kéo chọn (điện thoại: từng ngày một); danh sách miền/app; yêu cầu của trẻ; báo cáo ngày/tuần; nhật ký; xuất CSV.
- **Trẻ (`/kid`):** chữ to, biểu tượng, câu ngắn cấp 1 — "Hôm nay em đã dùng gì", "Luật nào đã thay đổi", "Ứng dụng này ghi nhận gì về em".
- Responsive từ 360px.

---

## 7. Tài liệu phải nộp (ánh xạ)

| Sản phẩm | Nguồn trong kiến trúc |
|---|---|
| `/agent`, `/server`, `/dashboard`, `/tests` | Mục 1, 6 |
| `docs/PRIVACY.md` + `PRIVACY_KID.md` | Mục 2 (mỗi trường ↔ mục đích ↔ 90 ngày ↔ người xem) |
| `docs/THREATMODEL.md` | Mục 5.3 |
| `docs/BaoCaoKyThuatMang.pdf` | M1: 4.1 · M2: 4.1 · M3: 4.5 · M4: 6.2 · M5: 6.3 · M6: 3.4 |
| `README.md` | Cài trong 15 phút: `make_ca.py` → Caddy → server → dashboard → `install.ps1` |
| `docs/AI_USAGE.md` | Khai báo dùng Claude Code cho thiết kế/spec này |
