# Báo cáo kỹ thuật mạng (phụ lục M1–M6)

Đồ án OGK, môn Mạng máy tính, lớp 25CTT1. Nhóm: Bùi Chí Giang (25120053), Nguyễn Phú Bình (25120027), Trần Minh Kha (25120072).

Số liệu đo trên laptop Windows của nhóm trong hai ngày 25/12 và 29/12/2026, máy chủ chạy trên máy Mac cùng mạng Wi-Fi. Số ghi "mô phỏng" chạy trên macOS bằng mã agent và máy chủ thật, riêng lớp Windows là giả lập.

## M1. Luồng gói tin khi trẻ mở trang bị chặn

Lúc khởi động, service ghi lại DNS gốc của từng card mạng rồi đặt DNS IPv4 của card thành `127.0.0.1`, DNS IPv6 thành `::1`. Nếu lúc đó chưa có mạng, service thử lại mỗi 30 giây. Từ đó mọi truy vấn đi qua proxy của OGK. Service cũng tạo các luật tường lửa `OGK-*` và xóa bộ đệm DNS của Windows.

### M1.1 Tên miền bị chặn

```
Trẻ gõ  blocked.example  vào trình duyệt
 │
 ▼
Trình duyệt ──(1)──► Stub resolver Windows (dịch vụ Dnscache, cache cục bộ)
                      │ (không có trong cache)
                      ▼
                (2) UDP  src=cổng ngẫu nhiên → dst=127.0.0.1:53
                      │   DNS query: ID=x, QR=0, RD=1, QDCOUNT=1,
                      │              QNAME=blocked.example, QTYPE=A (và AAAA)
                      ▼
          DNS proxy OGK (service SYSTEM, ogk_core/domain_rules.py)
           Dừng ở bước đầu tiên khớp (trừ bước 4):
            1. danh sách miễn chặn     → chuyển tiếp
            2. use-application-dns.net → NXDOMAIN
            3. máy chủ DoH/DoT đã biết → NXDOMAIN
            4. phụ huynh cho phép      → bỏ qua bước 5, vẫn qua bước 6
            5. tên miền hoặc nhóm bị chặn, nhóm "Hạn chế" hết giờ hay ngoài khung giờ
                                       → 0.0.0.0 / ::, TTL 60
            6. trang có bản an toàn    → trả CNAME + A
            7. còn lại                 → chuyển tiếp (cache RAM theo TTL, chờ DNS gốc 2s)
                      │ khớp bước 5
                      ▼
                (3) UDP  127.0.0.1:53 → cổng ngẫu nhiên của client
                      │   DNS response: cùng ID=x, QR=1, RCODE=NOERROR,
                      │   Answer: blocked.example  A  0.0.0.0  TTL=60
                      │           (AAAA → ::)
                      ▼
        Stub resolver → trình duyệt: địa chỉ 0.0.0.0
                      │
                      ▼
 Trình duyệt không mở được trang (Edge báo ERR_NAME_NOT_RESOLVED)
 Cùng lúc, trong máy:
   - service ghi sự kiện blocked_domain (chỉ tên miền chính) vào event_queue
   - tray lấy thông báo qua HTTP 127.0.0.1:47600 (header X-OGK-Local),
     tối đa 1 lần / 60 giây cho mỗi tên miền
   - tray hiện cửa sổ: tên miền, nhóm, ai đặt luật, ngày đặt,
     nút "Em nghĩ trang này bị chặn nhầm"
   - sự kiện gửi lên máy chủ theo lô: POST /api/device/events (HTTPS, cổng 443)
```

Proxy nghe cả UDP và TCP cổng 53. Bước chặn đứng trước bước tìm kiếm an toàn để khi phụ huynh chặn nhóm Giải trí thì `youtube.com` bị chặn hẳn, không chuyển sang bản hạn chế.

