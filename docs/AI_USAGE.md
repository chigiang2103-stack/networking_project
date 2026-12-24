# OGK: Khai báo sử dụng công cụ AI

Tài liệu này khai báo việc dùng AI theo yêu cầu của đề bài. Nhóm chịu trách nhiệm về toàn bộ nội dung nộp, kể cả phần do AI sinh ra.

Chỗ nào ghi `[NHÓM ĐIỀN]` là việc chỉ nhóm mới trả lời được. AI không điền thay.

## 1. Công cụ

- **Claude Code** (Anthropic): dùng trong 9 ngày làm việc, từ 11/11/2026 đến 25/12/2026.
- **Dreamina**: tạo một ảnh gia đình (tên tệp ghi ngày 18/11/2026) để làm nền cho dashboard từ ngày 20/11. Ảnh đã bị gỡ ngày 24/12, không còn trong sản phẩm.

Mô hình đã dùng, lấy từ nhật ký phiên làm việc trên máy của nhóm:

| Ngày | Phiên chính | Tác nhân phụ |
|---|---|---|
| 11/11 | Claude Fable 5.2, Claude Opus 5.5 | Claude Sonnet 5.5, Claude Opus 5.5, Claude Haiku 5.5 |
| 12/11 | Claude Fable 5.2 | Claude Opus 5.5, Claude Sonnet 5.5, Claude Haiku 5.5 |
| 14/11 | Claude Fable 5.2 | |
| 20/11 | Claude Opus 5.5, Claude Sonnet 5.5 | |
| 21/11 | Claude Opus 5.5 | |
| 30/11 | Claude Opus 5.5, Claude Sonnet 5.5, Claude Sonnet 5 (2 lượt) | |
| 13/12 | Claude Opus 5.5, Claude Sonnet 5.5 | |
| 24/12 và 25/12 | Claude Opus 5.6 | |

Việc của từng mô hình trong hai ngày đầu:

- **Claude Opus 5.5:** phân tích đề bài, hỏi đáp chốt kiến trúc, viết đặc tả và kế hoạch; viết lớp Windows của agent (`ogk_win`, `win_service.py`, tray, script cài đặt); rà soát toàn bộ lần cuối.
- **Claude Fable 5.2:** chia việc cho các tác nhân phụ, đọc kết quả rà soát, quyết định khi có xung đột.
- **Claude Sonnet 5.5:** sinh mã máy chủ, lõi agent, logic service, dashboard, kiểm thử tích hợp, script đo, bản nháp tài liệu.
- **Claude Haiku 5.5:** kiểm tra lại phạm vi hẹp sau khi sửa lỗi.

**Lưu ý về lịch sử commit:** khoảng 25 commit đầu ghi `Co-Authored-By: Claude Fable 5.2` do một quy tắc đặt sai lúc đầu, dù mã do Sonnet 5.5 hoặc Opus 5.5 sinh ra. Hãy dùng bảng trên, không dùng dòng `Co-Authored-By` của các commit đó để suy ra mô hình.

## 2. Nhật ký theo ngày

| Ngày | Nhóm yêu cầu hoặc quyết định | AI đã làm | Commit |
|---|---|---|---|
| 11/11 | Đưa đề bài; chọn 10 quyết định D1–D10 qua hỏi đáp từng câu | Phân tích đề bài, viết đặc tả và kế hoạch; sinh mã máy chủ, agent, dashboard, kiểm thử và bản nháp tài liệu | `f9dbd0f` … `873dc42` |
| 12/11 | Yêu cầu hoàn thiện dashboard để xem được trên trình duyệt; xóa tệp không dùng | Sửa lỗi lớp Windows tìm được khi rà soát; thêm dữ liệu mẫu để xem giao diện; xóa tệp thừa; ghi lại mô hình đã dùng | `7b1985f`, `43d0ce8`, `83e5013`, `4d39e40`, `6cd9818`, `8791c46`, `e290f0e` |
| 14/11 | Chê phần giao diện xấu, yêu cầu gọn hơn và có hiệu ứng cuộn | Chỉnh giao diện, thêm cuộn mượt | `703a8fc` |
| 20/11 | Đưa hai video mẫu của giảng viên, chọn các mục cần nâng cấp; đưa tệp mô tả giao diện `ui.md` và ảnh tạo bằng Dreamina | So sánh với video mẫu; thêm bước trẻ đồng ý, yêu cầu của trẻ, lệnh nghỉ và bỏ giới hạn, lọc web ba mức; làm lại dashboard; nâng Next.js để vá lỗi bảo mật | `c74dadc`, `808bb6d`, `6347691` |
| 21/11 | Báo lỗi khi chạy dashboard, yêu cầu sửa | Sửa lỗi phím tắt đổi giao diện | `4051a34` |
| 30/11 | Yêu cầu rà soát toàn dự án bằng Spec Kit, chọn sửa cả 12 mục; hỏi cách nối máy Windows thật; đưa dự án StudyOnTV để tham khảo | Đối chiếu mã với đặc tả, sửa 12 vấn đề; viết hướng dẫn kết nối thiết bị, ghi chú tham khảo, kế hoạch thử vượt rào tray | `f7c8c83`, `89ad19c`, `39383e5`, `e19e80d` |
| 13/12 | Yêu cầu làm lại giao diện theo tinh thần trang jellykit.site; chê thanh giờ và câu chữ giống AI viết | Thiết kế lại dashboard và dải 24 giờ, sửa câu chữ, xóa tệp thừa | gộp vào các commit ngày 24/12 |
| 24/12 | Yêu cầu đối chiếu với đề bài và thông báo nộp bài; chê giao diện giống AI làm; yêu cầu sửa lỗi và lập danh sách việc | Sửa 6 lỗi rồi 5 lỗi tiếp theo; làm lại giao diện; tra cứu văn bản pháp luật trên web; lập danh sách việc bằng Excel | `bc9ed5b`, `6c21f85`, `1c6dd73`, `9db1769`, `5aee4d4`, `6868e50` |
| 25/12 | Đồng ý cho soạn nháp báo cáo | Soạn nháp `BaoCao.docx`, vẽ 6 sơ đồ, chụp màn hình với dữ liệu mẫu, cập nhật tệp này; sửa thứ tự lọc DNS ở `BaoCaoKyThuatMang.md` mục M1.1 cho khớp mã | commit chứa dòng này |

