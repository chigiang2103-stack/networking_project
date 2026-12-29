# OGK: khai báo sử dụng AI

Phần lớn mã nguồn, kiểm thử và bản nháp tài liệu của OGK do AI viết theo yêu cầu của nhóm. Nhóm chọn phương án, chạy thử trên máy thật và chịu trách nhiệm về toàn bộ nội dung nộp.

## 1. Công cụ

- Claude Code (Anthropic): dùng trong 13 ngày, từ 11/11/2026 đến 29/12/2026, cho đặc tả, mã nguồn, kiểm thử và tài liệu.
- Dreamina: tạo ảnh nền cho giao diện ngày 20/11/2026, sau đó đã gỡ.
- VieNeu-TTS: tạo giọng đọc cho video demo ngày 25/12 và 29/12/2026.

Các bộ hướng dẫn (skill) đã bật trong Claude Code: superpowers, Spec Kit, ponytail, frontend-design, unslop, video-shotcraft, remotion, docx, xlsx và humanizer.

## 2. Nhật ký theo ngày

Cột "Mô hình" lấy từ nhật ký phiên làm việc trên máy của nhóm.

| Ngày | Nhóm yêu cầu hoặc quyết định | AI làm | Mô hình | Commit |
|---|---|---|---|---|
| 11/11 | Đưa đề bài, chọn 10 quyết định kiến trúc D1–D10 qua hỏi đáp từng câu | Phân tích đề bài, viết đặc tả và kế hoạch; viết mã máy chủ, agent, dashboard, kiểm thử và bản nháp tài liệu | Fable 5.2, Opus 5.5, Sonnet 5.5, Haiku 5.5 | `f9dbd0f` đến `873dc42` |
| 12/11 | Yêu cầu hoàn thiện dashboard để xem được trên trình duyệt | Sửa lỗi lớp Windows tìm được khi rà soát, thêm dữ liệu mẫu, xóa tệp thừa | Fable 5.2, Opus 5.5, Sonnet 5.5, Haiku 5.5 | `7b1985f`, `43d0ce8`, `83e5013`, `4d39e40`, `6cd9818`, `8791c46`, `e290f0e` |
| 14/11 | Chê giao diện xấu, muốn gọn hơn | Chỉnh giao diện, thêm cuộn mượt | Fable 5.2 | `703a8fc` |
| 20/11 | Đưa hai video mẫu của giảng viên và tệp mô tả giao diện, chọn các mục cần nâng cấp | Thêm bước trẻ đồng ý, yêu cầu của trẻ, lệnh nghỉ, lệnh bỏ giới hạn và lọc web ba mức; làm lại dashboard; nâng Next.js để vá lỗi bảo mật | Opus 5.5, Sonnet 5.5 | `c74dadc`, `808bb6d`, `6347691` |
| 21/11 | Báo lỗi khi chạy dashboard | Sửa phím tắt đổi giao diện | Opus 5.5 | `4051a34` |
| 30/11 | Yêu cầu rà soát cả dự án, chọn sửa cả 12 mục; hỏi cách nối máy Windows thật; đưa dự án StudyOnTV để tham khảo | Đối chiếu mã với đặc tả, sửa 12 vấn đề, viết hướng dẫn nối thiết bị và kế hoạch thử vượt rào | Opus 5.5, Sonnet 5.5, Sonnet 5 | `f7c8c83`, `89ad19c`, `39383e5`, `e19e80d` |
| 13/12 | Yêu cầu làm lại giao diện theo trang jellykit.site, chê câu chữ giống AI viết | Thiết kế lại dashboard và dải 24 giờ, sửa câu chữ | Opus 5.5, Sonnet 5.5 | gộp vào ngày 24/12 |
| 24/12 | Yêu cầu đối chiếu với đề bài, sửa lỗi, làm lại giao diện | Sửa 11 lỗi, làm lại giao diện, tra văn bản pháp luật trên web, lập danh sách việc | Opus 5.6 | `bc9ed5b`, `6c21f85`, `1c6dd73`, `9db1769`, `5aee4d4`, `6868e50` |
| 25/12 | Cài và quay thử trên laptop Windows, báo các lỗi gặp phải; yêu cầu dựng video và chèn ảnh vào báo cáo | Sửa lỗi card mạng Teredo làm service không chạy và lỗi máy ghép lại còn giữ luật cũ; soạn nháp `BaoCao.docx`; cắt ghép video, lồng tiếng, làm phụ đề | Opus 5.6 | `517a55f`, `eb9e688`, `a364792` và commit sau đó |
| 26/12 | Chọn hướng làm lại trang đăng nhập, muốn con cú chuyển động và ngủ khi trời tối | Làm lại trang đăng nhập và con cú trên trang của trẻ | Opus 5.6 | sau `a364792` |
| 27/12 | Đưa số đo CPU, RAM, DNS trên Windows; yêu cầu mô phỏng các số còn thiếu | Viết `scripts/bench/mo_phong.py` và chạy trên Mac; điền số vào báo cáo và phụ lục mạng; đối chiếu Luật 91/2025/QH15 và 116/2025/QH15 với bản Công báo | Opus 5.6 | sau `a364792` |
| 28/12 | Hoàn thiện báo cáo bản v2, duyệt các tệp thừa cần xóa, yêu cầu viết lại tài liệu cho gọn | Dựng lại `BaoCao.docx` từ bản PDF v2, chạy lại bộ kiểm thử, điền và viết lại các tài liệu trong `docs`, xuất phụ lục mạng ra PDF | Opus 5.6 | sau `a364792` |
| 29/12 | Yêu cầu thêm thưởng giờ theo nhiệm vụ và nhắc nghỉ mắt 20-20-20; bỏ trường `session.ip`; quay lại các cảnh và đo lại trên laptop Windows; gửi bản vá cho lỗi service không khởi động; chạy `netsh` để tìm nguyên nhân DNS bị cài lại liên tục; chạy tcpdump và bộ kiểm thử; yêu cầu dựng lại video và viết gọn báo cáo | Viết hai tính năng mới bằng ba tác nhân AI làm song song (máy chủ, agent, dashboard); viết lại bản vá lỗi service cho Python 3.11 và 3.12; sửa lỗi DNS IPv6 đi vòng qua bộ lọc, lỗi bộ lọc không bật khi Wi-Fi nối trễ, lỗi báo sai số giây khi ngoài khung giờ và cách mở script gỡ cài đặt; soạn các bước quay và lệnh đo, tính số liệu từ nhật ký máy chủ; chia cho nhiều tác nhân làm song song việc xem clip, dựng video, viết gọn báo cáo và cập nhật tài liệu | Opus 5.6 | sau `a364792` |