OGK không trả về một trang thông báo chặn, vì với HTTPS trình duyệt sẽ báo lỗi chứng chỉ. Lý do bị chặn hiện trong cửa sổ của OGK. Ngày 25/12/2026, nhóm mở `https://www.instagram.com` bằng Microsoft Edge: trang báo "www.instagram.com's server IP address could not be found." với mã `ERR_NAME_NOT_RESOLVED`, còn cửa sổ OGK ghi "Trang instagram.com tạm thời không mở được", thuộc nhóm Mạng xã hội. Nhóm chưa thử trên Chrome và Firefox.

Trang vừa mở trước khi bị chặn thì có thể vẫn tải được. Ngày 29/12/2026, nhóm mở `example.org` bằng Edge, chặn tên miền này rồi mở lại trong vòng ba phút: cửa sổ OGK báo trang bị chặn nhưng Edge vẫn hiện trang. Có thể Edge dùng lại địa chỉ hoặc nội dung đã lưu; nhóm chưa kiểm chứng.

### M1.2 Tìm kiếm an toàn

```
Trình duyệt ──► stub ──► UDP → 127.0.0.1:53   QNAME=www.google.com  QTYPE=A
DNS proxy: bước 6 khớp (google.*) →
   proxy hỏi forcesafesearch.google.com ở DNS gốc của card
   UDP 53 → DNS gốc (tường lửa chỉ để ngỏ cổng 53 tới các IP này)
Trả lời: www.google.com  CNAME  forcesafesearch.google.com
         forcesafesearch.google.com  A  <IP>
```

| Trang | Chuyển sang |
|---|---|
| `google.*` | `forcesafesearch.google.com` |
| `www.bing.com` | `strict.bing.com` |
| `youtube.com`, `www.youtube.com`, `m.youtube.com` | `restrict.youtube.com` |
| `duckduckgo.com` | `safe.duckduckgo.com` |

### M1.3 Tên miền được phép

```
Client ──UDP→ 127.0.0.1:53  (QNAME=allowed.example)
Proxy: khớp bước 1 hoặc bước 7
  ├─ có trong cache RAM, còn TTL → trả ngay
  └─ không có → UDP 53 → DNS gốc (chờ 2s) → lưu cache theo TTL → trả client
Sự kiện domain_query: gộp theo tên miền chính, mỗi khung 5 phút một dòng
```

### M1.4 Kết quả trên máy thật

Đầu ra dưới đây chép từ clip và ảnh nhóm quay trên Windows ngày 25/12/2026. `Address: 127.0.0.1` là địa chỉ của proxy OGK.

```
PS> nslookup -type=A instagram.com          (bị chặn)
Server:  localhost
Address:  127.0.0.1
Name:    instagram.com
Address:  0.0.0.0
```

```
PS> nslookup -type=A www.google.com         (tìm kiếm an toàn)
Server:  localhost
Address:  127.0.0.1
Name:    forcesafesearch.google.com
Address:  216.239.38.120
Aliases:  www.google.com
```

```
PS> nslookup example.com                    (được phép)
Server:  UnKnown
Address:  127.0.0.1
Non-authoritative answer:
Name:    example.com
Addresses:  2606:4700:10::ac42:93f3
            2606:4700:10::6814:179a
            104.20.23.154
            172.66.147.243
```

![Tên miền kiểm thử bị chặn: nslookup trả 0.0.0.0 và cửa sổ giải thích](anh/E2.png)

![Service đang chạy, DNS qua 127.0.0.1 và 10 luật tường lửa](anh/C3.png)

### M1.5 Bắt gói bằng tcpdump

Nhóm chạy `DnsProxy` của agent trên máy Mac ngày 29/12/2026, hỏi ba tên miền bằng `nslookup` và bắt gói trên card `lo0`. Proxy nghe ở `127.0.0.1:53`, DNS gốc của máy Mac là `127.0.2.2:53`. Các truy vấn DNS khác của máy đã được lọc khỏi ảnh.

![Gói DNS ở hai phía của proxy, tcpdump trên macOS ngày 29/12/2026](anh/M1-tcpdump.png)

Số đứng sau địa chỉ là ID của gói, dấu `+` là cờ RD, dấu `*` là cờ AA. `A?` là câu hỏi, `1/0/0` là số bản ghi trả lời. Bảng dưới ghi đủ các trường của mười gói trong ảnh:

| Luồng | Chiều gói | ID | QR | Câu hỏi | RCODE | Trả lời |
|---|---|---|---|---|---|---|
| Bị chặn | máy hỏi → proxy | 38453 | 0 | blocked-sim-01.example A | | |
| Bị chặn | proxy → máy hỏi | 38453 | 1 | blocked-sim-01.example A | NOERROR | A 0.0.0.0, TTL 60 |
| Tìm kiếm an toàn | máy hỏi → proxy | 1934 | 0 | www.google.com A | | |
| Tìm kiếm an toàn | proxy → DNS gốc | 54498 | 0 | forcesafesearch.google.com A | | |
| Tìm kiếm an toàn | DNS gốc → proxy | 54498 | 1 | forcesafesearch.google.com A | NOERROR | A 216.239.38.120, TTL 75935 |
| Tìm kiếm an toàn | proxy → máy hỏi | 1934 | 1 | www.google.com A | NOERROR | CNAME forcesafesearch.google.com, TTL 60; A 216.239.38.120, TTL 60 |
| Được phép | máy hỏi → proxy | 35098 | 0 | vi.wikipedia.org A | | |
| Được phép | proxy → DNS gốc | 57390 | 0 | vi.wikipedia.org A | | |
| Được phép | DNS gốc → proxy | 57390 | 1 | vi.wikipedia.org A | NOERROR | CNAME dyna.wikimedia.org, TTL 83255; A 103.102.166.224, TTL 180 |
| Được phép | proxy → máy hỏi | 35098 | 1 | vi.wikipedia.org A | NOERROR | như dòng trên |

Truy vấn bị chặn không đi ra DNS gốc. Với các truy vấn còn lại, proxy dùng ID mới khi hỏi DNS gốc rồi đổi về ID cũ khi trả lời.

## M2. So sánh phương án chặn

| Tiêu chí | Tệp hosts | DNS proxy cục bộ (nhóm chọn) | Proxy HTTP(S) | Bộ lọc WFP |
|---|---|---|---|---|
| Độ chính xác | Thấp: chỉ khớp đúng tên miền, không có tên miền con | Cao ở mức tên miền: khớp cả tên miền con, phân loại theo nhóm, ép tìm kiếm an toàn | Cao nhất: thấy cả đường dẫn, nhưng như vậy là thu nhiều dữ liệu hơn mức đề bài cho phép | Cao ở mức IP, cổng và tiến trình; không biết tên miền |
| Chặn HTTPS | Được theo tên miền | Được, vì chặn từ khâu phân giải tên, không cần mở TLS | Phải giải mã TLS bằng cách cài CA riêng lên máy trẻ | Được theo IP |
| Chi phí hiện thực | Thấp | Trung bình: `dnslib`, UDP và TCP, bộ đệm, tường lửa | Cao: giải mã TLS, quản lý chứng chỉ | Cao: API hoặc driver của Windows |
| Dễ bị vượt không | Dễ: sửa tệp hosts, đổi DNS, dùng IP | Trung bình: đổi DNS và DoH đã có cách chặn, vào thẳng bằng IP thì không chặn được | Trung bình: đổi cấu hình proxy, có ứng dụng bỏ qua proxy | Khó hơn, nhưng danh sách IP khó đầy đủ |
| Ảnh hưởng hiệu năng | Không đáng kể | Thêm một bước trong máy, có bộ đệm. Đo được p50 0,31 ms khi qua agent, 3,91 ms khi hỏi thẳng DNS gốc (M4) | Mọi lưu lượng đi qua proxy và bị giải mã | Thấp |

Nhóm chọn DNS proxy vì chặn được HTTPS mà không phải giải mã nội dung của trẻ, và làm được trong thời gian đồ án. Đổi lại, OGK không chặn được trẻ vào web bằng địa chỉ IP. Muốn chặn phải viết thêm bộ lọc WFP.

## M3. Các cách vượt rào

Nhóm chỉ thử trên máy của mình, dùng tài khoản Standard User của trẻ, trừ chỗ ghi khác.

