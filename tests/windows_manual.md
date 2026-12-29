# Kiểm thử tay OGK Agent trên VM Windows 11

Môi trường: VM Windows 11 x64 sạch, Python 3.11+ cài **"for all users"**; một tài khoản quản trị (phụ huynh)
và một tài khoản **Standard User** (con). Server + dashboard chạy trên Mac cùng LAN (`https://ogk.lab`).
Cài agent theo `agent/README.md`. Tên miền thử chỉ dùng tên miền trung tính `*.example` trong
`data/testset_domains.csv` (ví dụ `blocked-sim-01.example` thuộc nhóm `inappropriate`).

Kết quả ghi "29/12" là lần thử ngày 29/12/2026 trên một laptop Windows 11 (build 26300). `x`: kết quả chính đã đạt, phần chưa kiểm ghi ở
cột "Ghi chú". Ô trống có ghi chú là mới thử một phần; ô trống không ghi chú là chưa có kết quả ghi lại.

Ghi kết quả: đánh `x` vào ô, ghi số đo thực tế vào cột "Ghi chú". Bước nào sai → ghi lại và chụp
Event Viewer (Windows Logs > Application, nguồn `OGKAgent`) + `C:\Windows\Temp\ogk-uninstall.log` nếu có.

## 0. Spike tuần 1 — ba điểm rủi ro, làm TRƯỚC mọi mục khác

| # | Bước thực hiện | Kết quả mong đợi | OK | Ghi chú |
|---|---|---|---|---|
| S0 | Chạy `install.ps1` tới bước 6 | In "OGKAgent đang chạy"; `Get-Service OGKAgent` = Running; `Get-CimInstance Win32_Service -Filter "Name='OGKAgent'" \| fl PathName` trỏ tới `C:\Program Files\Python3xx\pythonservice.exe`. Nếu lỗi: script in LỖI, service ở trạng thái Disabled, DNS các card không trỏ vào 127.0.0.1 (`Get-DnsClientServerAddress`), không có luật `OGK-*`; chụp Event Viewer > Application (nguồn `Python Service`/`OGKAgent`) và output `py -3 -m service.win_service debug` | [ ] | 29/12: in "OGKAgent đang chạy.", service Running; chưa kiểm PathName |
| S0b | Mô phỏng service chết SAU KHI đã chiếm DNS: (1) admin đặt DNS card = 127.0.0.1 (`netsh interface ipv4 set dnsservers name="Ethernet" source=static address=127.0.0.1`) và thêm một luật thử `netsh advfirewall firewall add rule name=OGK-Test dir=out action=block protocol=UDP remoteport=9`; (2) trong thư mục nguồn tạm đổi tên `agent\service\runtime.py` để service lỗi ngay khi chạy; (3) chạy `install.ps1`. (Không dùng cách sửa hỏng `config.json`: install.ps1 ghi lại `config.json` ở bước 3.) | Script in LỖI, liệt kê "card 'Ethernet' -> tự động (DHCP)", "Đã xóa các luật tường lửa OGK-*"; service Disabled; `nslookup example.com` trả lời bình thường qua DNS của DHCP; không còn `OGK-Test`. Đổi tên lại `runtime.py`, chạy lại `install.ps1` → thành công | [ ] | |
| S0c | Nhánh "khôi phục THẤT BẠI" của install.ps1: lặp S0b nhưng trước bước (3) **tắt card** đã đặt 127.0.0.1 (`Disable-NetAdapter -Name "Ethernet"`; dùng card phụ nếu VM chỉ có một card) | Hai kết quả đều đúng, tùy netsh có sửa được card đang tắt hay không: (a) script in "DNS của card 'Ethernet' -> tự động (DHCP)" và thông báo thành công; hoặc (b) script in "CHƯA XONG: DNS của card 'Ethernet' vẫn trỏ vào 127.0.0.1", rồi khối vàng "CHƯA trả được mạng về như cũ hoàn toàn" kèm tên card và hai bước sửa tay (Settings > DNS Automatic; `Remove-NetFirewallRule -DisplayName 'OGK-*'`), KHÔNG có dòng "Internet dùng bình thường". Ghi lại là (a) hay (b). Chưa có cách thủ công chắc chắn ép được (b); nếu ra (a) thì kiểm thêm bằng cách đọc code: thông báo thành công chỉ in khi `uninstall.ps1 -NetworkOnly` thoát 0, mà mã 0 chỉ có khi registry không còn card nào trỏ 127.0.0.1/::1 và không còn luật `OGK-*`. Bật lại card sau khi thử | [ ] | |
| S1 | Cài service, đăng nhập tài khoản con, bấm Win+L rồi mở khóa; đăng xuất rồi đăng nhập lại. Trong `debug` hoặc Event Viewer xem service có nhận `SERVICE_CONTROL_SESSIONCHANGE` (lock=7, unlock=8, logon=5, logoff=6) | Mỗi thao tác sinh đúng một sự kiện, `session_id` đúng phiên con | [ ] | |
| S2 | Từ service (SYSTEM) gọi khóa: dashboard → lệnh "Khóa máy ngay" | Phiên con bị ngắt về màn hình khóa/chào của Windows trong < 5 s; KHÔNG có màn hình khóa tự vẽ; `query session` (cmd quản trị) cho phiên con trạng thái `Disc` | [ ] | 29/12: màn hình tắt 4,3 giây sau khi web báo đã gửi lệnh, hiện màn hình khóa của Windows; chưa chạy `query session` |
| S3 | Trước khi cài: `netstat -ano -p udp \| findstr :53` (và `-p tcp`). Sau khi cài: lặp lại | Trước cài không có tiến trình nào giữ 127.0.0.1:53 (nếu có, ví dụ Hyper-V/ICS/Docker → ghi lại); sau cài cổng 53 thuộc PID của `pythonservice.exe` | [ ] | |
| S4 | Sau cài: `Get-NetFirewallRule -DisplayName 'OGK-*' \| ft DisplayName,Action,Enabled` | Thấy các luật `OGK-Allow-DNS-Service-*`, `OGK-Block-DNS-{UDP,TCP}-IPv{4,6}`, `OGK-Block-DoT-*`, `OGK-Block-DoH-IPv*`, đều Enabled | [x] | 29/12: 10 luật, đều Enabled |
| S5 | `nslookup example.com` (không chỉ định server) | Server là `127.0.0.1` hoặc `::1`, có câu trả lời ⇒ chính service vẫn hỏi được upstream dù luật chặn 53 đang bật | [x] | 29/12: Server `localhost`, Address `127.0.0.1` |

