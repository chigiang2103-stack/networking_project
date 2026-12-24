# Kết nối máy Windows với hệ thống OGK

Tài liệu gồm hai phần:

- **Phần 1: Kết nối qua mạng LAN.** Đây là phương án chính của đồ án.
- **Phần 2: Triển khai trên VPS.** Đây là hướng phát triển tiếp theo, chưa triển khai và chưa thử.

> **Tình trạng kiểm chứng.** Server, logic agent và kết nối TLS ghim chứng chỉ đã có kiểm thử tự động trên macOS với bộ giả lập Windows. Phần chạy trên Windows thật (service, tường lửa, tray, `install.ps1`) và Caddy chưa được kiểm chứng. Kết quả cần được ghi vào [`tests/windows_manual.md`](../tests/windows_manual.md).

---

# Phần 1. Kết nối qua mạng LAN

## 1.1. Mô hình

```
                           MẠNG LAN GIA ĐÌNH / PHÒNG LAB

  Máy con (Windows)                                Máy chủ (Mac)
 ┌───────────────────────┐                  ┌──────────────────────────────┐
 │ Service OGKAgent      │   HTTPS + WSS    │ Caddy  :443  (TLS 1.2+)      │
 │  - lọc DNS            │ ───────────────► │   ├─ /api, /ws → API :8000   │
 │  - đếm giờ, khóa máy  │  cổng 443        │   └─ còn lại  → Web :3000    │
 │ Tray (biểu tượng OGK) │                  │                              │
 └───────────────────────┘                  │ API và Web chỉ nghe          │
                                            │ 127.0.0.1                    │
  Trình duyệt phụ huynh ──────────────────► │ Database SQLite              │
                          https://ogk.lab   └──────────────────────────────┘
```

Máy Windows **luôn chủ động gọi ra** máy chủ, nên không phải mở cổng vào nào trên Windows. Trên máy chủ, Caddy là điểm vào duy nhất từ LAN.

| Kênh | Chu kỳ | Dùng để |
|---|---|---|
| HTTPS (heartbeat) | 60 giây | Báo thời gian đã dùng, nhận phiên bản luật mới, lệnh đang chờ và câu trả lời của phụ huynh |
| WebSocket (WSS) | Giữ mở liên tục | Nhận lệnh khẩn và thông báo đổi luật, mục tiêu dưới 5 giây |

## 1.2. Hai bên tin nhau bằng cách nào

| Cơ chế | Chống điều gì |
|---|---|
| CA tự cấp của phòng lab; agent chỉ tin CA này | Máy chủ giả dùng chứng chỉ khác |
| Ghim khóa công khai của chứng chỉ máy chủ (SPKI SHA-256), kiểm tra ngay khi bắt tay TLS | Nghe lén, giả mạo máy chủ trong LAN |
| Mã ghép đôi 8 ký tự, dùng một lần, hạn 10 phút | Máy lạ tự ghép vào tài khoản |
| Token thiết bị 15 phút, refresh token xoay vòng; dùng lại token cũ sau khi token mới đã hoạt động thì thiết bị bị thu hồi | Đánh cắp token |
| Luật ký Ed25519; agent chỉ giữ khóa công khai | Trẻ sửa luật lưu trên máy |

## 1.3. Công cụ cần có

| Máy chủ (Mac) | Máy Windows của con |
|---|---|
| Python 3.11 trở lên | Windows 10/11 bản x64 |
| Node.js 22 trở lên | Python 3.11 trở lên, bản x64, cài **Install for all users** |
| Caddy 2 | Một tài khoản quản trị (phụ huynh) và một tài khoản **Standard User** (con) |
| IP LAN cố định (DHCP reservation trên router) | Internet khi cài, để tải thư viện Python |
| Tường lửa cho phép cổng 443 vào; máy không ngủ trong lúc demo | WebView2 (để mở trang "Hôm nay em đã dùng gì") |

Nếu dùng máy ảo, đặt card mạng ở chế độ **Bridged** để máy ảo cùng LAN với máy chủ. Máy ảo trên Mac chip M thường là Windows ARM, nằm ngoài phạm vi x64 của đồ án, nên máy Windows thật là lựa chọn tốt hơn.

## 1.4. Các bước thực hiện

Ví dụ dùng IP máy chủ `192.168.1.10`. Lệnh đầy đủ nằm ở [`README.md`](../README.md) và [`agent/README.md`](../agent/README.md).

### A. Chuẩn bị máy chủ