| # | Cách vượt | OGK chống bằng cách nào | Còn hở, vì sao chấp nhận | Kết quả thử |
|---|---|---|---|---|
| 1 | Đổi DNS thủ công | Đổi DNS cần quyền quản trị. Cứ 30 giây agent kiểm tra và đặt lại, ghi `dns_reset`. Tường lửa chặn cổng 53 tới mọi nơi trừ DNS gốc | Hỏi thẳng DNS gốc của mạng thì không qua bộ lọc. Agent cũng cần DNS gốc nên không chặn được địa chỉ này | 29/12/2026: tài khoản con đổi DNS bị từ chối. Quản trị đổi sang 8.8.8.8 thì OGK đặt lại sau 7 giây (một lần thử). Hỏi thẳng 8.8.8.8 thì hết giờ chờ. Ngày 25/12, trên một mạng Wi-Fi khác, 8.8.8.8 vẫn trả lời; hỏi thẳng DNS của mạng thì ra địa chỉ thật. Mô phỏng 30 lần: đặt lại sau 15,7 giây (p50), chậm nhất 29,9 giây |
| 2 | DNS qua HTTPS (DoH) | Tên miền canary và các máy chủ DoH đã biết trả NXDOMAIN. Policy tắt DoH trên Chrome, Edge, Firefox. Tường lửa chặn cổng 443 tới các IP DoH phổ biến | Máy chủ DoH tự dựng trên IP lạ, vì không có danh sách nào đủ | 29/12/2026: canary trả NXDOMAIN. 8.8.8.8 cổng 443 không kết nối được, gỡ OGK xong thì kết nối được. Trên Edge, policy `DnsOverHttpsMode` là `off` và công tắc DNS bảo mật bị khóa. Mô phỏng: 15/15 tên miền DoH trong bảng phân loại không phân giải được. Chưa thử policy trên Chrome và Firefox |
| 3 | DNS qua TLS (DoT) | Tường lửa chặn cổng 853 | Thấp | 29/12/2026: 1.1.1.1 cổng 853 không kết nối được, gỡ OGK xong thì kết nối được |
| 4 | VPN, proxy công cộng | Chặn nhóm `vpn_proxy` theo tên miền. Standard User không cài được driver mạng. Phụ huynh tự thêm phần mềm VPN vào danh sách chặn | Trang proxy chưa có trong danh sách | 29/12/2026: `nordvpn.com` và `protonvpn.com` ra 0.0.0.0. `proxyium.com` không có trong danh sách nên ra địa chỉ thật, không bị chặn. Mô phỏng: 25/25 tên miền nhóm VPN không phân giải được |
| 5 | Vào thẳng bằng địa chỉ IP | Không có, vì bộ lọc DNS không thấy kết nối này | Muốn chặn phải dùng WFP, ngoài phạm vi đồ án | 29/12/2026: gọi `www.tiktok.com` bằng địa chỉ IP (`curl --resolve`) nhận HTTP 200, tức là vào được |
| 6 | Safe Mode | Service đăng ký chạy cả ở Safe Mode có mạng. Lần khởi động sau ghi `safe_mode_boot` | Trung bình. Nên đặt mật khẩu BIOS | Chưa thử. Dự kiến Safe Mode có mạng vẫn bị lọc, Safe Mode thường không có mạng và không đếm giờ |
| 7 | Khởi động từ USB | Không có, nên bật BitLocker và đặt mật khẩu BIOS | Phần mềm trên Windows không can thiệp được | Không thử, vì khi máy chạy hệ điều hành khác thì không có OGK |
| 8 | Tài khoản Windows khác | Áp luật cho mọi phiên không phải quản trị. Nên tắt tài khoản Guest | Thấp | Mô phỏng 30 lần: tài khoản thường thứ hai bị khóa như tài khoản của con, tài khoản quản trị không bị |
| 9 | Tắt tiến trình | Service chạy quyền SYSTEM, chết thì Windows chạy lại sau 5 giây. Biểu tượng bị tắt thì được mở lại | Tắt biểu tượng nhiều lần thì OGK tạm ngưng và báo phụ huynh. Nhóm chấp nhận vì không kiểm soát khi trẻ không thấy biểu tượng | 29/12/2026: tắt biểu tượng liên tục, ba lần đầu được mở lại sau khoảng 5 giây, sau đó OGK tạm ngưng và báo phụ huynh. Tắt agent 10 lần bằng `taskkill /F`: lọc web chạy lại sau 16,4 đến 19,3 giây |
| 10 | Chỉnh đồng hồ | Tính giờ theo đồng hồ tin cậy (M6). Lệch quá 120 giây thì ghi `clock_tamper` | Ngắt mạng, tắt máy rồi tua đồng hồ tới | 29/12/2026: lùi 3 giờ, thời gian còn lại không tăng, nhật ký ghi lệch −10.799 giây |

