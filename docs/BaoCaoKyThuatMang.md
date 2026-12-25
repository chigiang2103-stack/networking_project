# Báo cáo kỹ thuật mạng — Phụ lục M1–M6 (bản nguồn Markdown)

Nguồn: spec `docs/superpowers/specs/2026-11-11-ogk-architecture-design.md`. Nhóm xuất file này sang PDF (`docs/BaoCaoKyThuatMang.pdf`) sau khi điền xong.

> **Quy ước trung thực:** các phần "thiết kế/mong đợi" dưới đây là mô tả theo spec, **chưa được đo hay thử**. Mọi kết quả thực tế, số đo, ảnh chụp là `> [NHÓM ĐIỀN: …]`. Không điền nếu chưa thực hiện. Ảnh Wireshark, số đo phải chụp/đo từ VM Windows 11 của nhóm.

---

## M1. Luồng gói tin khi trẻ mở trang bị chặn

Thiết lập (spec 4.1): lúc khởi động service ghi lại DNS gốc từng card (dùng làm upstream), đặt DNS IPv4 của card = `127.0.0.1` và bỏ máy chủ DNS IPv6 của card (proxy chỉ nghe 127.0.0.1), tạo luật firewall `OGK-*`, flush cache.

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
           Thứ tự quyết định, dừng ở bước đầu tiên khớp (trừ bước 4):
            1. miễn chặn NT6          → chuyển tiếp
            2. use-application-dns.net → NXDOMAIN
            3. điểm cuối DoH/DoT (block_doh) → NXDOMAIN
            4. allow của phụ huynh    → bỏ qua bước 5, vẫn qua bước 6
            5. block / nhóm trong block_categories / nhóm "Hạn chế" hết giờ hoặc ngoài khung giờ
                                      → 0.0.0.0 / ::, TTL 60
            6. SafeSearch (safesearch) → trả CNAME + A
            7. còn lại                → chuyển tiếp (cache RAM theo TTL, timeout upstream 2s)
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
 Trình duyệt kết nối tới 0.0.0.0 → không tới được (lỗi kết nối)
 Song song, bên trong máy:
   - service ghi event `blocked_domain` (subject = eTLD+1) vào event_queue
   - notice (≤ 1 lần/60s/miền) → tray lấy qua long-poll GET /notices (127.0.0.1:47600, header X-OGK-Local)
   - tray hiện cửa sổ giải thích: tên miền, nhóm, ai đặt luật, ngày đặt,
     nút "Em nghĩ trang này bị chặn nhầm" → POST /request → POST /api/device/requests
   - lô sự kiện đẩy lên server qua HTTPS: POST /api/device/events
```

| Gói | Giao thức/cổng | Trường chính | Ghi chú |
|---|---|---|---|
| (1) | gọi hàm nội bộ | — | Trình duyệt dùng stub resolver của Windows |
| (2) | UDP, đích 127.0.0.1:53 | ID, QR=0, RD=1, QNAME, QTYPE A/AAAA | Proxy cũng lắng nghe TCP 53 (spec 1: `dns_proxy.py` UDP + TCP) |
| (3) | UDP, nguồn 127.0.0.1:53 | cùng ID, QR=1, RCODE=0, Answer 0.0.0.0, TTL 60 | `::` cho AAAA |
| (4) | HTTP 127.0.0.1:47600 | header `X-OGK-Local` | Tray ↔ service, cùng máy |
| (5) | HTTPS (TLS pin), cổng 443 → Caddy | JWT Bearer | Đồng bộ sự kiện lên server |

Vì sao bước chặn đứng trước SafeSearch: khi phụ huynh chặn nhóm Giải trí thì `youtube.com` phải bị chặn hẳn, không chuyển sang bản hạn chế.

Vì sao không thể hiện trang chặn đẹp (NT4): trang chặn cho HTTPS sẽ gây lỗi chứng chỉ; OGK thay bằng cửa sổ giải thích của tray.

> **Hành vi của trình duyệt khi nhận 0.0.0.0 là mô tả theo thông lệ, chưa kiểm chứng:** `[NHÓM ĐIỀN: ghi thông báo lỗi thực tế của Chrome/Edge/Firefox trên VM]`.

### M1.2 SafeSearch (CNAME)

```
Trình duyệt ──► stub ──► UDP → 127.0.0.1:53   QNAME=www.google.com  QTYPE=A
DNS proxy: bước 6 khớp (google.*) →
   proxy tự phân giải forcesafesearch.google.com qua UPSTREAM (DNS gốc của card)
   UDP 53 → upstream (firewall chỉ để ngỏ cổng 53 tới các IP DNS gốc)
