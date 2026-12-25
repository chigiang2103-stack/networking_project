# OGK — kiểm soát của cha mẹ, minh bạch với con

OGK là hệ thống kiểm soát của cha mẹ cho đồ án mạng máy tính: một **agent trên máy Windows của con** (lọc DNS, đếm giờ,
kiểm soát ứng dụng), một **server FastAPI** của gia đình và một **dashboard Next.js** cho cha mẹ.
Agent luôn hiện biểu tượng ở khay hệ thống; con xem được mọi luật và mọi dữ liệu OGK ghi về mình.
OGK chỉ ghi tên ứng dụng, tên miền, thời lượng, thời điểm; không ghi phím gõ, tin nhắn, email, tài liệu, ảnh màn hình,
tiêu đề cửa sổ hay URL đầy đủ.

## Phạm vi sử dụng hợp pháp

- Chỉ cài trên **máy của con mình**, do cha mẹ/người giám hộ hợp pháp thực hiện, sau khi đã nói chuyện với con.
- **Không** dùng để theo dõi người lớn, nhân viên hay máy của người khác.
- Sản phẩm **không có chế độ ẩn**: biểu tượng khay, thông báo khởi động, service và luật tường lửa `OGK-*` đều nhìn thấy được.

## Thành phần

```
 Máy con (Windows)                         Máy chủ gia đình (macOS/Linux)
 ┌────────────────────────┐   HTTPS/WSS    ┌──────────────────────────────────────────┐
 │ Service OGKAgent       │◄──────────────►│ Caddy (TLS, https://ogk.lab)             │
 │  DNS proxy, đếm giờ,   │  ghim chứng    │   /api/*, /ws/*  -> FastAPI  :8000       │
 │  kiểm soát ứng dụng    │  chỉ SPKI      │   còn lại        -> Next.js  :3000       │
 │ Tray (luôn hiện)       │                │ SQLite (server/ogk.db)                   │
 └────────────────────────┘                └──────────────────────────────────────────┘
                                                         ▲ trình duyệt của cha mẹ
```

```
agent/      agent Windows: ogk_core (logic thuần), service (logic service), ogk_win, tray, install.ps1, uninstall.ps1
server/     FastAPI + SQLAlchemy + Alembic; run.sh, seed.py
dashboard/  Next.js (giao diện cha mẹ và màn hình của con)
deploy/     Caddyfile
scripts/    make_ca.py (CA phòng lab), bench/ (script đo hiệu năng)
data/       categories.csv, default_policy.json, testset_domains.csv
docs/       PRIVACY*, THREATMODEL, AI_USAGE, BaoCaoKyThuatMang
tests/      server, agent, agent_service, agent_tray, integration, bench; windows_manual.md (kiểm thử tay)
```

## Yêu cầu