Hai ngày đầu, Opus phân tích đề bài, viết đặc tả và lớp Windows của agent. Fable chia việc và đọc kết quả rà soát. Sonnet viết phần lớn mã, còn Haiku kiểm tra lại sau khi sửa lỗi.

## 3. Từng phần: AI làm gì, nhóm kiểm tra thế nào

| Phần | AI làm | Nhóm kiểm tra | Phụ trách |
|---|---|---|---|
| Kiến trúc, đặc tả | Phân tích và đề xuất phương án | Chọn D1–D10 ngày 11/11, yêu cầu đối chiếu lại với đề bài ngày 30/11 và 24/12 rồi chọn lỗi cần sửa | Cả nhóm |
| Máy chủ | Viết mã và kiểm thử | Chạy trên Mac và dùng thật ngày 25/12 và 29/12: ghép đôi, đổi luật, gửi lệnh tới laptop Windows | Bùi Chí Giang |
| Lõi agent (đếm giờ, chặn ứng dụng, lọc DNS) | Viết mã và kiểm thử | Ngày 25/12 và 29/12 trên Windows: để hết hạn mức cho máy khóa, chạy ứng dụng đã đổi tên (`notepad.exe`, `steam.exe`), chạy bộ 60 tên miền, thử hai nhóm giờ và thưởng giờ | Nguyễn Phú Bình |
| Phần Windows của agent (service, biểu tượng, script cài) | Viết mã và kiểm thử | Cài, gỡ, cài lại trên laptop thật ngày 25/12 và quay clip; phát hiện service không chạy, biểu tượng không hiện sau khi ghép đôi, mất Wi-Fi sau khi gỡ. Ngày 29/12 cài lại, thử vượt rào, tắt agent 10 lần và gỡ; phát hiện gỡ còn sót service | Nguyễn Phú Bình (mã), Bùi Chí Giang (cài đặt và thử) |
| Dashboard | Viết mã theo yêu cầu và trang tham khảo của nhóm | Xem trên trình duyệt, yêu cầu làm lại vào các ngày 14/11, 20/11, 13/12, 24/12 và 26/12 | Trần Minh Kha |
| Phụ lục mạng M1–M6 | Viết nháp, soạn lệnh đo, tính số liệu, chạy các phép ghi "mô phỏng" | Tự chạy script đo CPU, RAM, DNS và các lệnh `nslookup`, `Test-NetConnection` trên Windows ngày 25/12; ngày 29/12 đo trên Windows độ trễ đổi luật và lệnh khẩn, đếm giờ, mất mạng, máy chủ ngừng, tắt agent; đọc lại ngày 28/12 | Nguyễn Phú Bình |
| Quyền riêng tư, pháp luật, mô hình mối đe dọa | Viết nháp | Đọc lại ngày 28/12 | Trần Minh Kha (riêng tư, pháp luật), Bùi Chí Giang (bảo mật) |
| `BaoCao.docx` | Viết nháp, vẽ sơ đồ, điền số, dựng lại tệp Word từ bản v2, viết gọn lại ngày 29/12 | Đọc lại và hoàn thiện bản v2 ngày 28/12 | Trần Minh Kha |
| Video demo | Cắt ghép, lồng tiếng, phụ đề | Tự quay các cảnh trên máy thật, xem bản dựng rồi đăng YouTube | Trần Minh Kha |