Phản hồi cho client: Answer = www.google.com CNAME forcesafesearch.google.com
                              forcesafesearch.google.com A <IP>
```
Các ánh xạ (spec 4.1): `google.*` → `forcesafesearch.google.com`; `www.bing.com` → `strict.bing.com`; `youtube.com` / `www.youtube.com` / `m.youtube.com` → `restrict.youtube.com`; `duckduckgo.com` → `safe.duckduckgo.com`.

### M1.3 Tên miền được phép

```
Client ──UDP→ 127.0.0.1:53  (QNAME=allowed.example)
Proxy: miễn chặn (bước 1), hoặc không bị chặn và không phải trang có bản an toàn (bước 7)
  ├─ có trong cache RAM, còn TTL → trả ngay
  └─ không → UDP 53 → upstream (timeout 2s) → nhận Answer → lưu cache theo TTL → trả client
Event `domain_query`: gộp theo (eTLD+1, khung 5 phút)
```

### M1.4 Bằng chứng cần chụp (Wireshark)

> [NHÓM ĐIỀN: ảnh chụp Wireshark cho 3 luồng M1.1 (bị chặn), M1.2 (SafeSearch), M1.3 (được phép). Cách làm: cài Wireshark kèm **Npcap** (tick "Support loopback traffic") trên VM Windows 11; chọn interface *Npcap Loopback Adapter*; bộ lọc hiển thị `dns && ip.addr == 127.0.0.1`. Để thấy gói proxy → upstream, bắt thêm trên card thật với bộ lọc `dns`. Mỗi ảnh phải thấy rõ ID giao dịch, QNAME, Answer/TTL/RCODE; ghi chú ảnh nào ứng với gói (2),(3) ở bảng trên. Tên miền thử lấy từ `data/testset_domains.csv` (chỉ dùng miền kiểm thử an toàn).]

> [NHÓM ĐIỀN: dán đầu ra của các lệnh, chạy trên VM sau khi service chạy:
> `nslookup <miền bị chặn trong testset> 127.0.0.1`
> `nslookup www.google.com 127.0.0.1` (kỳ vọng CNAME `forcesafesearch.google.com`)
> `nslookup <miền được phép> 127.0.0.1`
> `ipconfig /all` (xác nhận DNS card = 127.0.0.1).]

---

## M2. So sánh phương án chặn

Đánh giá dưới đây là **phân tích thiết kế**, không phải kết quả đo.

| Tiêu chí | hosts | DNS proxy cục bộ (chọn) | Proxy HTTP(S) | WFP (Windows Filtering Platform) |
|---|---|---|---|---|
| Độ chính xác | Thấp: chỉ khớp tên miền chính xác, không miền con, khó SafeSearch động | Cao ở mức tên miền: khớp miền con bằng duyệt hậu tố, phân loại theo nhóm, SafeSearch bằng CNAME | Cao: thấy URL/đường dẫn (nhưng vượt quá mức tối thiểu dữ liệu cho phép) | Cao ở mức IP/cổng/tiến trình; không biết tên miền |
| Khả năng chặn HTTPS | Có theo tên miền, nhưng không phân biệt miền con | Có, vì chặn ở khâu phân giải tên; không cần mở TLS | Chỉ chặn nội dung bằng cách MITM TLS (cài CA riêng vào máy trẻ) | Chặn theo IP; không đọc được tên miền trong TLS |
| Chi phí hiện thực | Thấp | Trung bình (`dnslib`, UDP+TCP, cache, firewall) | Cao (MITM, quản lý chứng chỉ) | Cao (API/driver Windows phức tạp) |
| Khả năng bị vượt | Cao: sửa hosts, đổi DNS, dùng IP | Trung bình: đổi DNS (bị watchdog + firewall), DoH (bị chặn), truy cập bằng IP (**không chặn được**) | Trung bình: cấu hình lại proxy hệ thống, ứng dụng bỏ qua proxy | Thấp hơn: chặn ở tầng mạng, nhưng danh sách IP khó đầy đủ |
| Ảnh hưởng hiệu năng | Không đáng kể | Thêm một bước phân giải cục bộ; có cache RAM. Mức ảnh hưởng thực tế: `[NHÓM ĐIỀN: số đo M4.2]` | Có (toàn bộ lưu lượng đi qua proxy; giải mã TLS) | Thấp ở lõi hệ điều hành |

**Lý do chọn DNS proxy (spec 4.1):** cân bằng tốt nhất giữa độ chính xác, chi phí và hiệu năng; không cần MITM TLS nên phù hợp nguyên tắc tối thiểu dữ liệu (chỉ thấy tên miền). **Giới hạn:** không chặn được truy cập bằng địa chỉ IP trực tiếp; WFP là hướng mở rộng (ngoài phạm vi).

---

## M3. Kỹ thuật vượt rào (spec 4.5)

Cột "Kết quả thử nghiệm thực tế" phải do nhóm thử trên VM bằng tài khoản **Standard User** (trừ khi bước thử yêu cầu admin). Chỉ thử trên máy của nhóm.

| # | Kỹ thuật | Biện pháp đối phó trong thiết kế | Lý do chấp nhận rủi ro còn lại (mức) | Kết quả thử nghiệm thực tế |
|---|---|---|---|---|
| 1 | Đổi DNS thủ công | Trẻ không phải admin; watchdog 30s đặt lại DNS + audit `dns_reset`; firewall chặn cổng 53 tới mọi địa chỉ trừ IP DNS gốc, chặn 853 | Thấp. Còn lại: hỏi thẳng IP DNS gốc (`nslookup <miền chặn> <IP DNS gốc>`) không bị chặn và không qua bộ lọc | [NHÓM ĐIỀN: Bước: (e) chạy `nslookup <miền chặn> <IP DNS gốc>` và ghi kết quả (dự kiến: trả lời được — giới hạn đã biết); (a) Standard User mở Cài đặt mạng → đổi DNS sang 8.8.8.8, ghi nhận có bị từ chối không; (b) nếu đổi được bằng admin, đo sau bao nhiêu giây DNS được đặt lại; (c) `nslookup <miền chặn> 8.8.8.8` xem có timeout do firewall; (d) kiểm tra dòng `dns_reset` ở trang Nhật ký] |
| 2 | DNS-over-HTTPS | Canary `use-application-dns.net` + NXDOMAIN điểm cuối DoH; registry `DnsOverHttpsMode=off` (Chrome/Edge), registry `HKLM\SOFTWARE\Policies\Mozilla\Firefox\DNSOverHTTPS` (Firefox); firewall chặn 443 tới IP DoH phổ biến | Còn lại: DoH tự dựng trên IP lạ | [NHÓM ĐIỀN: Bước: bật "Secure DNS" trong Chrome/Edge/Firefox (nếu còn bật được), thử mở miền bị chặn; thử đặt nhà cung cấp DoH là IP không nằm trong danh sách; ghi kết quả từng trình duyệt] |
| 3 | DNS-over-TLS | Chặn cổng 853 | Thấp | [NHÓM ĐIỀN: Bước: dùng công cụ hỗ trợ DoT (ví dụ `kdig` hoặc cấu hình Private DNS nếu có) tới một resolver công cộng; ghi có bị chặn không; xem luật `OGK-*` bằng `netsh advfirewall firewall show rule name=all`] |
| 4 | VPN / proxy công cộng | Nhóm `vpn_proxy` trong bảng phân loại; PH tự thêm tên tệp/SHA-256 của VPN client vào danh sách ứng dụng chặn (không có danh sách hash dựng sẵn); không phải admin → không cài được driver TAP | Proxy web lạ: chấp nhận, ghi tài liệu | [NHÓM ĐIỀN: Bước: thử tải/cài một VPN client phổ biến (Standard User), thử mở một proxy web công cộng; ghi kết quả và các miền thử] |
| 5 | Truy cập trực tiếp bằng IP | DNS không thấy truy vấn → **không có biện pháp**; WFP là hướng mở rộng | Chấp nhận | [NHÓM ĐIỀN: Bước: lấy IP của một miền bị chặn trong testset (`nslookup` qua DNS khác trên máy khác), thử truy cập `http://<IP>`; ghi kết quả (kỳ vọng theo thiết kế: vào được)] |
| 6 | Safe Mode | Đăng ký service trong `SafeBoot\Network`; Safe Mode tối thiểu không có mạng; lần khởi động thường kế tiếp phát hiện → audit `safe_mode_boot` | Trung bình; khuyến nghị mật khẩu BIOS | [NHÓM ĐIỀN: Bước: khởi động Safe Mode, rồi Safe Mode with Networking; ghi service có chạy/DNS có bị lọc không; khởi động lại bình thường, kiểm tra audit `safe_mode_boot`] |
| 7 | Khởi động từ USB | Ngoài khả năng phần mềm; khuyến nghị BitLocker + mật khẩu BIOS | Chấp nhận | [NHÓM ĐIỀN: ghi "không thử"/"đã thử" — nếu không thể thử trên VM thì nêu rõ lý do; không bịa kết quả] |
| 8 | Tài khoản Windows khác | Áp chính sách cho mọi phiên không phải admin; khuyến nghị tắt Guest | Thấp | [NHÓM ĐIỀN: Bước: tạo tài khoản Standard User thứ hai, đăng nhập, kiểm tra DNS proxy/quota/chặn app có áp dụng không; bật Guest (nếu có) và thử] |
| 9 | Kết thúc tiến trình | Service SYSTEM; Service Recovery khởi động lại sau 5s; tray bị kill → chạy lại | Thấp | [NHÓM ĐIỀN: Bước: Standard User thử End task tiến trình service/tray; admin chạy `taskkill /F /IM <tên tiến trình>`; đo thời gian đến khi DNS proxy phục vụ lại (liên quan M5); tray tự chạy lại sau bao lâu] |
| 10 | Chỉnh đồng hồ | Đồng hồ tin cậy (M6): quota/ngày/lịch theo `trusted_now`; lệch > 120s → audit `clock_tamper` | Thấp | [NHÓM ĐIỀN: Bước: chỉnh giờ Windows lùi 3 giờ, quan sát quota/lịch có đổi không và có dòng `clock_tamper` + `clock_skew_sec` không; thử khi offline rồi khởi động lại (liên quan M6)] |