1. Đặt IP cố định cho máy chủ trên router.
2. Tạo môi trường Python và cài thư viện server.
3. Tạo CA và chứng chỉ. **Lưu lại mã SPKI** mà lệnh in ra:
   ```bash
   .venv/bin/python scripts/make_ca.py --ip 192.168.1.10 --out certs
   ```
4. Sinh khóa vào `server/.env`, đồng thời kiểm tra có dòng `OGK_ORIGIN=https://ogk.lab`. Nếu dòng này còn là `http://localhost:3000`, trang mở qua `ogk.lab` sẽ từ chối mọi thao tác ghi, kể cả trên màn hình của trẻ.
5. Chạy API: `server/run.sh`.
6. Tạo tài khoản bằng `server/seed.py` và ghi lại hai mật khẩu ngẫu nhiên, vì chúng chỉ in một lần. **Không** thêm `--demo-data`, vì tùy chọn này dùng mật khẩu công khai trong README và tạo dữ liệu hoạt động bịa.
7. Chạy dashboard bản build và chạy Caddy.
8. Trên máy dùng để quản lý: thêm `192.168.1.10 ogk.lab` vào file hosts và tin cậy `certs/ca.pem`.
9. Mở `https://ogk.lab`. Chỉ đi tiếp khi không có cảnh báo chứng chỉ và đăng nhập được.

### B. Chuẩn bị máy Windows

1. Tạo điểm khôi phục hệ thống.
2. Kiểm tra chưa phần mềm nào giữ cổng 53 (thường gặp: Docker, Hyper-V, chia sẻ Internet).
3. Thêm `192.168.1.10 ogk.lab` vào `C:\Windows\System32\drivers\etc\hosts`.
4. Mở `https://ogk.lab` để chắc máy tới được máy chủ. Cảnh báo chứng chỉ lúc này là bình thường, vì CA chưa được cài.
5. Chép `agent/`, `data/` và `ca.pem` sang, giữ `agent/` và `data/` cạnh nhau. **Không chép `ca.key` và `server.key`.**

### C. Ghép đôi và cài đặt

1. Trên dashboard: **Điều khiển từ xa → Ghép đôi máy mới**, xác nhận là người giám hộ rồi lấy mã. Mã chỉ sống 10 phút, nên lấy ngay trước bước sau.
2. Trên Windows, mở PowerShell bằng **Run as administrator**:
   ```powershell
   Set-ExecutionPolicy -Scope Process Bypass -Force
   cd C:\ogk-src\agent
   .\install.ps1 -ServerUrl https://ogk.lab -CaFile C:\ogk-src\ca.pem -Spki <SPKI> -EnrollCode ABCD-1234
   ```
3. Script thực hiện 6 bước: kiểm tra quyền và Python; chép agent và cài thư viện; ghi cấu hình và tin cậy CA; cài service; ghép đôi; khởi động và kiểm tra service. Nếu service không chạy được, script tắt service và cố gắng trả DNS, tường lửa về như cũ.

### D. Kiểm tra sau khi cài

| # | Việc làm | Kết quả mong đợi |
|---|---|---|
| 1 | `nslookup example.com` | Máy chủ DNS là `127.0.0.1` và có câu trả lời |
| 2 | Đăng nhập tài khoản của con | Thấy biểu tượng OGK và thông báo chào |
| 3 | Con mở màn hình của mình | Đọc được OGK làm gì và bấm "Em đã hiểu và đồng ý" |
| 4 | Xem dashboard | Máy hiện online |
| 5 | Chặn thử một tên miền | Trang không mở được, con thấy lý do |
| 6 | Bấm "Khóa máy" | Phiên của con về màn hình khóa Windows trong dưới 5 giây |
| 7 | Con xin thêm giờ, phụ huynh duyệt | Thời gian còn lại tăng |
| 8 | Rút mạng vài phút rồi cắm lại | Luật vẫn áp dụng, dữ liệu được đồng bộ, không trùng |
| 9 | Đổi tên một game bị chặn thành `explorer.exe` rồi chạy | Vẫn bị chặn (cần chặn theo SHA-256) |
| 10 | Mở bàn phím ảo `osk.exe` | Vẫn dùng được |
| 11 | Gỡ cài đặt | DNS, tường lửa và policy trình duyệt trở lại như trước |

Bộ kiểm thử đầy đủ: [`tests/windows_manual.md`](../tests/windows_manual.md), làm mục 0 trước.

## 1.5. Luồng hoạt động sau khi kết nối