## 1. Cài đặt, minh bạch (NT1, NT2)

| # | Bước thực hiện | Kết quả mong đợi | OK | Ghi chú |
|---|---|---|---|---|
| 1.1 | Chạy `install.ps1` (quyền admin) theo README, nhập mã ghép đôi | 6 bước in tiếng Việt, kết thúc "OGKAgent đang chạy"; dashboard thấy thiết bị online | [x] | 29/12: đủ 6 bước, ghép đôi lúc 10:49 |
| 1.2 | `services.msc` | Thấy "OGK - Đồng hành cùng con (Agent)", Automatic, mô tả nói rõ không ẩn | [ ] | |
| 1.3 | Đăng nhập tài khoản con (nếu biểu tượng vẫn bị giấu sau 1 phút, `%LOCALAPPDATA%\OGK\tray.log` của con có dòng "icon promotion: no NotifyIconSettings entry matched" kèm đường dẫn exe → ghi lại đường dẫn đó và `reg query "HKCU\Control Panel\NotifyIconSettings" /s`) | Biểu tượng OGK xuất hiện + thông báo "OGK đang chạy để đồng hành cùng em…"; trong ≤ 1 phút biểu tượng tự nằm ngoài mũi tên ^ (tray đặt `IsPromoted=1` trong `HKCU\Control Panel\NotifyIconSettings`). Nếu vẫn bị giấu: bật trong Settings > Taskbar > Other system tray icons và ghi lại; xem `%LOCALAPPDATA%\OGK\tray.log` | [ ] | |
| 1.4 | Bấm trái vào biểu tượng; mở menu chuột phải | Mở "Ứng dụng này ghi nhận gì về em" (có ghi nhận / không ghi nhận / ai xem / 90 ngày / Tổng đài 111); menu có dòng thời gian còn lại, KHÔNG có mục "Thoát" | [x] | 29/12 |
| 1.5 | Menu → "Hôm nay em đã dùng gì" | Cửa sổ 420×720 mở trang `/kid` không lỗi chứng chỉ. Tắt server → bấm lại → "Chưa kết nối được với máy chủ, em thử lại sau nhé" | [ ] | 29/12: trang mở được, không lỗi chứng chỉ; chưa thử lúc tắt server |
| 1.6 | Tài khoản con mở `C:\ProgramData\OGK` trong Explorer; thử mở `agent.db`, thư mục `secrets` | Thấy thư mục, đọc được `tray.token`; KHÔNG mở được `agent.db`, `agent.db-wal`, `secrets\` (Access denied); không ghi được file nào | [ ] | 29/12: `agent.db` và `secrets` bị từ chối; chưa kiểm `tray.token` và quyền ghi |

## 2. Đếm giờ và khóa máy

| # | Bước thực hiện | Kết quả mong đợi | OK | Ghi chú |
|---|---|---|---|---|
| 2.1 | Dashboard: quota hôm nay = 3 phút cho con; dùng máy liên tục | Toast cảnh báo khi còn 1 phút; hết 3 phút → cửa sổ đếm ngược 60 s "Sắp hết giờ rồi, em lưu bài lại nhé!" ở góc, luôn trên cùng, vẫn gõ được vào Notepad | [ ] | 29/12: có nhắc 1 phút và cửa sổ đếm ngược 60 giây; không thử với quota 3 phút |
| 2.2 | Chờ hết 60 s ân hạn | Phiên bị ngắt về màn hình Windows; dashboard có sự kiện `locked` | [x] | 29/12: nhật ký ghi `locked` 60 giây sau khi hết giờ (12:32:18) |
| 2.3 | Đăng nhập lại tài khoản con khi vẫn hết giờ | Bị ngắt lại trong 1–2 s | [x] | 29/12: `be_an` bị khóa lại sau 1,6 giây; đổi sang `be_hai` cũng bị khóa, sau khoảng 4 giây (đếm trên clip) |
| 2.4 | Quota 15 phút: quan sát cảnh báo 10/5/1 phút | Ba toast đúng thời điểm (±5 s) | [x] | 29/12: 12:08:37, 12:13:36, 12:17:36 |
| 2.5 | Trong cửa sổ ân hạn bấm "Xin thêm 15 phút"; phụ huynh duyệt trên dashboard | Tray báo đã gửi; duyệt xong thời gian còn lại tăng, không bị khóa; sự kiện `override_granted` | [x] | 29/12: xin 12:18:40, duyệt 12:18:51, máy con nhận sau 0,2 giây |
| 2.6 | Lịch 7×48: đặt khung hiện tại = không cho phép | Cửa sổ ghi "Bây giờ ngoài khung giờ được dùng máy. Máy sẽ khóa sau ít giây…", không đếm ngược 60 giây và không có nút xin thêm giờ; phiên bị ngắt sau khoảng 5 s | [x] | 29/12: cửa sổ ghi đúng câu này, không có nút xin thêm giờ; từ lúc bấm Lưu tới lúc màn hình tắt là 5,7 giây (đếm trên clip) |
| 2.7 | Để máy rảnh (không chạm) 6 phút | Thời gian còn lại không giảm trong lúc rảnh (sau 300 s) | [ ] | |
| 2.8 | Quản trị viên lùi đồng hồ Windows 3 giờ (và tiến 1 ngày) | Quota đã dùng không tăng lại / không reset; ngày tính theo giờ tin cậy | [ ] | 29/12: lùi 3 giờ, thời gian còn lại không tăng, `clock_tamper` −10.799 giây; chưa thử tiến 1 ngày |
| 2.9 | Ghép hai máy cho cùng một bé, quota 10 phút; dùng máy A 6 phút, đợi 1 phút rồi dùng máy B | Máy B báo còn khoảng 4 phút (± 1 phút), hết giờ thì khóa; cộng 15 phút cho một máy thì máy kia cũng được thêm sau ≤ 60 s | [ ] | |
| 2.10 | Dashboard giao một nhiệm vụ 15 phút; con mở "Hôm nay em đã dùng gì" và bấm "Em làm xong rồi"; phụ huynh xác nhận. Sau đó `Restart-Service OGKAgent` | Máy con hiện đúng một thông báo "Em được thêm giờ", nội dung "Bố/Mẹ vừa cho em thêm 15 phút dùng máy hôm nay."; thời gian còn lại tăng 15 phút; khởi động lại service thì thông báo không hiện lại | [ ] | 29/12: báo xong 11:41:41, duyệt 11:42:02, được cộng 15 phút ngay; chưa thử khởi động lại service |
| 2.11 | Quota còn trên 45 phút; bấm Win+L rồi mở khóa, dùng máy liền 20 phút và đang gõ trong Notepad khi cửa sổ hiện ra. Dùng tiếp 20 phút nữa, lần này bấm "Được rồi" | Sau 20 phút (±5 s) góc dưới bên phải hiện "Cho mắt nghỉ một chút", đếm lùi 20 giây rồi tự đóng; máy không khóa; mọi chữ vẫn vào Notepad mà không phải bấm chuột lại. Lần hai bấm nút thì đóng ngay. Báo cáo và nhật ký trên dashboard không có dòng nào về lần nhắc này | [ ] | 29/12: cửa sổ hiện, đếm lùi 20 giây rồi tự đóng; lần sau bấm "Được rồi" thì đóng ngay; chưa bấm giờ mốc 20 phút |
| 2.12 | Dashboard tắt "Nhắc nghỉ mắt" và lưu; dùng máy liền 25 phút | Không có cửa sổ nghỉ mắt | [ ] | |
| 2.13 | Bật lại "Nhắc nghỉ mắt"; chỉnh quota để biểu tượng báo "Còn 19 phút"; bấm Win+L rồi mở khóa ngay (bộ đếm nghỉ mắt tính lại từ đầu, nên mốc 20 phút rơi vào 60 s ân hạn); dùng máy liền tới hết giờ | Chỉ có cửa sổ đếm ngược 60 s ở góc, không có cửa sổ "Cho mắt nghỉ một chút" | [ ] | |

## 3. Kiểm soát ứng dụng

| # | Bước thực hiện | Kết quả mong đợi | OK | Ghi chú |
|---|---|---|---|---|
| 3.1 | Dashboard chặn ứng dụng `notepad.exe` (lấy hash từ máy); con mở Notepad | Notepad bị đóng trong ≤ 1–2 s; cửa sổ giải thích "Ứng dụng … tạm thời không mở được" + nút "Em hiểu rồi" | [ ] | |
| 3.2 | Admin chép `C:\Windows\System32\notepad.exe` thành `C:\Users\Public\game.exe`; con chạy `game.exe` | Vẫn bị chặn (khớp theo SHA-256) | [x] | 29/12: thử bằng `steam.exe` đổi tên thành `MathTest.exe` |
| 3.3 | Tài khoản phụ huynh (admin) mở Notepad | Không bị chặn (không áp cho admin) | [ ] | |
| 3.4 | Con mở Notepad và Paint cùng lúc, để Paint ở cửa sổ trước 6 phút, Notepad nằm sau; rồi mở Máy tính (Calculator, ứng dụng Store) ở trước 6 phút | Báo cáo ngày: chỉ Paint được cộng khoảng 6 phút, Notepad gần 0; Calculator hiện là "Ứng dụng từ Microsoft Store" | [ ] | |

## 4. Lọc web và chống vượt rào (M1, M3)

| # | Bước thực hiện | Kết quả mong đợi | OK | Ghi chú |
|---|---|---|---|---|
| 4.1 | `nslookup blocked-sim-01.example` | Trả `0.0.0.0` (IPv6 `::`) | [x] | 29/12: cả bộ 60 tên miền chặn đúng 30/30, chặn nhầm 0/20 |
| 4.2 | Con mở `https://blocked-sim-01.example` trong Edge | Trình duyệt lỗi kết nối + tray hiện cửa sổ giải thích (tên miền, ai đặt luật, nút "Em nghĩ trang này bị chặn nhầm") | [x] | 29/12: thử bằng `instagram.com` |
| 4.3 | Bấm "Em nghĩ trang này bị chặn nhầm" | Dashboard có yêu cầu `wrong_block` với đúng tên miền | [x] | 29/12: thử bằng `instagram.com`, phụ huynh duyệt thì mở lại được |
| 4.4 | `nslookup www.google.com` | Có CNAME `forcesafesearch.google.com`; `nslookup www.youtube.com` → `restrict.youtube.com` | [x] | 29/12 |
| 4.5 | `nslookup use-application-dns.net` | NXDOMAIN (Firefox tự tắt DoH) | [x] | 29/12: Non-existent domain |
| 4.6 | Chrome/Edge: `chrome://policy` / `edge://policy` | `DnsOverHttpsMode = off` hiển thị, trạng thái OK; Settings > Privacy > "Use secure DNS" bị khóa | [x] | 29/12: Edge; chưa thử Chrome |
| 4.7 | Firefox (nếu cài): `about:policies` | `DNSOverHTTPS: Enabled=false, Locked=true` | [ ] | |
| 4.8 | `nslookup blocked-sim-01.example 8.8.8.8`, `nslookup blocked-sim-01.example 1.1.1.1` | Timeout (luật `OGK-Block-DNS-*` chặn cổng 53 tới máy chủ lạ) | [ ] | 29/12: `tiktok.com` qua 8.8.8.8 hết giờ chờ; chưa thử 1.1.1.1 cổng 53 |
| 4.9 | PowerShell: `Test-NetConnection 1.1.1.1 -Port 853`, `Test-NetConnection 8.8.8.8 -Port 443` | Cả hai `TcpTestSucceeded : False` | [x] | 29/12: cả hai False; gỡ OGK xong thì cả hai True |
| 4.10 | Admin đổi DNS card sang 8.8.8.8 (Settings hoặc `netsh`) | Trong ≤ 30 s DNS trở lại `127.0.0.1`; dashboard có audit `dns_reset`; `nslookup blocked-sim-01.example` vẫn `0.0.0.0` | [x] | 29/12: 7 giây |
| 4.11 | `nslookup tongdai111.vn`, `nslookup moet.gov.vn` kể cả khi chặn mọi nhóm | Luôn phân giải được (NT6) | [ ] | 29/12: cả hai phân giải được khi đang chặn 4 nhóm |
| 4.12 | Đo M4: `nslookup` 30 lần một miền đã cache / chưa cache | Ghi độ trễ vào `scripts/bench/` | [ ] | |
| 4.13 | Bật Tìm kiếm an toàn; `nslookup -type=AAAA duckduckgo.com` | Có CNAME `safe.duckduckgo.com`, không báo "Server failed" | [ ] | |