---

## M4. Phương pháp đo hiệu năng

Spec 6.2: script nằm ở `scripts/bench/`, ≥ 30 mẫu mỗi phép đo, xuất CSV. Cách chạy: `scripts/bench/README.md`. Script mới chỉ được chạy thử trên macOS với agent giả lập để kiểm tra script; chưa có số đo nào trên Windows. Lưu ý khi đánh giá chặn nhầm: 15/20 miền học tập trong `data/testset_domains.csv` nằm trong danh sách miễn trừ, nên phép kiểm tra chặn nhầm trên bộ này còn yếu.

**Quy ước thống kê:** sắp xếp n mẫu tăng dần; p50 = giá trị ở thứ hạng ⌈0,50·n⌉; p95 = giá trị ở thứ hạng ⌈0,95·n⌉ (nearest-rank). Ghi rõ n, đơn vị, và có loại bỏ mẫu khởi động nóng hay không (nêu lý do nếu loại).

| Phép đo | Công cụ/Phương pháp (spec 6.2) | Số mẫu | Chỉ số |
|---|---|---|---|
| CPU/RAM agent lúc rảnh | `psutil` lấy mẫu mỗi 1s trong 5 phút (≈ 300 mẫu) cho tiến trình service (và tray) khi máy không tải | ≥ 30 | CPU % (trung bình, p50, p95), RSS MB |
| CPU/RAM agent lúc cao điểm | Như trên khi chạy tải: ví dụ loạt truy vấn DNS liên tục + mở nhiều tiến trình (nhóm mô tả tải cụ thể đã dùng) | ≥ 30 | như trên |
| Độ trễ DNS có/không agent | 200 truy vấn × bộ 60 miền (`data/testset_domains.csv`); so sánh khi DNS card trỏ vào proxy và khi trỏ thẳng upstream | 200 | p50, p95 (ms) |
| Độ trễ áp dụng chính sách | Từ `created_at` của thay đổi đến thời điểm agent áp (giờ đã hiệu chỉnh) — kịch bản tích hợp #2 | ≥ 30 | p50, p95 (s) |
| Độ trễ lệnh khẩn | Từ lúc gửi `POST /api/devices/{id}/commands` tới khi server báo `delivered: true` (script `command_latency.py`; API phụ huynh không lộ `acked_at` nên không đo được tới lúc agent thực thi xong); mục tiêu thiết kế < 5s | ≥ 30 | p50, p95 (s) |
| Sai số đếm giờ | So với đồng hồ bấm tay trong ≥ 1 giờ liên tục; mục tiêu thiết kế ≤ ±30s/giờ | ≥ 30 phép đo hoặc nêu lý do ít hơn | sai số (s/giờ) |