- **Máy chủ** (macOS/Linux): Python >= 3.11, Node >= 22, [Caddy](https://caddyserver.com) 2.x.
- **Máy con**: Windows 10/11 x64, Python >= 3.11 cài "for all users", tài khoản của con là **Standard User**; một tài khoản quản trị của cha mẹ để cài.

## Xem nhanh giao diện web (không cần Caddy, không cần máy Windows)

Ba lệnh, mỗi lệnh một cửa sổ terminal, chạy từ gốc repo (cần đã có `.venv` và `server/.env` — bước 1 và 3 của mục dưới):

```bash
OGK_ORIGIN=http://localhost:3000 server/run.sh                                                 # API, cổng 8000
(cd server && set -a && . ./.env && set +a && ../.venv/bin/python seed.py --demo-data)          # tài khoản demo + dữ liệu mẫu
(cd dashboard && npm install && npm run dev)                                                    # giao diện, cổng 3000
```

Mở `http://localhost:3000` bằng **Chrome hoặc Firefox** (Safari không lưu cookie `Secure` qua http), đăng nhập bằng tài khoản ở [mục Tài khoản](#tài-khoản). `--demo-data` thêm một "Máy demo" và một tuần hoạt động **bịa** để các trang báo cáo, yêu cầu có nội dung; đây không phải số đo, không dùng cho báo cáo. Xóa bằng nút "Xóa toàn bộ dữ liệu của con tôi" hoặc xóa `server/ogk.db*`.

## Cài máy chủ (khoảng 10 phút)

Chạy từ gốc repo. Đổi `192.168.1.10` thành IP LAN của máy chủ.

1. Môi trường Python:
   ```bash
   python3 -m venv .venv
   .venv/bin/pip install -r server/requirements.txt
   .venv/bin/pip install pytest -r agent/requirements-core.txt   # chỉ cần để chạy kiểm thử và script đo
   ```
2. Sinh CA phòng lab và chứng chỉ máy chủ. **Ghi lại dòng in ra** (đó là `spki_sha256`, cần khi cài agent):
   ```bash
   .venv/bin/python scripts/make_ca.py --ip 192.168.1.10 --out certs
   ```
   Kết quả: `certs/ca.pem`, `certs/server.pem`, `certs/server.key`, `certs/ca.key` (giữ kín `ca.key`, `server.key`).
3. Sinh khóa cho server:
   ```bash
   (cd server && ../.venv/bin/python seed.py --gen-env > .env && chmod 600 .env)
   ```
   `seed.py --gen-env` ghi sẵn `OGK_ORIGIN=https://ogk.lab` vào `server/.env`; chỉ sửa dòng này nếu bạn dùng tên khác.
4. Chạy server (migrate rồi nghe tại 127.0.0.1:8000), để cửa sổ này mở:
   ```bash
   server/run.sh
   ```
5. Ở cửa sổ khác, tạo tài khoản. Lệnh in hai mật khẩu ngẫu nhiên, **chỉ in một lần nên hãy ghi lại**, và **mã ghép đôi** (hạn 10 phút; chạy lại để lấy mã mới, mật khẩu giữ nguyên):
   ```bash
   (cd server && set -a && . ./.env && set +a && ../.venv/bin/python seed.py)
   ```
6. Dashboard (cửa sổ khác):
   ```bash
   cd dashboard && npm install && npm run build && npm run start   # cổng 3000, chỉ nghe 127.0.0.1; Caddy là cổng duy nhất ra LAN
   ```
7. Caddy (cửa sổ khác; cổng 443 cần quyền root):
   ```bash
   export OGK_CERTS="$PWD/certs" OGK_LAN_IP=192.168.1.10
   caddy validate --config deploy/Caddyfile
   sudo -E caddy run --config deploy/Caddyfile
   ```
8. Thêm tên máy chủ vào hosts của máy dùng trình duyệt (và của máy con): `192.168.1.10 ogk.lab`
   (macOS/Linux `/etc/hosts`, Windows `C:\Windows\System32\drivers\etc\hosts`).
9. Cài `certs/ca.pem` vào kho tin cậy của máy/điện thoại dùng trình duyệt (macOS: Keychain Access > đặt "Always Trust"),
   rồi mở **https://ogk.lab** và đăng nhập bằng tài khoản demo.

## Cài agent trên máy con

Chi tiết và xử lý sự cố: [`agent/README.md`](agent/README.md).

1. Chép sang máy con: thư mục `agent/` và `data/` của repo (giữ nguyên cạnh nhau, ví dụ `C:\ogk-src\agent`, `C:\ogk-src\data`) và `certs/ca.pem` (ví dụ `C:\ogk-src\ca.pem`). Đừng chép `ca.key`, `server.key`.
2. Đảm bảo máy con phân giải được `ogk.lab` (bước 8 phía trên) và đã cài Python 3.11+ "for all users".
3. PowerShell **Run as administrator** (`<spki>` là dòng in ra ở bước 2 của phần máy chủ, `ABCD-1234` là mã ghép đôi):
   ```powershell
   Set-ExecutionPolicy -Scope Process Bypass -Force
   cd C:\ogk-src\agent
   .\install.ps1 -ServerUrl https://ogk.lab -CaFile C:\ogk-src\ca.pem -Spki <spki> -EnrollCode ABCD-1234
   ```
4. Kiểm tra nhanh: `nslookup example.com` báo máy chủ `127.0.0.1`; đăng nhập tài khoản của con thấy biểu tượng OGK ở khay; dashboard hiện thiết bị trực tuyến.

## Tài khoản

Do `server/seed.py` tạo. Mật khẩu trong bảng là công khai, chỉ dùng khi xem nhanh với `--demo-data`; chạy không có tùy chọn này thì mỗi tài khoản nhận một mật khẩu ngẫu nhiên.

| Vai trò | Email | Mật khẩu khi có `--demo-data` |
|---|---|---|
| Phụ huynh | `demo@ogk.lab` | `Demo-OGK-2026` |
| Quản trị (tạo tài khoản phụ huynh, không xem được dữ liệu của trẻ) | `admin@ogk.lab` | `Admin-OGK-2026` |

Quên mật khẩu, hoặc máy chủ cũ còn dùng mật khẩu trong bảng: chạy `seed.py --new-passwords` để nhận hai mật khẩu mới (mọi phiên đang đăng nhập bị đăng xuất). Seed cũng tạo một con tên "An" và nạp `data/categories.csv`.

## Chạy kiểm thử

```bash
.venv/bin/pytest -q                     # toàn bộ; lần chạy gần nhất: 416 passed trong khoảng 29 giây (macOS, Python 3.14)
.venv/bin/pytest tests/integration -q   # agent thật + server thật qua TLS ghim chứng chỉ, 10 kịch bản
```

- Kiểm thử tay trên VM Windows: [`tests/windows_manual.md`](tests/windows_manual.md).
- Đo hiệu năng cho phụ lục M4: [`scripts/bench/README.md`](scripts/bench/README.md).

## Gỡ cài đặt

- **Máy con**: bấm biểu tượng OGK > "Gỡ cài đặt (cần bố mẹ)" và nhập mật khẩu phụ huynh; hoặc PowerShell quản trị:
  `& "C:\Program Files\OGK\agent\uninstall.ps1"` (thêm `-KeepCa` để giữ CA). Script khôi phục DNS, xóa luật tường lửa `OGK-*`, policy trình duyệt, service và dữ liệu.
- **Máy chủ**: dừng `server/run.sh`, `npm run start` và Caddy (Ctrl+C); xóa `server/ogk.db*`, `server/.env`, `certs/` nếu muốn xóa sạch; bỏ dòng `ogk.lab` trong hosts và gỡ `ca.pem` khỏi kho tin cậy.

## Tình trạng kiểm chứng (trung thực)

Đã có kiểm thử tự động chạy trên **macOS** (Python 3.14, 416 test):
- Server: xác thực, chính sách có chữ ký, ghép đôi, heartbeat, sự kiện, lệnh khẩn, yêu cầu của con, báo cáo, xóa dữ liệu.
- Logic agent: `ogk_core` (chính sách, lịch, quota, luật tên miền/ứng dụng), `service` (bộ ép luật, DNS proxy, đồng bộ, WebSocket, netguard, Local API) với bộ giả lập Windows (`FakeWinAdapter`).
- Tích hợp (`tests/integration`): ghép đôi, thu chính sách có chữ ký, đổi chính sách qua WebSocket (< 5 giây), lệnh khẩn qua WS và qua heartbeat, ngoại tuyến rồi đồng bộ không trùng sự kiện, xóa dữ liệu của con, DNS proxy với chính sách từ server, chính sách bị sửa bị từ chối, thu hồi thiết bị, hai máy của một bé dùng chung hạn mức. Chạy trên TLS thật với ghim SPKI.
- Giao diện dashboard được kiểm bằng `npm run typecheck`, `npm run lint`, `npm run build`; chưa có kiểm thử giao diện tự động.

**Chưa được chạy trên Windows thật tính đến thời điểm viết:** bọc Windows Service (`agent/service/win_service.py`), `RealWinAdapter` (phiên, tiến trình, DNS, tường lửa, ACL, DPAPI, policy trình duyệt), tray (`agent/tray`), `install.ps1` và `uninstall.ps1`. Caddy với `deploy/Caddyfile` mới được chạy trên macOS (24/12/2026), chưa thử với máy Windows nối vào. Cần làm theo [`tests/windows_manual.md`](tests/windows_manual.md) trên VM Windows 11 và ghi kết quả trước khi coi các phần này là đã kiểm chứng.

## Tài liệu

[`docs/PRIVACY.md`](docs/PRIVACY.md) · [`docs/PRIVACY_KID.md`](docs/PRIVACY_KID.md) · [`docs/THREATMODEL.md`](docs/THREATMODEL.md) · [`docs/AI_USAGE.md`](docs/AI_USAGE.md) · [`docs/BaoCaoKyThuatMang.md`](docs/BaoCaoKyThuatMang.md) · [`docs/KetNoiThietBi.md`](docs/KetNoiThietBi.md)
