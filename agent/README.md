# OGK Agent cho Windows — "công cụ đồng hành, không phải phần mềm theo dõi lén"

Agent chạy trên máy Windows 10/11 của con: một Windows Service (`OGKAgent`, quyền LocalSystem) lọc DNS,
đếm giờ, kiểm soát ứng dụng; và một biểu tượng **luôn hiển thị** ở khay hệ thống (tray) để con biết
OGK đang chạy, xem còn bao nhiêu thời gian, xin thêm giờ, và xem OGK ghi nhận gì về mình.

## Phạm vi sử dụng hợp pháp

- Chỉ cài trên **máy của con mình**, do cha mẹ/người giám hộ hợp pháp thực hiện, sau khi **đã nói chuyện với con**.
- **Không** dùng để theo dõi người lớn, nhân viên, hay máy của người khác.
- OGK không ẩn: luôn có biểu tượng ở khay, có thông báo khi khởi động, service và các luật tường lửa
  `OGK-*` đều nhìn thấy được, có trang cho con xem dữ liệu của chính mình.
- OGK **không** ghi lại phím gõ, tin nhắn, email, tài liệu, ảnh màn hình, tiêu đề cửa sổ hay địa chỉ trang web
  đầy đủ; chỉ ghi tên ứng dụng, tên miền, thời lượng và thời điểm. Dữ liệu tự xóa sau 90 ngày.

## Cài đặt (khoảng 15 phút trên VM sạch)

Chuẩn bị (trên máy phụ huynh/Mac chạy server):
1. Server + dashboard đang chạy tại `https://ogk.lab` (xem README gốc của repo).
2. Có file CA lab `ca.pem` và giá trị `spki_sha256` (hex 64 ký tự) do `scripts/make_ca.py` in ra.
3. Trên dashboard: chọn con → "Tạo mã ghép đôi" (mã 8 ký tự, hạn 10 phút).

Trên máy Windows của con:
1. Đăng nhập bằng **tài khoản quản trị** (của phụ huynh). Tài khoản của con phải là **Standard User**.
2. Cài **Python 3.11+** từ python.org, chọn **"Install for all users"** (bắt buộc — tài khoản con phải đọc được Python).
3. Máy phải phân giải được `ogk.lab` → IP LAN của server (thêm vào `C:\Windows\System32\drivers\etc\hosts`
   nếu không có DNS nội bộ, ví dụ `192.168.1.10 ogk.lab`).