Cần ghi kèm điều kiện đo: cấu hình VM (số vCPU, RAM), phiên bản Windows, mạng, thời điểm.

| Phép đo | n | p50 | p95 | Ghi chú |
|---|---|---|---|---|
| CPU agent lúc rảnh (%) | `[NHÓM ĐIỀN]` | `[NHÓM ĐIỀN]` | `[NHÓM ĐIỀN]` | |
| RAM agent lúc rảnh (MB) | `[NHÓM ĐIỀN]` | `[NHÓM ĐIỀN]` | `[NHÓM ĐIỀN]` | |
| CPU agent lúc cao điểm (%) | `[NHÓM ĐIỀN]` | `[NHÓM ĐIỀN]` | `[NHÓM ĐIỀN]` | |
| RAM agent lúc cao điểm (MB) | `[NHÓM ĐIỀN]` | `[NHÓM ĐIỀN]` | `[NHÓM ĐIỀN]` | |
| Độ trễ DNS KHÔNG agent (ms) | `[NHÓM ĐIỀN]` | `[NHÓM ĐIỀN]` | `[NHÓM ĐIỀN]` | |
| Độ trễ DNS CÓ agent (ms) | `[NHÓM ĐIỀN]` | `[NHÓM ĐIỀN]` | `[NHÓM ĐIỀN]` | |
| Độ trễ áp dụng chính sách (s) | `[NHÓM ĐIỀN]` | `[NHÓM ĐIỀN]` | `[NHÓM ĐIỀN]` | |
| Độ trễ lệnh khẩn (s) | `[NHÓM ĐIỀN]` | `[NHÓM ĐIỀN]` | `[NHÓM ĐIỀN]` | |
| Sai số đếm giờ (s/giờ) | `[NHÓM ĐIỀN]` | — | — | |

