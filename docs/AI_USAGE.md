# OGK — Khai báo sử dụng công cụ AI

Tài liệu này khai báo trung thực việc dùng AI theo yêu cầu của đề bài. Nhóm chịu trách nhiệm về toàn bộ nội dung nộp, kể cả phần do AI sinh ra.

## 1. Công cụ

- **Claude Code** (Anthropic), dùng trong phiên làm việc ngày **11/11/2026**.
- Mô hình đã dùng trong phiên (do phiên điều phối ghi lại, không phải suy đoán):
  - **Claude Opus 5.5**: phân tích đề bài, hỏi đáp chốt kiến trúc, viết spec và kế hoạch server; về sau viết lớp Windows của agent (`ogk_win`, `win_service.py`, tray, script cài đặt), một lượt sửa `Netguard.restore()`, và lượt review toàn bộ cuối cùng.
  - **Claude Fable 5.2**: phiên điều phối (chia việc cho các subagent, viết bản giao việc, đọc kết quả review, ra quyết định khi có xung đột).
  - **Claude Sonnet 5.5**: sinh mã server, lõi agent, logic service của agent, dashboard, test tích hợp, script đo, bản nháp tài liệu; và các lượt review từng phần.
  - **Claude Haiku 5.5**: các lượt kiểm tra lại (re-review) phạm vi hẹp sau khi sửa lỗi.
- **Lưu ý về lịch sử commit:** khoảng 25 commit đầu của các subagent ghi dòng `Co-Authored-By: Claude Fable 5.2` theo một quy tắc chung đặt sai lúc đầu, dù mã do Sonnet 5.5 hoặc Opus 5.5 sinh ra. Các commit sau ghi đúng mô hình. Bảng trên là nguồn chính xác; không dùng dòng `Co-Authored-By` của các commit đầu để suy ra mô hình.

## 2. AI đã được dùng cho việc gì

| Phần | Mức độ dùng AI |
|---|---|
| Phân tích đề bài và đề xuất kiến trúc (spec) | AI phân tích và đề xuất phương án; **các quyết định D1–D10 do thành viên nhóm lựa chọn** qua hỏi đáp từng câu |
| Lập kế hoạch triển khai (plan) | AI sinh |
| Mã nguồn server (FastAPI) | AI sinh |
| Lõi agent `ogk_core` | AI sinh |
| Lớp Windows của agent (`ogk_win`, `service`, `tray`) | AI sinh |
| Dashboard (Next.js) | AI sinh |
| Bản nháp các tài liệu: `PRIVACY.md`, `PRIVACY_KID.md`, `THREATMODEL.md`, `AI_USAGE.md`, bản nguồn `BaoCaoKyThuatMang.md`, `BaoCao-dan-y.md` | AI sinh bản nháp; số đo, kết quả thử nghiệm, ảnh chụp **không** do AI cung cấp và để trống cho nhóm |

## 3. Cách kiểm chứng đã có (do chính quy trình AI thực hiện)

- Kiểm thử tự động: `pytest` cho server và lõi agent; typecheck, lint, build cho dashboard.
- Review mã tự động (do tác nhân AI khác thực hiện, **không phải người**).

Các kiểm chứng trên do công cụ AI chạy trong phiên làm việc; người soạn tài liệu này không có số liệu về số test, số ca đạt hay độ phủ nên **không nêu**. Nhóm cần tự chạy lại và ghi kết quả (mục 5).

## 4. Chưa được kiểm chứng tại thời điểm sinh tài liệu

Nói thẳng, không giảm nhẹ:

1. **Mã chạy trên Windows chưa được chạy trên máy Windows.** Service (win32service, SERVICE_CONTROL_SESSIONCHANGE), luật Windows Firewall (`netsh advfirewall`), đặt DNS card mạng, `WTSDisconnectSession`, DPAPI, ACL, chính sách trình duyệt, tray/overlay/pywebview: tất cả được viết trên macOS (spec dự kiến kiểm thử lõi bằng `FakeWinAdapter`), **chưa từng được chạy trên Windows thật**. Có thể sai khi chạy thật.
2. **Số đo M4 và M5 chưa có.** Không có số liệu CPU/RAM, độ trễ DNS, độ trễ chính sách/lệnh khẩn, sai số đếm giờ, thời gian phục hồi. Mọi bảng kết quả trong `BaoCaoKyThuatMang.md` đang để trống.
3. **Chưa có kết quả thử nghiệm thực tế** cho các kỹ thuật vượt rào M3 và cho tiêu chí nghiệm thu trong đề bài.
4. **Trích dẫn pháp luật chưa được đối chiếu văn bản gốc**; các chỗ ghi `[cần đối chiếu văn bản gốc]` phải được nhóm kiểm tra.
5. Bước trẻ từ đủ 7 tuổi xác nhận đồng ý (NĐ 13/2023) **chưa được thiết kế** (xem `PRIVACY.md` mục 7).
6. Chưa có đánh giá bảo mật độc lập; checklist ASVS và bảng STRIDE là phân tích trên thiết kế.

## 5. Bảng để nhóm hoàn thiện

> [NHÓM ĐIỀN: một dòng cho mỗi phần/thành viên. "Kiểm chứng" là việc **bạn** đã làm (đọc mã từng dòng, chạy test, chạy trên VM, sửa lỗi tìm được...), không phải việc AI đã làm.]

| Phần | Công cụ | Mức độ dùng AI | Nhóm đã tự kiểm chứng bằng cách nào | Người chịu trách nhiệm |
|---|---|---|---|---|
| Spec/kiến trúc | Claude Code | Đề xuất; nhóm chọn D1–D10 | `[NHÓM ĐIỀN]` | `[NHÓM ĐIỀN]` |
| Server (FastAPI, bảo mật) | Claude Code | Sinh mã | `[NHÓM ĐIỀN]` | `[NHÓM ĐIỀN]` |
| Lõi agent `ogk_core` | Claude Code | Sinh mã | `[NHÓM ĐIỀN]` | `[NHÓM ĐIỀN]` |
| Agent Windows (`ogk_win`, service, tray) | Claude Code | Sinh mã | `[NHÓM ĐIỀN: chạy trên VM Windows 11 theo tests/windows_manual.md]` | `[NHÓM ĐIỀN]` |
| Dashboard | Claude Code | Sinh mã | `[NHÓM ĐIỀN]` | `[NHÓM ĐIỀN]` |
| Tài liệu pháp lý/riêng tư | Claude Code | Sinh nháp | `[NHÓM ĐIỀN: đối chiếu văn bản gốc]` | `[NHÓM ĐIỀN]` |
| Báo cáo mạng M1–M6 | Claude Code | Sinh khung; số liệu do nhóm đo | `[NHÓM ĐIỀN]` | `[NHÓM ĐIỀN]` |
| Báo cáo chính | `[NHÓM ĐIỀN: ghi rõ nếu có dùng AI để viết/sửa]` | `[NHÓM ĐIỀN]` | `[NHÓM ĐIỀN]` | `[NHÓM ĐIỀN]` |

## 6. Lưu ý cho vấn đáp cá nhân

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