Các bộ hướng dẫn (skill) đã bật trong Claude Code: superpowers (lên ý tưởng, viết kế hoạch, viết kiểm thử trước), frontend-design, Spec Kit, unslop, ponytail, xlsx, docx.

> [NHÓM ĐIỀN: nếu nhóm có dùng công cụ AI khác, ví dụ ChatGPT, Gemini hay Copilot, thêm một dòng cho mỗi công cụ và ngày dùng. Bảng trên chỉ có những gì nhật ký của Claude Code ghi lại.]

## 3. Mức độ dùng AI theo từng phần

| Phần | Mức độ dùng AI |
|---|---|
| Kiến trúc và đặc tả | AI phân tích và đề xuất; **nhóm chọn D1–D10** |
| Kế hoạch triển khai | AI sinh |
| Máy chủ (FastAPI) | AI sinh |
| Lõi agent, service, lớp Windows, tray | AI sinh |
| Dashboard (Next.js) | AI sinh theo yêu cầu, tệp mô tả và trang tham khảo của nhóm |
| Kiểm thử tự động và script đo | AI sinh |
| `PRIVACY`, `PRIVACY_KID`, `THREATMODEL`, `BaoCaoKyThuatMang`, `AI_USAGE` | AI sinh bản nháp |
| `BaoCao.docx` | AI sinh bản nháp, sơ đồ và ảnh màn hình; chỗ tô vàng do nhóm điền |
| Số đo và kết quả thử trên Windows | **Không** do AI cung cấp; để trống cho nhóm |

## 4. Kiểm chứng do AI thực hiện

- `pytest`: **416 ca đạt, 0 ca lỗi**, chạy ngày 25/12/2026 trên macOS, Python 3.14.
- Dashboard: kiểm tra kiểu, lint và build; xem ảnh chụp ở màn hình rộng và ở 390 điểm ảnh.
- Chạy cả chuỗi Caddy, Next.js, FastAPI trên macOS ngày 24/12/2026.
- Rà soát mã do tác nhân AI khác làm, **không phải người**.

Nhóm cần tự chạy lại và ghi kết quả của mình ở mục 6.

## 5. Chưa được kiểm chứng

1. **Phần chạy trên Windows chưa từng chạy trên Windows thật:** service, tường lửa, đặt DNS, khóa phiên, DPAPI, phân quyền thư mục, chính sách trình duyệt, tray, script cài và gỡ. Kiểm thử tự động dùng bộ giả lập. `[NHÓM ĐIỀN: ngày thử trên Windows và kết quả]`
2. **Chưa có số đo M4 và M5:** CPU, RAM, độ trễ, sai số đếm giờ, thời gian phục hồi.
3. **Chưa có kết quả thử vượt rào M3** và nghiệm thu trên Windows.
4. **Văn bản pháp luật mới tra qua các trang tổng hợp, chưa đọc văn bản gốc.** Nghị định 356/2025/NĐ-CP được ghi nhận là đã thay thế Nghị định 13/2023/NĐ-CP. Chưa tìm được tình trạng hiệu lực của Nghị định 56/2017/NĐ-CP.
5. Chưa có đánh giá bảo mật độc lập. Danh mục ASVS và bảng STRIDE là phân tích trên thiết kế.

