# OGK — kiểm soát của cha mẹ, minh bạch với con

OGK là hệ thống kiểm soát của cha mẹ cho đồ án mạng máy tính: một **agent trên máy Windows của con** (lọc DNS, đếm giờ,
kiểm soát ứng dụng), một **server FastAPI** của gia đình và một **dashboard Next.js** cho cha mẹ.
Cha mẹ giao được nhiệm vụ để thưởng thêm giờ (việc nhà nhẹ, bài tập theo tuổi); máy nhắc con nghỉ mắt theo quy tắc 20-20-20.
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
.venv/bin/pytest -q                     # toàn bộ; lần chạy gần nhất: 469 passed trong khoảng 34 giây (macOS, Python 3.14)
.venv/bin/pytest tests/integration -q   # agent thật + server thật qua TLS ghim chứng chỉ, 11 kịch bản
```

- Kiểm thử tay trên VM Windows: [`tests/windows_manual.md`](tests/windows_manual.md).
- Đo hiệu năng cho phụ lục M4: [`scripts/bench/README.md`](scripts/bench/README.md).

## Gỡ cài đặt

- **Máy con**: bấm biểu tượng OGK > "Gỡ cài đặt (cần bố mẹ)" và nhập mật khẩu phụ huynh; hoặc PowerShell quản trị:
  `& "C:\Program Files\OGK\agent\uninstall.ps1"` (thêm `-KeepCa` để giữ CA). Script khôi phục DNS, xóa luật tường lửa `OGK-*`, policy trình duyệt, service và dữ liệu.
- **Máy chủ**: dừng `server/run.sh`, `npm run start` và Caddy (Ctrl+C); xóa `server/ogk.db*`, `server/.env`, `certs/` nếu muốn xóa sạch; bỏ dòng `ogk.lab` trong hosts và gỡ `ca.pem` khỏi kho tin cậy.

## Tình trạng kiểm chứng

**Kiểm thử tự động** (macOS, Python 3.14, ngày 29/12/2026): 469 ca đều đạt ([ảnh chụp](docs/anh/kiem-thu.png)). Bộ này gồm máy chủ, logic agent chạy với lớp Windows giả lập (`FakeWinAdapter`) và 11 kịch bản nối agent với máy chủ thật qua TLS ghim chứng chỉ. Dashboard qua được `typecheck`, `lint` và `build`, chưa có kiểm thử giao diện tự động.

**Đã thử trên một laptop Windows thật** ngày 25/12 và 29/12/2026, máy chủ chạy trên Mac:
- Cài đặt, ghép đôi, trẻ bấm đồng ý và xem lại những gì OGK ghi về mình.
- Lọc web trên `data/testset_domains.csv`: chặn đúng 30/30 tên miền cần chặn, không chặn nhầm trang nào trong 20 trang giáo dục (17 trang trong số đó luôn được miễn lọc, nên phép thử này còn nhẹ). Tìm kiếm an toàn đạt với Google và YouTube. Trẻ báo chặn nhầm, phụ huynh duyệt thì trang mở lại được.
- Ứng dụng: `steam.exe` đổi tên thành `MathTest.exe` vẫn bị đóng nhờ mã SHA-256. Nhóm Trò chơi hết giờ thì chỉ ứng dụng trong nhóm bị đóng.
- Giờ dùng máy: nhắc khi còn 10, 5 và 1 phút; khóa khi hết hạn mức, khi ngoài khung giờ và khi phụ huynh ra lệnh; xin thêm giờ, thưởng giờ theo nhiệm vụ, nhắc nghỉ mắt 20-20-20.
- Vượt rào: tài khoản của con không đọc được dữ liệu của OGK, không dừng được service, không đổi được DNS. Quản trị đổi DNS thì OGK đặt lại sau 7 giây. Lùi đồng hồ 3 giờ không làm tăng thời gian còn lại. Tắt biểu tượng quá ba lần thì OGK tạm ngưng và trang phụ huynh báo đỏ.
- Chịu lỗi: mất mạng 10 phút và máy chủ ngừng 5 phút, OGK vẫn chặn web và đếm giờ. Tắt agent 10 lần, lọc web tự chạy lại sau 16 đến 19 giây.

| Phép đo trên Windows | Kết quả | Yêu cầu |
|---|---|---|
| Áp dụng luật mới, 30 lần | p50 0,23 giây, chậm nhất 1,50 giây | dưới 60 giây |
| Máy con xác nhận lệnh khẩn, 30 lần | p50 0,05 giây, chậm nhất 0,83 giây | dưới 5 giây |
| Sai số đếm giờ, một lần 28,4 phút | 0 giây | dưới 30 giây mỗi giờ |
| RAM của agent | khoảng 41 MB | |
| Hỏi DNS qua agent / hỏi thẳng DNS gốc (p50) | 0,31 ms / 3,91 ms | |

Số liệu đầy đủ ở [`docs/BaoCaoKyThuatMang.pdf`](docs/BaoCaoKyThuatMang.pdf), từng mẫu ở [`docs/so_lieu`](docs/so_lieu). Tệp tên `mo_phong_*` là số mô phỏng trên macOS.

**Lỗi và hạn chế đã gặp:**
- Vào web thẳng bằng địa chỉ IP và proxy web ngoài danh sách (`proxyium.com`) không bị chặn.
- Trang vừa mở trước khi bị chặn có thể vẫn tải được: với `example.org`, cửa sổ OGK báo chặn nhưng Edge vẫn hiện trang. Chưa rõ nguyên nhân.
- Một lần gỡ bằng mật khẩu ngày 29/12 đã trả mạng về như cũ nhưng còn sót service và hai thư mục, gỡ lại mới sạch. Cách mở `uninstall.ps1` đã sửa trong mã, chưa chạy lại trên Windows.
- Ngày 25/12, trên một mạng Wi-Fi khác, hỏi thẳng 8.8.8.8 vẫn có trả lời; một lần gỡ xong máy không vào được mạng. Ngày 29/12 không gặp lại, chưa rõ nguyên nhân.

**Chưa thử trên Windows:** Safe Mode, khởi động từ USB, Chrome và Firefox, đếm giờ đủ một tiếng, nhiều máy con cùng lúc, bộ lọc tự bật khi Wi-Fi nối trễ sau lúc khởi động. Việc áp luật cho tài khoản Windows thứ hai mới có số mô phỏng. Các bước thử nằm trong [`tests/windows_manual.md`](tests/windows_manual.md).

## Tài liệu

| Tệp | Nội dung |
|---|---|
| [`docs/BaoCao.docx`](docs/BaoCao.docx) | Báo cáo chính |
| [`docs/BaoCaoKyThuatMang.pdf`](docs/BaoCaoKyThuatMang.pdf) | Phụ lục mạng M1–M6 |
| [`docs/PRIVACY.md`](docs/PRIVACY.md), [`docs/PRIVACY_KID.md`](docs/PRIVACY_KID.md) | Dữ liệu và quyền riêng tư, bản cho trẻ đọc |
| [`docs/THREATMODEL.md`](docs/THREATMODEL.md) | Bảng STRIDE và checklist ASVS |
| [`docs/AI_USAGE.md`](docs/AI_USAGE.md) | Nhật ký sử dụng AI |