> [NHÓM ĐIỀN: đính kèm file CSV đầu ra của `scripts/bench/` và (tùy chọn) biểu đồ; ghi lệnh chạy và cấu hình VM.]

---

## M5. Kịch bản chịu lỗi

| Kịch bản | Hành vi mong đợi theo thiết kế (spec 6.3, 3.3, 4.4) | Phép đo (spec 6.3) | Hành vi thực tế | Thời gian phục hồi |
|---|---|---|---|---|
| Mất mạng | Agent tiếp tục áp chính sách trong cache và đếm giờ; sự kiện đệm trong `event_queue`; quá 7 ngày không nhận bản mới → chính sách mặc định (D5). Có mạng lại → đồng bộ lô, `idem_key` chống đếm trùng | Ngắt NIC VM 10 phút → thời gian đồng bộ xong sau khi nối lại | [NHÓM ĐIỀN] | [NHÓM ĐIỀN: giây từ lúc nối lại đến lúc `event_queue` rỗng và server nhận đủ, không trùng] |
| Server ngừng | Như mất mạng; WS reconnect backoff 1–30s có jitter; lệnh khẩn đang chờ giao qua heartbeat | Từ lúc server chạy lại → WS nối lại | [NHÓM ĐIỀN] | [NHÓM ĐIỀN: giây] |
| Agent bị kết thúc | Service Recovery khởi động lại sau 5s; quota đã dùng được giữ (lưu ở `usage`); tray được chạy lại | Admin `taskkill` → DNS proxy phục vụ lại | [NHÓM ĐIỀN] | [NHÓM ĐIỀN: giây; và quota trước/sau kill] |

