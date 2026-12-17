# Tham khảo: dự án StudyOnTV

Tài liệu này ghi lại những gì rút ra từ một dự án có cùng chủ đề (quản lý thời gian dùng thiết bị của trẻ), để nhóm cân nhắc cái gì nên học, cái gì không, rồi quyết định sau. Chưa có thay đổi nào được áp dụng vào code.

| Mục | Nội dung |
|---|---|
| Dự án | https://github.com/chadyi/StudyOnTV |
| Ngày xem | 2026-11-30 |
| Quy mô | Khoảng 580 file, 253 commit, commit đầu 2026-11-02 |
| Giấy phép | "Source Available, Personal Use Only": chỉ dùng cá nhân, phi thương mại; **cấm phân phối lại bản phái sinh** |
| Cách xem | Tải về, chỉ đọc README, tài liệu và một số file nguồn. **Không build, không chạy.** Phần tính năng chủ yếu dựa trên mô tả của tác giả |

---

## 1. StudyOnTV là gì

Ứng dụng **Android** (TV, điện thoại, máy tính bảng), viết bằng Kotlin, cùng một trang quản lý web và một ứng dụng phụ huynh riêng. Ý chính: **trẻ trả lời câu hỏi để được thêm thời gian xem**.

- Dữ liệu (ngân hàng câu hỏi, tiến độ, thời gian dùng) lưu **ngay trên thiết bị**. Không có máy chủ riêng.
- Phụ huynh quản lý bằng trang web chạy trên chính thiết bị, truy cập qua mạng LAN, cổng 8099, HTTP thường.
- Kiểm soát bằng quyền trợ năng, hiển thị trên ứng dụng khác, quyền quản trị thiết bị (chống gỡ).

## 2. So sánh với OGK

| Tiêu chí | StudyOnTV | OGK |
|---|---|---|
| Nền tảng | Android | Windows |
| Trọng tâm | Học để đổi thời gian xem | Minh bạch, lọc mạng, quản lý giờ |
| Kiến trúc | Tự chứa trên thiết bị | Máy chủ + agent, đồng bộ qua mạng |
| Kênh truyền | HTTP trong LAN | TLS 1.2+, CA riêng, ghim khóa công khai |
| Luật | Lưu trên thiết bị | Ký Ed25519, agent chỉ giữ khóa công khai |
| Mật khẩu | PBKDF2-SHA1, 60.000 vòng | argon2id |
| Lọc web | Không thấy trong phần đã đọc | Lọc DNS, SafeSearch, chặn DoH |
| Đồng hồ | Giờ mạng (Android 13+), có xử lý chỉnh giờ | Giờ tin cậy lấy từ máy chủ |
| Chống né tránh | Giữ ứng dụng sống, chặn Cài đặt, chống gỡ, ẩn biểu tượng | Service SYSTEM, không ẩn, không chống gỡ |
| Nhiều trẻ | Tối đa 8 | Có |
| Tài liệu | Rất nhiều, ghi rõ chỗ chưa kiểm chứng | Có, theo yêu cầu đồ án |

**Nhận xét:** về mạng và bảo mật kênh truyền, OGK chặt hơn rõ rệt. StudyOnTV mạnh ở trải nghiệm gia đình và xử lý sự cố thực tế trên nhiều loại thiết bị.

Bảng này dùng được cho mục "công trình liên quan" trong báo cáo, kèm trích dẫn nguồn.

---

## 3. Ý tưởng có thể học

Công sức là ước lượng thô. Cột "Quyết định" để nhóm điền.

### 3.1. Cảnh báo phụ huynh khi máy mất liên lạc hoặc mất tray

- **Họ làm gì:** có "người gác" chạy ngoài thiết bị, kiểm tra định kỳ rằng ứng dụng còn sống, và hướng dẫn rõ giới hạn của nó.
- **Áp vào OGK:** máy chủ đã lưu `last_seen`, nhưng trang tổng quan chỉ hiện chữ "đồng bộ lần cuối". Thêm cảnh báo nổi bật khi máy im lặng quá lâu hoặc có sự kiện `tray_missing`.
- **Công sức:** nhỏ. **Liên quan:** [`tests/windows_tray_bypass.md`](../tests/windows_tray_bypass.md).
- **Quyết định:** [ ] làm  [ ] không  [ ] để sau