## 4. Đã kiểm chứng tới đâu

Ngày 29/12/2026, nhóm chạy kiểm thử tự động trên macOS: 469 ca đều đạt ([ảnh chụp](anh/kiem-thu.png)). Dashboard qua được kiểm tra kiểu, lint và build. Việc rà soát mã do một tác nhân AI khác làm, không phải người.

Cùng ngày, nhóm quay và đo lại trên laptop Windows, gồm cả thưởng giờ, nhắc nghỉ mắt, mất mạng và máy chủ ngừng. Số liệu từng mẫu nằm trong [`docs/so_lieu`](so_lieu).

Những gì chưa kiểm chứng đủ:

- Mọi phép thử trên Windows làm trên một laptop. Lỗi còn lại và danh sách chưa thử nằm ở mục "Tình trạng kiểm chứng" của [`README.md`](../README.md#tình-trạng-kiểm-chứng).
- Mất mạng, máy chủ ngừng và sai số đếm giờ mới đo một lần. CPU, RAM và độ trễ DNS đo ngày 25/12, không đo lại sau khi thêm tính năng.
- Cách mở script gỡ cài đặt được sửa sau buổi thử, chưa chạy lại trên Windows.
- Nhiều máy con cùng lúc và tài khoản Windows thứ hai mới có số mô phỏng trên macOS.
- Về pháp luật, mới đọc bản Công báo của Điều 24 Luật 91/2025/QH15 và Điều 16 Luật 116/2025/QH15. Các văn bản còn lại tra qua trang tổng hợp.