1. Agent gửi mã ghép đôi qua kênh TLS đã ghim, rồi nhận token thiết bị và khóa công khai để kiểm chữ ký luật.
2. Agent tải luật, kiểm chữ ký và lưu bản sao trên máy.
3. Cứ 60 giây, heartbeat báo số liệu và hỏi phiên bản luật mới nhất.
4. Phụ huynh đổi luật hoặc gửi lệnh: máy chủ đẩy ngay qua WebSocket. Nếu WebSocket đứt, lệnh đi kèm heartbeat kế tiếp.
5. Mất mạng: agent tiếp tục áp luật đã lưu, đếm giờ và đệm sự kiện. Nếu quá 7 ngày máy chủ chưa xác nhận luật, agent dùng luật an toàn mặc định.

Lệnh gửi khi máy đang tắt:

| Lệnh | Còn hiệu lực tới khi |
|---|---|
| Khóa, mở khóa, xóa dữ liệu trên máy | Máy online trở lại |
| Thêm giờ, bỏ giới hạn | Hết ngày gửi (giờ Việt Nam) |
| Cho nghỉ | Hết số phút nghỉ |

## 1.6. Sự cố thường gặp

| Hiện tượng | Cách xử lý |
|---|---|
| Dashboard báo `ECONNREFUSED 127.0.0.1:8000` | API chưa chạy: chạy `server/run.sh` |
| Không mở được `https://ogk.lab` | Kiểm tra file hosts, IP máy chủ, tường lửa cổng 443, Caddy |
| Trình duyệt quản lý báo chứng chỉ không tin cậy | Chưa tin cậy `ca.pem` |
| Đăng nhập được nhưng mọi thao tác bị từ chối | `OGK_ORIGIN` không khớp địa chỉ đang mở |
| Ghép đôi thất bại | Mã hết hạn hoặc đã dùng; máy không tới được máy chủ. Lấy mã mới, ghép lại rồi khởi động lại service |
| Agent báo chứng chỉ không khớp mã ghim | Chứng chỉ đã được tạo lại: cập nhật `ca.pem` và SPKI trên máy con |
| Máy chủ đổi IP | Sửa file hosts ở các máy và `OGK_LAN_IP` của Caddy. Agent dùng tên `ogk.lab` nên không cần ghép đôi lại |
| Máy con mất mạng sau khi cài | Chạy `uninstall.ps1` bằng quyền quản trị |

## 1.7. Giới hạn của phương án LAN

| Giới hạn | Ảnh hưởng |
|---|---|
| Máy chủ phải bật trong lúc sử dụng | Tắt máy chủ thì agent vẫn áp luật đã lưu, nhưng không nhận lệnh mới |
| Máy con ra khỏi LAN là offline | Không điều khiển từ xa được cho tới khi về lại LAN |
| Đổi mạng khi service đang chạy | Có thể mất phân giải tên miền cho tới khi khởi động lại service; hợp với máy bàn hoặc máy ảo |
| Không tự đăng ký được tài khoản | Tài khoản quản trị tạo tài khoản phụ huynh; phụ huynh tự đổi mật khẩu ở trang chủ. Quên mật khẩu thì chạy `seed.py --new-passwords` trên máy chủ (chỉ cho hai tài khoản do seed tạo) |
| Hai máy của một bé dùng chung hạn mức qua máy chủ | Số liệu trễ tối đa khoảng 60 giây; máy mất mạng chỉ biết số cuối cùng nhận được, nên bé có thể dùng dư |
| Nâng cấp phiên bản | Cập nhật máy chủ trước, máy con sau: máy chủ cũ từ chối trạng thái `paused` của agent mới |
| Chứng chỉ máy chủ hạn 365 ngày, CA hạn 730 ngày | Tạo lại sẽ đổi SPKI; đủ cho thời gian đồ án |
| Truy cập bằng địa chỉ IP trực tiếp | Không bị lọc, do lọc ở tầng DNS |

---

# Phần 2. Hướng phát triển: triển khai trên VPS

> Phần này là đề xuất, **chưa triển khai và chưa thử**.

## 2.1. Vì sao

Đưa máy chủ lên VPS để hệ thống hoạt động như một nền tảng quản lý thiết bị (kiểu MDM): không cần máy cá nhân luôn bật, và máy con ở mạng nào cũng quản lý được. Kiến trúc hiện tại thuận lợi cho hướng này vì agent đã chủ động gọi ra và địa chỉ máy chủ nằm trong cấu hình.

## 2.2. Mô hình đề xuất

```
 Điện thoại / máy tính phụ huynh ──► app.tenmien.vn ───┐
                                                       ├─► VPS: Caddy → Web + API + Database
 Máy Windows của con (agent) ──────► agent.tenmien.vn ─┘
```

