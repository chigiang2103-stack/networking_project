# Dàn ý báo cáo chính (20–30 trang)

Chỉ là dàn ý và con trỏ tới tài liệu nguồn. Nội dung báo cáo do nhóm tự viết bằng lời của mình (xem `docs/AI_USAGE.md`). Số trang gợi ý chỉ để cân đối, nhóm tự điều chỉnh.

Chuẩn đầu ra (trích đề bài `content/QuanLyMayTinhTreEm.docx`):
LO1 kiến trúc client–server và giao thức đồng bộ · LO2 kiểm soát ở tầng DNS và tiến trình trên Windows · LO3 phân tích đường vòng và đối phó có nêu giới hạn · LO4 bảo mật và tối thiểu dữ liệu · LO5 khung pháp lý Việt Nam vào quyết định thiết kế · LO6 đo lường, kiểm thử và bảo vệ lựa chọn kỹ thuật.

| # | Mục báo cáo | Gợi ý trang | Con trỏ nguồn | LO |
|---|---|---|---|---|
| 1 | Giới thiệu: bài toán, phạm vi, nguyên tắc NT1–NT6, danh mục cấm | 1–2 | Spec mục 0; đề bài | LO5 |
| 2 | Kiến trúc tổng thể và các quyết định D1–D10 (lý do chọn) | 3–4 | Spec mục 0, 1 | LO1 |
| 3 | Mô hình dữ liệu và lưu trữ/xóa | 2 | Spec mục 2; `docs/PRIVACY.md` mục 1–2, 4 | LO1, LO4 |
| 4 | Giao thức và API: ghép đôi, token, heartbeat, lệnh khẩn, chính sách ký, local API | 3–4 | Spec mục 3 | LO1 |
| 5 | Kiểm soát tầng DNS: DNS proxy, thứ tự quyết định, SafeSearch, so sánh phương án | 3 | Spec 4.1; `docs/BaoCaoKyThuatMang.md` M1, M2 | LO2 |
| 6 | Kiểm soát tiến trình, đếm giờ, khóa máy, chính sách hết hạn | 2–3 | Spec 4.2–4.4 | LO2 |
| 7 | Đồng bộ thời gian tin cậy | 1–2 | Spec 3.4; `BaoCaoKyThuatMang.md` M6 | LO1, LO3 |
| 8 | Phân tích đường vòng và đối phó, giới hạn | 2–3 | Spec 4.5; `BaoCaoKyThuatMang.md` M3; `docs/THREATMODEL.md` mục 2–3 | LO3 |
| 9 | Bảo mật: xác thực, phiên, CSRF, mã hóa, phân quyền, nhật ký; STRIDE; ASVS | 2–3 | Spec mục 5; `docs/THREATMODEL.md` | LO4 |
| 10 | Quyền riêng tư và pháp lý: bảng dữ liệu, ánh xạ luật vào thiết kế, điểm hở (trẻ ≥ 7 tuổi) | 2–3 | `docs/PRIVACY.md` mục 1–7; `docs/PRIVACY_KID.md` | LO4, LO5 |
| 11 | Giao diện phụ huynh và giao diện cho trẻ (`/kid`), minh bạch hai chiều | 2 | Spec 3.6, 6.4; `dashboard/` | LO1, LO5 |
| 12 | Kiểm thử và kết quả: unit, tích hợp, thủ công trên VM Windows | 2 | Spec 6.1; `tests/`; `tests/windows_manual.md` | LO6 |
| 13 | Đo hiệu năng và chịu lỗi | 2 | Spec 6.2, 6.3; `BaoCaoKyThuatMang.md` M4, M5 | LO6 |
| 14 | Hạn chế, rủi ro còn lại, hướng phát triển (WFP, đồng ý của trẻ, TOTP …) | 1 | Spec mục 0 (ngoài phạm vi), 4.5; `PRIVACY.md` mục 7 | LO3, LO5 |
| 15 | Khai báo sử dụng AI | 1 | `docs/AI_USAGE.md` | LO6 |
| 16 | Phân công và tự đánh giá đóng góp (%) | 1 | `[NHÓM ĐIỀN: bảng thành viên ↔ phần việc ↔ % đóng góp; do cả nhóm thống nhất, tổng 100%]` | — |
| 17 | Tài liệu tham khảo (văn bản pháp luật đã đối chiếu bản gốc, ASVS, RFC/tài liệu Microsoft đã dùng) | 1 | `[NHÓM ĐIỀN: chỉ liệt kê nguồn nhóm đã thực sự đọc]` | LO5 |
| P | Phụ lục: `BaoCaoKyThuatMang.pdf` (M1–M6), `THREATMODEL.md`, `PRIVACY.md` | — | Các file trong `docs/` | — |

## Ánh xạ LO → mục báo cáo

| LO | Mục |
|---|---|
| LO1 | 2, 3, 4, 7, 11 |
| LO2 | 5, 6 |
| LO3 | 7, 8, 14 |
| LO4 | 3, 9, 10 |
| LO5 | 1, 10, 11, 14, 17 |
| LO6 | 12, 13, 15 |

## Việc cần hoàn tất trước khi viết

- Điền mọi `[NHÓM ĐIỀN]` trong `docs/BaoCaoKyThuatMang.md`, `docs/THREATMODEL.md`, `docs/AI_USAGE.md`; xuất `BaoCaoKyThuatMang.pdf`.
- Đối chiếu văn bản pháp luật trong `docs/PRIVACY.md` (mọi chỗ `[cần đối chiếu văn bản gốc]`).
- Chạy hệ thống trên VM Windows 11 và ghi kết quả thật; mục nào chưa làm thì nêu rõ là chưa làm trong báo cáo.