> [NHÓM ĐIỀN: với mỗi kịch bản ghi các bước đã làm, thời điểm bắt đầu/kết thúc và bằng chứng (log, ảnh chụp trang Thiết bị/Nhật ký).]

---

## M6. Đồng bộ thời gian

**Công thức (spec 3.4):**
```
trusted_now = server_time_at_sync + (monotonic() − monotonic_at_sync)
```
- `server_time_at_sync` lấy từ phản hồi server (`server_time` ở enroll/heartbeat); `monotonic_at_sync` là giá trị `monotonic()` tại thời điểm nhận. Hai giá trị lưu trong bảng `clock` của `agent.db`, cùng `last_trusted_time`.
- Quota, `day_key` (múi giờ Asia/Ho_Chi_Minh) và lịch 7×48 đều tính trên `trusted_now`, **không** dùng đồng hồ treo tường.

**Vì sao chỉnh đồng hồ không ảnh hưởng:** đồng hồ monotonic là bộ đếm tăng đều từ lúc khởi động, không phụ thuộc đồng hồ treo tường nên người dùng chỉnh giờ Windows không làm đổi hiệu `monotonic() − monotonic_at_sync`. `trusted_now` chỉ dựa vào mốc từ server cộng thời gian trôi theo monotonic. (Đây là lập luận theo thiết kế, test `clock` dự kiến trong spec 6.1: lùi giờ 3h → `trusted_now` không đổi; kết quả chạy: `[NHÓM ĐIỀN]`.)

**Đối chiếu mỗi heartbeat (60s):** agent gửi `wall_time` (đồng hồ máy); nếu `|wall_time − trusted_now| > 120s` thì ghi audit `clock_tamper` (gửi kèm heartbeat) và server lưu `device.clock_skew_sec`. Lệch < 120s không cảnh báo (dung sai trôi đồng hồ/độ trễ mạng).

**Khởi động lại khi offline:** monotonic được đặt lại sau khi khởi động nên mốc cũ không dùng được; mốc mới = `max(wall_time, last_trusted_time)` và không bao giờ lùi về trước `last_trusted_time`. Khi có mạng, đồng bộ lại với server.

**Giới hạn đã biết (một phần là phân tích của người soạn, spec không nêu — cần nhóm xác nhận/thử):**
1. Tắt máy lâu khi offline: sau khi khởi động, mốc dựa vào `wall_time`; nếu `wall_time` bị tiến lên (trong khi máy tắt/offline) thì `trusted_now` tiến theo, có thể làm sang ngày mới sớm. Chỉ chặn được việc lùi, không chặn được việc tiến cho đến khi có mạng.
2. Thời gian ngủ/hibernate: monotonic có tính hay không thời gian ngủ tùy hệ điều hành/phiên bản Python; nếu không tính, `trusted_now` có thể chậm hơn thực tế và có thể gây cảnh báo `clock_tamper` sai cho đến lần đồng bộ kế tiếp. `[NHÓM ĐIỀN: thử ngủ máy 10 phút rồi xem có sinh clock_tamper không]`.
3. Phụ thuộc server: nếu server sai giờ thì mọi thứ lệch theo; Mac cần bật đồng bộ NTP.
4. Giả định trẻ là Standard User; quyền admin có thể vô hiệu hóa nhiều cơ chế.

> [NHÓM ĐIỀN: kết quả thử M3 #10 (chỉnh giờ), thử khởi động lại offline, và (nếu có) biểu đồ `trusted_now` so với đồng hồ máy theo thời gian.]