| Tên miền | Người dùng | Chứng chỉ |
|---|---|---|
| `app.` | Phụ huynh, màn hình của trẻ | Công khai, Caddy tự xin và gia hạn; không cần cài CA lên máy quản lý |
| `agent.` | Agent | CA riêng và ghim SPKI như hiện nay |

Lý do tách: chứng chỉ công khai mặc định đổi khóa mỗi lần gia hạn, làm mã ghim sai và agent mất kết nối.

## 2.3. So sánh hai phương án

| Tiêu chí | LAN (đồ án) | VPS (phát triển tiếp) |
|---|---|---|
| Máy chủ | Máy cá nhân | VPS chạy liên tục |
| Phạm vi quản lý | Trong LAN | Mọi nơi có Internet |
| Tên miền | `ogk.lab` qua file hosts | Tên miền thật, DNS công khai |
| Chứng chỉ | CA tự cấp | Công khai cho người dùng, CA riêng cho agent |
| Chi phí | Không | VPS và tên miền |
| Bề mặt tấn công | Trong LAN | Toàn Internet |
| Dữ liệu | Ở trong nhà | Trên hạ tầng thuê |
| Vận hành | Bật khi cần | Cần giám sát, sao lưu, cập nhật |

## 2.4. Hạ tầng dự kiến

- VPS Linux khoảng 1–2 vCPU, 2 GB RAM; chỉ mở cổng 80, 443 và SSH bằng khóa.
- API, dashboard và Caddy chạy dưới systemd để tự khởi động lại.
- Sao lưu database hằng ngày; cất riêng `.env` và `ca.key`, không để `ca.key` trên VPS.
- Giám sát `/api/health`.
- **Một tiến trình API duy nhất.** Hệ thống dùng SQLite, WebSocket và trạng thái trong RAM (giới hạn tần suất, danh sách kết nối), nên không hợp với serverless hoặc nhiều bản chạy song song nếu chưa thiết kế lại.
- Không bật proxy HTTPS của CDN (ví dụ Cloudflare) cho `agent.`, vì proxy thay chứng chỉ và làm hỏng mã ghim.

## 2.5. Việc phải làm trước khi triển khai

| Mức | Việc | Lý do |
|---|---|---|
| Bắt buộc | Tạo tài khoản thật, đổi mật khẩu, bỏ tài khoản demo | Mật khẩu demo nằm trong mã nguồn |
| Bắt buộc | Tự cập nhật DNS gốc khi đổi mạng | Laptop ra khỏi nhà có thể mất phân giải tên miền, kéo theo mất liên lạc với máy chủ |
| Bắt buộc | Luôn cho phép tên miền máy chủ trong bộ lọc | Lỡ chặn tên miền này thì agent không nhận được luật sửa lại |
| Bắt buộc | Gia hạn chứng chỉ mà giữ nguyên khóa | Tạo lại hiện nay đổi khóa, làm sai mã ghim trên mọi máy con |
| Nên có | Xác thực hai bước (TOTP) | Trang điều khiển lộ ra Internet |
| Nên có | Điều chỉnh cơ chế khóa tài khoản | Người biết email có thể cố ý làm tài khoản bị khóa 15 phút |
| Về sau | Bộ cài `.msi` ký số, agent tự cập nhật, trang quản trị nhiều gia đình, thông báo đẩy | Để đạt mức một nền tảng MDM |

## 2.6. Điều kiện về dữ liệu và pháp lý

- Đề bài cấm gửi dữ liệu cho bên thứ ba, và [`PRIVACY.md`](PRIVACY.md) đang cam kết dữ liệu không rời máy chủ của gia đình/nhóm trong LAN. Chuyển sang VPS phải được xem lại và cập nhật các cam kết này.
- Dữ liệu thuộc về trẻ em, nên cần rà soát quy định bảo vệ dữ liệu cá nhân hiện hành và ưu tiên đặt máy chủ trong nước.
- Cần bổ sung mối đe dọa từ Internet vào [`THREATMODEL.md`](THREATMODEL.md), vì mô hình hiện tại giả định kẻ tấn công ở trong LAN.

## 2.7. Lộ trình

1. Hoàn tất kiểm thử trên Windows thật qua LAN (Phần 1).
2. Làm bốn việc bắt buộc ở mục 2.5, kèm kiểm thử.
3. Triển khai thử trên VPS với một máy Windows phụ và dữ liệu giả.
4. Thử đổi mạng (Wi‑Fi sang 4G), mất mạng, khôi phục từ bản sao lưu.
5. Cập nhật tài liệu quyền riêng tư và mô hình đe dọa, rồi mới mở rộng.