### 3.2. Khóa đăng nhập tăng dần

- **Họ làm gì:** sai 5 lần khóa 60 giây, 10 lần khóa 120 giây, từ lần 15 mỗi 5 lần khóa 300 giây.
- **Áp vào OGK:** hiện sai 5 lần là khóa **15 phút**, nên ai biết email cũng có thể cố ý làm phụ huynh bị khóa. Khóa ngắn và tăng dần giảm tác hại này.
- **Công sức:** nhỏ. **Quyết định:** [ ] làm  [ ] không  [ ] để sau

### 3.3. Đổi mật khẩu và hủy phiên cũ

- **Họ làm gì:** đổi mật khẩu thì mọi phiên đăng nhập cũ mất hiệu lực ngay.
- **Áp vào OGK:** hiện **chưa có chức năng đổi mật khẩu** trong dashboard.
- **Công sức:** nhỏ đến vừa. **Quyết định:** [ ] làm  [ ] không  [ ] để sau

### 3.4. Tự chạy test trên mỗi pull request

- **Họ làm gì:** quy trình CI chạy kiểm thử và build trước khi cho gộp.
- **Áp vào OGK:** repo chưa có thư mục `.github`. Thêm một workflow chạy 379 test Python, typecheck, lint và build dashboard.
- **Công sức:** nhỏ. **Quyết định:** [ ] làm  [ ] không  [ ] để sau

### 3.5. Làm nhiệm vụ để được thêm giờ

- **Họ làm gì:** trả lời câu hỏi đúng thì được cộng thời gian. Quy mô rất lớn (ôn tập ngắt quãng, chấm bài bằng AI, nhiều loại câu hỏi).
- **Áp vào OGK:** bản rút gọn. Phụ huynh giao việc (ví dụ "đọc 20 phút") → bé bấm báo xong → phụ huynh duyệt → cộng phút. Dùng lại luồng yêu cầu của bé và lệnh `add_minutes` đã có.
- **Công sức:** vừa. Đây là điểm mới nổi bật cho đồ án, và thiết kế gốc đang liệt kê "thưởng giờ theo nhiệm vụ" ở mục ngoài phạm vi.
- **Quyết định:** [ ] làm  [ ] không  [ ] để sau

### 3.6. Bắt buộc nghỉ sau N phút

- **Họ làm gì:** dùng N phút thì nghỉ M phút, không dùng số dư để bỏ qua, trạng thái giữ qua lần khởi động lại.
- **Áp vào OGK:** hiện chỉ có "cho nghỉ 15 phút" thủ công. Thêm luật tự động (kiểu 20-20-20 trong danh sách ngoài phạm vi).
- **Công sức:** vừa. **Quyết định:** [ ] làm  [ ] không  [ ] để sau

### 3.7. Không tính giờ cho ứng dụng học

- **Họ làm gì:** danh sách ứng dụng (lớp học trực tuyến, trình bảo vệ màn hình) không bị trừ giờ và không bị chặn.
- **Áp vào OGK:** hữu ích, **nhưng có rủi ro**: agent chỉ biết ứng dụng nào **đang chạy**, không biết ứng dụng nào **đang ở phía trước**. Làm đơn giản thì bé mở sẵn ứng dụng học ở nền để không bị tính giờ. Muốn đúng cần lấy cửa sổ đang dùng, mà phần đó chạy trong phiên của bé nên có thể bị làm giả.
- **Công sức:** vừa đến lớn. **Quyết định:** [ ] làm  [ ] không  [ ] để sau

### 3.8. Khung giờ đặc biệt (lớp học, người lớn)

- **Họ làm gì:** khung giờ chính xác đến phút cho "lớp học" (tính hoặc không tính giờ) và "người lớn" (không trừ giờ của bé). Có ưu tiên rõ giữa các luật, xử lý khung qua nửa đêm.
- **Áp vào OGK:** hiện có lưới 7×48 (30 phút một ô) và khung giờ theo nhóm. Có thể thêm "ngoại lệ có thời hạn". Chủ yếu là bài học về cách viết quy tắc ưu tiên, **chưa chắc cần làm**.
- **Công sức:** vừa. **Quyết định:** [ ] làm  [ ] không  [ ] để sau