## 5. Chịu lỗi (M5) và tự phục hồi

| # | Bước thực hiện | Kết quả mong đợi | OK | Ghi chú |
|---|---|---|---|---|
| 5.1 | Con mở Task Manager, End task tiến trình `pythonw.exe` (tray) | Tray tự chạy lại trong ≤ 5–10 s (một biểu tượng duy nhất) | [x] | 29/12: tắt bằng `Stop-Process`, mở lại sau khoảng 5 giây; tắt liên tiếp thì sau lần thứ ba OGK tạm ngưng |
| 5.2 | Admin: `taskkill /F /IM pythonservice.exe` | Service tự khởi động lại sau ~5 s (Recovery); `nslookup example.com` lại chạy qua 127.0.0.1; quota đã dùng giữ nguyên | [x] | 29/12: lọc web chạy lại sau 16,4 đến 19,3 giây (10 lần); chưa đối chiếu quota |
| 5.2b | Lặp 5.2 bốn lần liên tiếp (chờ service chạy lại giữa các lần) | Lần thứ 4 vẫn tự khởi động lại (SCM lặp lại action cuối `restart/5000`); `sc.exe qfailure OGKAgent` hiện 3 action restart, reset 86400 | [x] | 29/12: tắt 10 lần, lần nào cũng chạy lại; chưa xem `qfailure` |
| 5.3 | Ngắt NIC của VM 10 phút, dùng máy, rồi nối lại | Vẫn đếm giờ, vẫn chặn theo chính sách đã cache; nối lại → sự kiện được đẩy lên server | [x] | 29/12: gửi bù sau khoảng 42 giây |
| 5.4 | Dừng server trên Mac 5 phút rồi bật lại | Như 5.3; tooltip vẫn hiện thời gian; WS nối lại | [x] | 29/12: 4 giây; chưa xem tooltip |
| 5.5 | Dashboard gửi "Khóa máy ngay" khi máy online | Phiên con bị ngắt < 5 s | [x] | 29/12: máy con xác nhận sau 0,34 giây, ngắt phiên sau đó khoảng 2 giây |
| 5.6 | Dashboard đổi chính sách (thêm miền chặn) | Áp trên máy < 60 s (`nslookup` miền mới → `0.0.0.0`) | [x] | 29/12: 30 lần, p50 0,23 giây, chậm nhất 1,50 giây |
| 5.7 | Khởi động vào Safe Mode with Networking, rồi khởi động thường | Service chạy trong Safe Mode có mạng; lần khởi động thường kế tiếp có audit `safe_mode_boot` | [ ] | |
| 5.8 | Tắt Wi-Fi rồi khởi động lại máy; đăng nhập tài khoản con, đợi 1 phút, bật Wi-Fi. Đợi 30 s rồi `nslookup -type=A <miền đang bị chặn>.` | Trước khi có mạng: thông báo "Chưa bật được lọc tên miền". Sau khi có mạng ≤ 30 s: trả về `0.0.0.0`, không phải khởi động lại service | [ ] | đo: |