## M4. Hiệu năng

Máy đo là laptop Windows 11 (build 26300), 16 luồng CPU, RAM 16 GB, trong mạng nội bộ. CPU, RAM và DNS đo ngày 25/12/2026, ba dòng cuối đo ngày 29/12/2026. Script nằm trong `scripts/bench`. p50 và p95 lấy theo thứ hạng gần nhất: sắp xếp n mẫu tăng dần rồi lấy mẫu thứ ⌈0,50·n⌉ và ⌈0,95·n⌉.

| Phép đo | Cách đo | n | p50 | p95 | Ghi chú |
|---|---|---|---|---|---|
| CPU lúc rảnh (%) | `psutil`, mỗi giây một mẫu trong 5 phút, tiến trình service | 300 | 7,80 | 15,60 | Trung bình 8,21; từ 0,00 đến 29,70. Tính trên một luồng CPU |
| RAM lúc rảnh (MB) | Như trên | 300 | 41,02 | 41,17 | Từ 40,85 đến 41,23 |
| CPU lúc cao điểm (%) | Như trên, đồng thời gửi 500 truy vấn DNS | 300 | 6,20 | 10,90 | Trung bình 6,10; từ 0,00 đến 21,90 |
| RAM lúc cao điểm (MB) | Như trên | 300 | 41,22 | 41,39 | Từ 40,71 đến 41,46 |
| DNS không có agent (ms) | 200 truy vấn xoay vòng trên bộ 60 tên miền, hỏi thẳng DNS gốc | 200 | 3,91 | 81,96 | Trung bình 20,28; từ 1,98 đến 240,32 |
| DNS có agent (ms) | Cùng bộ truy vấn, hỏi 127.0.0.1 | 200 | 0,31 | 61,66 | Nhanh hơn nhờ bộ đệm. Lúc cao điểm: 498/500 có trả lời, p50 0,25, p95 238,45 |
| Áp dụng luật mới (giây) | Từ lúc phụ huynh lưu tới lúc agent áp, yêu cầu dưới 60 giây | 30 | 0,23 | 0,44 | Trung bình 0,32; từ 0,22 đến 1,50 |
| Lệnh khẩn (giây) | Từ `created_at` tới `acked_at` trên máy chủ, yêu cầu dưới 5 giây | 30 | 0,05 | 0,32 | Trung bình 0,10; từ 0,02 đến 0,83. Lệnh khóa máy gửi một lần: 0,34, sau đó máy chờ thêm khoảng 2 giây để hiện lời báo rồi mới khóa |
| Sai số đếm giờ (giây) | So với thời gian thật, yêu cầu dưới 30 giây mỗi giờ | 1 | | | Lệch 0 giây sau 28,4 phút, tính cả lúc mất mạng và lúc máy chủ ngừng (M5). Chưa đo đủ 1 giờ. Mô phỏng 8 agent trong 10 phút: lệch dưới 0,3 giây |

Số của từng mẫu đo ngày 29/12 và từng mẫu mô phỏng nằm trong `docs/so_lieu`. Các phép đo ngày 25/12 chỉ có số tổng hợp trong bảng.

## M5. Khả năng chịu lỗi

Nhóm thử trên laptop Windows ngày 29/12/2026. Hai kịch bản đầu mỗi kịch bản một lần, tắt agent thì lặp 10 lần.