Mục “bước trẻ xác nhận đồng ý chưa được thiết kế” ở bản cũ đã làm xong ngày 20/11/2026 (`child.consent_at`, commit `c74dadc`).

## 6. Bảng để nhóm hoàn thiện

> [NHÓM ĐIỀN: “Kiểm chứng” là việc **bạn** đã làm, ví dụ đọc mã, chạy kiểm thử, chạy trên máy ảo, sửa lỗi tìm được. Không ghi việc AI đã làm.]

| Phần | Công cụ | Mức độ dùng AI | Nhóm đã tự kiểm chứng bằng cách nào | Người chịu trách nhiệm |
|---|---|---|---|---|
| Đặc tả, kiến trúc | Claude Code | Đề xuất; nhóm chọn D1–D10 | `[NHÓM ĐIỀN]` | `[NHÓM ĐIỀN]` |
| Máy chủ (FastAPI, bảo mật) | Claude Code | Sinh mã | `[NHÓM ĐIỀN]` | `[NHÓM ĐIỀN]` |
| Lõi agent `ogk_core` | Claude Code | Sinh mã | `[NHÓM ĐIỀN]` | `[NHÓM ĐIỀN]` |
| Agent Windows (`ogk_win`, service, tray) | Claude Code | Sinh mã | `[NHÓM ĐIỀN: chạy trên máy ảo Windows 11 theo tests/windows_manual.md]` | `[NHÓM ĐIỀN]` |
| Dashboard | Claude Code; ảnh nền Dreamina (đã gỡ) | Sinh mã | `[NHÓM ĐIỀN]` | `[NHÓM ĐIỀN]` |
| Tài liệu pháp lý, riêng tư | Claude Code | Sinh nháp | `[NHÓM ĐIỀN: đối chiếu văn bản gốc]` | `[NHÓM ĐIỀN]` |
| Báo cáo mạng M1–M6 | Claude Code | Sinh khung; số liệu do nhóm đo | `[NHÓM ĐIỀN]` | `[NHÓM ĐIỀN]` |
| Báo cáo chính `BaoCao.docx` | Claude Code (Opus 5.6) | Sinh bản nháp ngày 25/12/2026 | `[NHÓM ĐIỀN: đã đọc lại, sửa và điền phần nào]` | `[NHÓM ĐIỀN]` |
| Video demo | `[NHÓM ĐIỀN]` | `[NHÓM ĐIỀN]` | `[NHÓM ĐIỀN]` | `[NHÓM ĐIỀN]` |

## 7. Lưu ý cho vấn đáp cá nhân

Vấn đáp yêu cầu **từng người** giải thích được các lựa chọn kỹ thuật. Nếu không giải thích được phần mình chịu trách nhiệm thì việc dùng AI không giúp ích. 12 câu tự kiểm tra (đáp án nằm trong spec và `docs/BaoCaoKyThuatMang.md`; hãy tự trả lời bằng lời của mình):

1. Vì sao ký chính sách bằng Ed25519 thay vì HMAC? Trẻ đọc được cấu hình agent thì mất gì/giữ gì?
2. Vì sao chọn chính sách hết hạn *lai* với N = 7 ngày thay vì khóa vĩnh viễn hoặc giữ chính sách cũ mãi?
3. Vì sao dùng DNS proxy cục bộ thay vì WFP, hosts hay proxy HTTP(S)? Giới hạn là gì?
4. `trusted_now` được tính thế nào và vì sao monotonic clock chống chỉnh giờ? Khi nào nó vẫn bị sai?
5. Vì sao không thể hiện trang chặn tùy biến với HTTPS? OGK làm gì thay thế (NT4)?
6. Idempotency key hoạt động ra sao? Điều gì xảy ra khi gửi lại một lô sự kiện?
7. Vì sao tray bị kill thì agent *tạm dừng kiểm soát* sau 3 lần thất bại, và đếm giờ chặt hơn khi tray im lặng?
8. Làm sao chống IDOR? Vì sao trả 404 thay vì 403?
9. Refresh token xoay vòng và phát hiện dùng lại hoạt động thế nào? Kịch bản tấn công nào nó chặn?
10. Vì sao Caddy đứng trước Next.js và Uvicorn (D7)? Vì sao cookie `Secure` cần HTTPS?
11. Vì sao chặn cổng 53/853 bằng Windows Firewall (D8)? Kỹ thuật vượt rào nào vẫn còn?
12. Dữ liệu nào bạn thu, để làm gì, giữ bao lâu, và điểm nào của thiết kế ghi nhận sự đồng ý của cha mẹ (NĐ 13/2023)? Điểm hở nào còn lại?