### 3.9. Cách viết tài liệu và kiểm thử

- Ghi **rõ điều chưa kiểm chứng**, ví dụ "đường dẫn này chưa thử trên thiết bị thật".
- Có biên bản thử trên thiết bị thật cho từng lỗi.
- Có bảng phân biệt "việc code làm được" và "việc phải nhờ người dùng".
- Có danh sách kiểu test **không nên viết** (so sánh với chính hàm đang test, kiểm tra chữ trên nút...).
- **Áp vào OGK:** hợp để làm minh chứng trong báo cáo. Chi phí gần bằng không.
- **Quyết định:** [ ] áp dụng  [ ] không

### 3.10. Truy cập từ xa không cần VPS

- **Họ làm gì:** hướng dẫn nối vào trang quản lý khi ở ngoài nhà bằng mạng riêng ảo (Tailscale) hoặc cổng ra ngoài.
- **Áp vào OGK:** có thể thay một phần cho hướng VPS trong [`KetNoiThietBi.md`](KetNoiThietBi.md).
- **Cẩn thận:** OGK **chiếm DNS** của máy con. Một mạng riêng ảo tự đổi DNS có thể xung đột với bộ lọc. Chưa kiểm chứng.
- **Công sức:** nhỏ (chỉ là hướng dẫn). **Quyết định:** [ ] thêm vào tài liệu  [ ] không

---

## 4. Ý tưởng cân nhắc nhưng ít giá trị với OGK

| Ý tưởng | Lý do ít phù hợp |
|---|---|
| Bù giờ khi tiến trình bị hệ thống giết | OGK chạy service SYSTEM, tự phục hồi sau 5 giây và lưu trạng thái mỗi 10 giây, nên mất tối đa vài giây |
| Giờ mạng thay cho đồng hồ máy | OGK đã dùng giờ tin cậy lấy từ máy chủ, đủ cho mục đích này |
| Nhiều trẻ trên một thiết bị | OGK đã hỗ trợ nhiều trẻ trên một tài khoản phụ huynh |
| Tích hợp Home Assistant, token cho bên thứ ba | Ngoài phạm vi đồ án |

## 5. Không nên lấy

| Thứ | Lý do |
|---|---|
| **Code của họ** | Giấy phép cấm phân phối bản phái sinh. Hai dự án cũng khác nền tảng và ngôn ngữ nên khó dùng lại. Chỉ tham khảo ý tưởng và trích dẫn nguồn |
| Ẩn biểu tượng, chặn Cài đặt, chống gỡ bằng quyền quản trị thiết bị | Trái nguyên tắc minh bạch và danh mục cấm của đề bài (không ẩn, không chống gỡ kiểu mã độc) |
| Chấm bài bằng AI trên đám mây, gửi báo cáo qua webhook, thu thập lỗi bằng dịch vụ bên thứ ba | Đưa dữ liệu của trẻ ra ngoài, trái cam kết trong [`PRIVACY.md`](PRIVACY.md) |
| Trang quản lý bằng HTTP thường | OGK đã dùng TLS có ghim chứng chỉ, tốt hơn |
| Bộ máy câu hỏi đầy đủ | Quá lớn và lệch khỏi trọng tâm mạng và hệ thống |

---

## 6. Thứ tự đề xuất

1. Xử lý vấn đề tray đã ghi trong [`tests/windows_tray_bypass.md`](../tests/windows_tray_bypass.md) sau khi thử trên Windows thật.
2. Các mục nhỏ: 3.1, 3.2, 3.3, 3.4.
3. Nếu còn thời gian: chọn một tính năng mới (3.5 hoặc 3.6) làm điểm nhấn.
4. Viết phần công trình liên quan trong báo cáo từ mục 2 và mục 5.

## 7. Điều chưa biết

- Chưa chạy StudyOnTV, nên chưa biết trải nghiệm thật.
- Chưa đọc hết mã nguồn của họ, chỉ đọc phần thời gian, xác thực, mạng và tài liệu.
- Chưa kiểm tra tác giả còn duy trì dự án.
- Công sức ở mục 3 là ước lượng, chưa đo.

## 8. Ghi chú quyết định của nhóm

| Mục | Quyết định | Người quyết định | Ngày |
|---|---|---|---|
| | | | |