| Kịch bản | Mong đợi | Thực tế | Thời gian phục hồi |
|---|---|---|---|
| Mất mạng 10 phút (tắt card Wi-Fi) | Agent vẫn áp luật đã lưu, vẫn đếm giờ, giữ sự kiện lại để gửi sau. Quá 7 ngày không liên lạc được thì dùng luật mặc định | `tiktok.com` vẫn ra 0.0.0.0, giờ vẫn đếm đúng (M4) | WebSocket nối lại sau khoảng 27 giây, gửi bù sự kiện sau khoảng 42 giây |
| Máy chủ ngừng 5 phút | Như mất mạng. Agent thử nối lại sau 1 đến 30 giây, giãn ngẫu nhiên. Lệnh đang chờ đi theo nhịp tim | `tiktok.com` vẫn ra 0.0.0.0, giờ vẫn đếm đúng (M4) | WebSocket nối lại 4 giây sau khi máy chủ chạy lại |
| Agent bị tắt 10 lần bằng `taskkill /F` | Windows chạy lại service sau 5 giây, số giờ đã dùng còn nguyên | Cả 10 lần service đều tự chạy lại. Mô phỏng: giờ đã dùng hụt tối đa 6 giây, vì agent ghi xuống đĩa 10 giây một lần | Lọc web chạy lại sau 16,4 đến 19,3 giây (p50 17,3), gồm 5 giây chờ của Windows |

Giờ bật lại Wi-Fi đọc trên máy con, giờ nối lại đọc từ nhật ký máy chủ, nên hai con số 27 và 42 giây là gần đúng.

Để xem nhiều máy cùng nối lại, nhóm mô phỏng 8 agent ngày 27/12/2026 bằng `scripts/bench/mo_phong.py`. Sau 10 phút mất mạng, WebSocket nối lại trong 3,0 đến 35,2 giây và gửi bù xong sau tối đa 57,1 giây; máy chủ nhận đủ 120 sự kiện `app_start` của mỗi agent, không trùng. Sau khi máy chủ ngừng 2 phút, WebSocket nối lại trong 2,7 đến 17,2 giây.

## M6. Đồng bộ thời gian

```
trusted_now = server_time_at_sync + (monotonic() − monotonic_at_sync)
```

`server_time_at_sync` là giờ máy chủ trong lần liên lạc gần nhất, `monotonic_at_sync` là giá trị đồng hồ đơn điệu lúc nhận. Đồng hồ đơn điệu chỉ đếm tới từ lúc máy khởi động, nên chỉnh giờ Windows không làm đổi `trusted_now`. Hạn mức, ngày (múi giờ Việt Nam) và lịch tuần đều tính theo giá trị này.

Mỗi nhịp tim 60 giây, agent gửi kèm giờ của máy. Nếu giờ máy lệch `trusted_now` quá 120 giây thì agent ghi `clock_tamper` và máy chủ lưu độ lệch để phụ huynh thấy. Lệch ít hơn thì bỏ qua, vì đồng hồ máy tính vẫn trôi và mạng có độ trễ.

Khi máy khởi động lại lúc mất mạng, đồng hồ đơn điệu đếm lại từ đầu. Agent lấy mốc muộn hơn giữa giờ máy và giờ tin cậy đã lưu, nên giờ không lùi lại được. Có mạng thì đồng bộ với máy chủ.

Ngày 29/12/2026, nhóm lùi đồng hồ Windows 3 giờ. Biểu tượng OGK vẫn báo còn 8 giờ 40 phút như trước khi lùi rồi đếm tiếp bình thường. Máy chủ ghi `clock_tamper` với độ lệch −10.799 giây.

Giới hạn:

- Ngắt mạng, tắt máy rồi tua đồng hồ tới thì agent sang ngày mới sớm, cho tới khi có mạng lại.
- Máy ngủ lâu có thể làm `trusted_now` chậm hơn giờ thật và sinh cảnh báo `clock_tamper` nhầm cho tới lần đồng bộ sau. Nhóm chưa thử.
- Máy chủ sai giờ thì các máy con sai theo, nên máy chủ phải bật đồng bộ giờ qua mạng.