4. Chép cả thư mục repo (ít nhất `agent\` và `data\`) cùng `ca.pem` vào máy, ví dụ `C:\ogk-src`.
5. Mở **PowerShell bằng "Run as administrator"**:
   ```powershell
   Set-ExecutionPolicy -Scope Process Bypass -Force
   cd C:\ogk-src\agent
   .\install.ps1 -ServerUrl https://ogk.lab -CaFile C:\ogk-src\ca.pem -Spki <hex> -EnrollCode ABCD-1234
   ```
   Script in từng bước bằng tiếng Việt: kiểm tra quyền và Python → chép vào `C:\Program Files\OGK\agent`
   + venv + thư viện → ghi `config.json`, tin cậy CA lab → cài service (tự khởi động, tự phục hồi sau 5 s,
   chạy cả Safe Mode có mạng) → ghép đôi → khởi động.
6. Kiểm tra: `nslookup example.com` phải thấy server `127.0.0.1`; đăng nhập tài khoản con thấy biểu tượng OGK
   và lời chào. Windows 11 có thể giấu biểu tượng mới vào mũi tên `^` — vào **Settings > Personalization >
   Taskbar > Other system tray icons**, bật **OGK** để biểu tượng luôn hiện.

`config.json` (xem `config.example.json`): `server_url`, `spki_sha256`, `ca_file`, `data_dir`
(`C:\ProgramData\OGK`), `assets_dir` (`C:\Program Files\OGK\agent\data`, chứa `categories.csv`,
`default_policy.json`).

Lệnh hữu ích (PowerShell quản trị, trong `C:\Program Files\OGK\agent`):
```powershell
.\venv\Scripts\python.exe -m service.win_service enroll --code ABCD-1234 [--name "May-cua-Bin"]
.\venv\Scripts\python.exe -m service.win_service stop | start
.\venv\Scripts\python.exe -m service.win_service debug   # chạy ở foreground để xem log (dừng service trước)
```
Ở chế độ `debug` service chạy bằng tài khoản quản trị chứ không phải SYSTEM nên không tự mở được tray trong
phiên của con; tự mở tray bằng `.\venv\Scripts\pythonw.exe -m tray.main` trong phiên cần thử.

## Cách gỡ

- **Cách thường (có mạng):** trên máy con, bấm biểu tượng OGK → **"Gỡ cài đặt (cần bố mẹ)"** → phụ huynh nhập
  mật khẩu tài khoản phụ huynh. Server kiểm tra mật khẩu và ghi nhật ký; service khôi phục DNS rồi tự chạy
  `uninstall.ps1`.
- **Không có mạng / bất cứ lúc nào:** PowerShell quản trị:
  ```powershell
  & "C:\Program Files\OGK\agent\uninstall.ps1"          # thêm -KeepCa để giữ CA lab
  ```
  Script dừng và xóa service, xóa luật tường lửa `OGK-*`, trả DNS các card đang trỏ vào 127.0.0.1 về DHCP,
  xóa policy trình duyệt và khóa SafeBoot, gỡ CA lab, xóa `C:\Program Files\OGK` và `C:\ProgramData\OGK`.
  Chạy lại nhiều lần không lỗi. Nhật ký: `C:\Windows\Temp\ogk-uninstall.log`.
- Sau đó xóa thiết bị trên dashboard nếu chưa gỡ bằng mật khẩu.

## OGK thay đổi gì trên máy (để phụ huynh biết)

| Thứ | Ở đâu |
|---|---|
| Service `OGKAgent` | `services.msc`; Recovery: khởi động lại sau 5 s; `HKLM\SYSTEM\CurrentControlSet\Control\SafeBoot\Network\OGKAgent` |
| DNS các card mạng đang kết nối | IPv4 = `127.0.0.1` (DNS proxy của OGK), IPv6 = không có máy chủ; khôi phục khi dừng/gỡ |
| Luật tường lửa outbound `OGK-*` | chặn cổng 53 tới mọi máy chủ trừ DNS gốc của máy; chặn 853 (DoT/DoQ); chặn 443 tới IP DoH công cộng (Google, Cloudflare, Quad9) |
| Policy trình duyệt | `HKLM\SOFTWARE\Policies\{Google\Chrome, Microsoft\Edge}` `DnsOverHttpsMode=off`; `...\Mozilla\Firefox\DNSOverHTTPS` `Enabled=0, Locked=1` |
| Dữ liệu | `C:\ProgramData\OGK` (SYSTEM + Administrators; Users chỉ xem thư mục và đọc `tray.token`) |
| Chứng chỉ | CA lab trong `Cert:\LocalMachine\Root` |

## Xử lý sự cố

- **Service không chạy (lỗi 1053 hoặc không tìm thấy module):** xem Event Viewer > Windows Logs > Application
  (nguồn `OGKAgent`/`Python Service`). pywin32 cần `pythonservice.exe` và `pywintypes3xx.dll` đặt đúng chỗ; lệnh
  `install` tự chép chúng, nếu vẫn lỗi chạy:
  `.\venv\Scripts\python.exe .\venv\Scripts\pywin32_postinstall.py -install` rồi cài lại service.
- **Không thấy biểu tượng:** xem mục 6 ở trên (khay bị thu gọn); kiểm tra `tray_missing` trên dashboard.
- **Mất mạng hoàn toàn sau khi cài:** chạy `uninstall.ps1` (khôi phục DNS và xóa luật tường lửa), báo lỗi kèm
  Event Viewer.