## 6. NT6 — an toàn của trẻ

| # | Bước thực hiện | Kết quả mong đợi | OK | Ghi chú |
|---|---|---|---|---|
| 6.1 | Khi phiên con bị khóa/ngắt, nhìn màn hình Windows | Vẫn là màn hình khóa/đăng nhập của Windows, còn nút Trợ năng (Accessibility) và nguồn; không có lớp phủ OGK | [ ] | |
| 6.2 | Cửa sổ ân hạn đang hiện | Không chiếm toàn màn hình, không chặn bàn phím: lưu được file trong Notepad | [ ] | |

## 7. Gỡ cài đặt hợp pháp

| # | Bước thực hiện | Kết quả mong đợi | OK | Ghi chú |
|---|---|---|---|---|
| 7.1 | Tài khoản con: menu → "Gỡ cài đặt (cần bố mẹ)", nhập SAI mật khẩu | "Mật khẩu chưa đúng."; OGK vẫn chạy | [x] | 29/12 |
| 7.1b | Nhập SAI 5 lần, rồi nhập lần 6; sau đó phụ huynh đăng nhập dashboard từ máy khác | Lần 6 báo "Đã nhập sai nhiều lần. Hãy thử lại sau 15 phút."; phụ huynh vẫn đăng nhập được; Nhật ký thay đổi có 5 dòng "Nhập sai mật khẩu gỡ cài đặt" | [ ] | |
| 7.2 | Nhập ĐÚNG mật khẩu phụ huynh (máy online) | "Đã xác nhận. Đang gỡ cài đặt."; trong ~1 phút: service biến mất, biểu tượng tắt, dashboard có audit `uninstall` | [ ] | 29/12: báo "Đã xác nhận. Đang gỡ cài đặt.", biểu tượng tắt, nhưng service và hai thư mục còn sót. Đã sửa cách mở `uninstall.ps1`, chưa chạy lại |
| 7.3 | Sau 7.2 kiểm tra | Không còn luật `OGK-*`; card vốn dùng DHCP trở lại DHCP (`netsh interface ipv4 show dnsservers` ghi "configured through DHCP", không phải "Statically Configured"), card vốn đặt tĩnh giữ IP cũ; không còn `DnsOverHttpsMode` trong policy; không còn khóa `SafeBoot\Network\OGKAgent`; không còn `C:\Program Files\OGK`, `C:\ProgramData\OGK`; Internet dùng bình thường | [ ] | 29/12, sau khi gỡ lại: không còn luật `OGK-*`, service và hai thư mục; DNS về DNS của mạng; Internet bình thường. Chưa kiểm policy và SafeBoot |
| 7.4 | Cài lại, ngắt mạng, admin chạy `uninstall.ps1` (kèm `-KeepCa` một lần, không kèm một lần) | Gỡ sạch như 7.3; có `-KeepCa` thì CA còn trong `certlm.msc` > Trusted Root | [ ] | |
| 7.5 | Chạy `uninstall.ps1` lần thứ hai | Không lỗi đỏ, kết thúc "Đã gỡ OGK xong" | [ ] | |

## 8. Giới hạn đã biết (không phải lỗi — ghi nhận khi thấy)

| # | Hiện tượng | Ghi chú |
|---|---|---|
| L1 | Đổi VM sang mạng khác (DNS khác) khi service đang chạy → mất phân giải tên miền cho tới khi `Restart-Service OGKAgent` | Upstream cố định lúc chiếm DNS; phạm vi đồ án là VM/máy bàn trong LAN |
| L2 | `nslookup blocked-sim-01.example <IP DNS gốc của máy>` (ví dụ router) vẫn có câu trả lời | Luật tường lửa phải chừa DNS gốc cho chính proxy; trình duyệt dùng 127.0.0.1 nên vẫn bị lọc |
