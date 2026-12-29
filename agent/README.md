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
   + cài thư viện vào Python chung + `pywin32_postinstall` → ghi `config.json`, tin cậy CA lab → cài service (tự khởi động, tự phục hồi sau 5 s,
   chạy cả Safe Mode có mạng) → ghép đôi → khởi động và **kiểm tra service thật sự Running**
   (nếu không: script tắt service, trả DNS/tường lửa về như cũ và in hướng dẫn xem Event Viewer).
6. Kiểm tra: `nslookup example.com` phải thấy server `127.0.0.1` hoặc `::1`; đăng nhập tài khoản con thấy biểu tượng OGK
   và lời chào. Windows 11 giấu biểu tượng mới vào mũi tên `^`; tray OGK tự bật hiển thị cho chính nó
   (`IsPromoted`). Nếu vẫn bị giấu, vào **Settings > Personalization > Taskbar > Other system tray icons**,
   bật **OGK**.

`config.json` (xem `config.example.json`): `server_url`, `spki_sha256`, `ca_file`, `data_dir`
(`C:\ProgramData\OGK`), `assets_dir` (`C:\Program Files\OGK\agent\data`, chứa `categories.csv`,
`default_policy.json`).

Agent **không dùng venv**: thư viện được cài vào Python "for all users" (ví dụ `C:\Program Files\Python311`)
vì service pywin32 chạy trong `pythonservice.exe` của chính Python đó — đây là cách cài service pywin32
thông dụng và ít lỗi nhất. Tray chạy bằng `pythonw.exe` cùng thư mục.

Lệnh hữu ích (PowerShell quản trị, trong `C:\Program Files\OGK\agent`; `py` = Python chung):
```powershell
py -3 -m service.win_service enroll --code ABCD-1234 [--name "May-cua-Bin"]   # xong chạy: Restart-Service OGKAgent
py -3 -m service.win_service stop | start
py -3 -m service.win_service debug   # chạy ở foreground (dừng service trước); cảnh báo/lỗi ghi ở C:\ProgramData\OGK\service.log
```
Ở chế độ `debug` service chạy bằng tài khoản quản trị chứ không phải SYSTEM nên không tự mở được tray trong
phiên của con; tự mở tray bằng `pyw -3 -m tray.main` (trong thư mục agent) ở phiên cần thử.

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
- Gỡ xong, chạy `Get-Service OGKAgent` trong PowerShell: báo không tìm thấy service là đã sạch. Nếu service vẫn còn thì chạy
  `uninstall.ps1` như cách thứ hai.
- Sau đó xóa thiết bị trên dashboard nếu chưa gỡ bằng mật khẩu.

## OGK thay đổi gì trên máy (để phụ huynh biết)

| Thứ | Ở đâu |
|---|---|
| Service `OGKAgent` | `services.msc`; Recovery: khởi động lại sau 5 s; `HKLM\SYSTEM\CurrentControlSet\Control\SafeBoot\Network\OGKAgent` |
| DNS các card mạng đang kết nối | IPv4 = `127.0.0.1`, IPv6 = `::1` (đều là DNS proxy của OGK); khôi phục khi dừng/gỡ |
| Luật tường lửa outbound `OGK-*` | chặn cổng 53 tới mọi máy chủ trừ DNS gốc của máy; chặn 853 (DoT/DoQ); chặn 443 tới IP DoH công cộng (Google, Cloudflare, Quad9) |
| Policy trình duyệt | `HKLM\SOFTWARE\Policies\{Google\Chrome, Microsoft\Edge}` `DnsOverHttpsMode=off`; `...\Mozilla\Firefox\DNSOverHTTPS` `Enabled=0, Locked=1` |
| Dữ liệu | `C:\ProgramData\OGK` (SYSTEM + Administrators; Users chỉ xem thư mục và đọc `tray.token`) |
| Chứng chỉ | CA lab trong `Cert:\LocalMachine\Root` |

## Giới hạn đã biết

- Danh sách DNS gốc (upstream) được cố định lúc OGK chiếm DNS. Đổi sang mạng khác (Wi‑Fi khác, DNS khác) thì
  cần khởi động lại service (`Restart-Service OGKAgent`) để nhận DNS mới. Phù hợp phạm vi đồ án (VM/máy bàn trong LAN).
- Tường lửa chặn cổng 53 tới mọi máy chủ trừ DNS gốc của máy; một chương trình hỏi thẳng IP của DNS gốc
  (ví dụ `nslookup ten-mien 192.168.1.1`) vẫn đi qua. Trình duyệt dùng DNS hệ thống (127.0.0.1) nên vẫn bị lọc.
- Truy cập web bằng địa chỉ IP trực tiếp không bị lọc (giới hạn của lọc DNS).
- Báo cáo "ứng dụng dùng nhiều" và hạn mức theo nhóm chỉ tính cho ứng dụng có trong danh sách chặn/cho phép hoặc
  được xếp nhóm ở trang Quy tắc: service chạy ở session 0 không thấy cửa sổ của phiên người dùng.
- Số giây nhàn rỗi do tray (chạy trong phiên của trẻ) báo về nên có thể bị giả mạo; xem `docs/THREATMODEL.md` dòng 13.
- `explorer.exe`, `osk.exe`, `narrator.exe`, `magnify.exe` không bao giờ bị chặn dù có trong luật (vỏ Windows và công cụ trợ năng), với điều kiện tệp nằm đúng trong
  `C:\Windows`, `System32` hoặc `SysWOW64`; game đổi tên thành `explorer.exe` ở thư mục khác vẫn bị chặn.
- Thư viện Python của agent được cài vào Python chung và không bị gỡ cùng OGK.

## Xử lý sự cố

- **Service không chạy (lỗi 1053 hoặc không tìm thấy module):** `install.ps1` đã tắt service, tự trả mạng về như
  cũ (`uninstall.ps1 -NetworkOnly`: card trỏ 127.0.0.1 về DHCP, xóa luật `OGK-*`, xóa policy DoH) và in lỗi. Xem
  Event Viewer > Windows Logs > Application (nguồn `Python Service` / `OGKAgent`). Thử chạy
  `py -3 -m service.win_service debug` trong `C:\Program Files\OGK\agent` để thấy traceback; kiểm tra
  `C:\Program Files\Python3xx\pythonservice.exe` tồn tại và `pywintypes3xx.dll` có trong `C:\Windows\System32`
  (do `pywin32_postinstall -install` chép). Sửa xong chạy lại `install.ps1`.
- **Không thấy biểu tượng:** xem mục 6 ở trên (khay bị thu gọn); kiểm tra `tray_missing` trên dashboard.
- **Mất mạng hoàn toàn sau khi cài:** chạy `uninstall.ps1` (khôi phục DNS và xóa luật tường lửa), báo lỗi kèm
  Event Viewer.
