ĐẠI HỌC QUỐC GIA THÀNH PHỐ HỒ CHÍ MINH

**TRƯỜNG ĐẠI HỌC KHOA HỌC TỰ NHIÊN**

**KHOA CÔNG NGHỆ THÔNG TIN**

**NHẬT KÝ SỬ DỤNG AI (AI AUDIT REPORT)**

*Môn học: Mạng máy tính • Lớp: 25CTT1*

**OGK (OpenGuard Kids)**

**ỨNG DỤNG HỖ TRỢ QUẢN LÝ VIỆC SỬ DỤNG MÁY TÍNH CỦA TRẺ EM**

*Tổng hợp quá trình làm việc với Claude Code và Google Antigravity*

| **Giảng viên hướng dẫn** | **Đỗ Hoàng Cường** |
| --- | --- |
| **Sinh viên thực hiện** | Bùi Chí Giang — MSSV: 25120053<br>Nguyễn Phú Bình — MSSV: 25120027<br>Trần Minh Kha — MSSV: 25120072 |
| **Công cụ AI sử dụng** | Claude Code (Anthropic); Google Antigravity (Gemini Hydrogen Medium); VieNeu-TTS |
| **Phiên làm việc** | 4 phiên Claude Code (11/11 – 29/12/2026) và 3 phiên Google Antigravity (25/12 – 29/12/2026) |
| **Mã nguồn (GitHub)** | [github.com/chigiang2103-stack/networking_project](https://github.com/chigiang2103-stack/networking_project) |

*Thành phố Hồ Chí Minh, ngày 29 tháng 12 năm 2026*

**MỤC LỤC**

[1. Thông tin chung và phạm vi khai báo](#1-thông-tin-chung-và-phạm-vi-khai-báo)

[1.1. Công cụ và mô hình sử dụng](#11-công-cụ-và-mô-hình-sử-dụng)

[1.2. Nguyên tắc ghi nhận và kiểm chứng](#12-nguyên-tắc-ghi-nhận-và-kiểm-chứng)

[2. Nhật ký làm việc với Claude Code (11/11 – 29/12/2026)](#2-nhật-ký-làm-việc-với-claude-code-1111--29122026)

[2.1. Phiên 1: Thiết kế kiến trúc và viết bản đầu (11/11 – 21/11/2026)](#21-phiên-1-thiết-kế-kiến-trúc-và-viết-bản-đầu-1111--21112026)

[2.2. Phiên 2: Rà soát và chuẩn bị chạy trên Windows (30/11/2026)](#22-phiên-2-rà-soát-và-chuẩn-bị-chạy-trên-windows-30112026)

[2.3. Phiên 3: Làm lại giao diện (13/12/2026)](#23-phiên-3-làm-lại-giao-diện-13122026)

[2.4. Phiên 4: Sửa lỗi, chạy trên Windows thật, đo đạc và tài liệu (24/12 – 29/12/2026)](#24-phiên-4-sửa-lỗi-chạy-trên-windows-thật-đo-đạc-và-tài-liệu-2412--29122026)

[3. Nhật ký làm việc với Google Antigravity (25/12 – 29/12/2026)](#3-nhật-ký-làm-việc-với-google-antigravity-2512--29122026)

[3.1. Phiên 1: Kiểm tra tài liệu, cài đặt Windows và phát hiện lỗi service (25/12/2026)](#31-phiên-1-kiểm-tra-tài-liệu-cài-đặt-windows-và-phát-hiện-lỗi-service-25122026)

[3.2. Phiên 2: Khởi động lại quy trình, vá win_service.py và đo số liệu (25/12 – 27/12/2026)](#32-phiên-2-khởi-động-lại-quy-trình-vá-win_servicepy-và-đo-số-liệu-2512--27122026)

[3.3. Phiên 3: Triển khai Windows, sửa lỗi gỡ cài đặt, mở PR và hoàn thiện báo cáo (29/12/2026)](#33-phiên-3-triển-khai-windows-sửa-lỗi-gỡ-cài-đặt-mở-pr-và-hoàn-thiện-báo-cáo-29122026)

[4. Tổng hợp mức độ sử dụng AI và kiểm chứng của nhóm](#4-tổng-hợp-mức-độ-sử-dụng-ai-và-kiểm-chứng-của-nhóm)

# 1. Thông tin chung và phạm vi khai báo

## 1.1. Công cụ và mô hình sử dụng

Trong suốt quá trình thực hiện đồ án **OpenGuard Kids (OGK)**, nhóm sử dụng hai trợ lý lập trình chính trên hai môi trường bổ trợ nhau (macOS cho máy chủ/giao diện/kiểm thử tự động và Windows 11 cho triển khai/gỡ lỗi agent thực tế), kèm công cụ tổng hợp giọng đọc cho video demo (Bảng 1).

***Bảng 1.*** *Danh sách công cụ và mô hình AI sử dụng trong đồ án*

| **Công cụ** | **Mô hình / Phiên bản** | **Phạm vi sử dụng** | **Thời gian** |
| --- | --- | --- | --- |
| **Claude Code** (Anthropic) | Fable 5.2, Opus 5.5, Sonnet 5.5, Sonnet 5, Haiku 5.5, Opus 5.6 | Phân tích đề bài, thiết kế đặc tả, sinh mã nguồn (server, agent, dashboard), viết ca kiểm thử tự động, dựng video và bản nháp tài liệu (`4` phiên lưu cục bộ). | 11/11 – 29/12/2026 |
| **Google Antigravity** | Gemini Hydrogen Medium | Triển khai và kiểm thử trực tiếp trên Windows thật, chẩn đoán Event Log, sửa lỗi `win_service.py` / `uninstall.ps1` / `tray`, mở PR lên GitHub, chuyển đổi và rà soát báo cáo (`3` phiên, `87` lượt). | 25/12 – 29/12/2026 |
| **VieNeu-TTS** | — | Tạo giọng đọc tổng hợp cho video demo (giọng Hải Đăng). | 25/12 & 29/12/2026 |
| **Công cụ bổ trợ** | `markitdown` (`0.1.10`), `gh` CLI, PowerShell 5.1, Microsoft Word | Chuyển `.docx` sang `.md`, tạo Pull Request trên GitHub, chạy lệnh kiểm chứng trên Windows. | 25/12 – 29/12/2026 |

## 1.2. Nguyên tắc ghi nhận và kiểm chứng

Nhật ký áp dụng nguyên tắc **AI-First, không AI-only** và **Human Review**:

* Nhóm trực tiếp lựa chọn các quyết định thiết kế (như mô hình kiến trúc, chữ ký Ed25519, Caddy, Windows Firewall, phạm vi LAN) và chịu trách nhiệm toàn bộ đối với mã nguồn, số liệu và báo cáo nộp.
* Các câu lệnh gốc ở phần **Claude Code** giữ nguyên văn (chỗ `[…]` là phần đã rút gọn), chọn lọc các tương tác làm thay đổi sản phẩm hoặc quyết định của nhóm.
* Các tương tác ở phần **Google Antigravity** được tổng hợp từ lịch sử `3` phiên làm việc thực tế trên máy Windows.

# 2. Nhật ký làm việc với Claude Code (11/11 – 29/12/2026)

## 2.1. Phiên 1: Thiết kế kiến trúc và viết bản đầu (11/11 – 21/11/2026)

Mô hình sử dụng: **Fable 5.2, Opus 5.5, Sonnet 5.5, Haiku 5.5**.

***Bảng 2.*** *Nhật ký Phiên 1 với Claude Code*

| **Thời gian** | **Yêu cầu của nhóm (Prompt)** | **Đầu ra của Claude Code** | **Human Review / Kiểm chứng** |
| --- | --- | --- | --- |
| 11/11/2026 06:29 PM | Phân tích nội dung dự án trong `content`, đưa ra kiến trúc hệ thống và hỏi kỹ trước khi làm. | Phân tích đề bài, hỏi từng câu về phạm vi, giao diện, môi trường chạy và đề xuất 3 hướng kiến trúc cho agent. | Nhóm trả lời từng câu hỏi và tự chọn phương án. |
| 11/11/2026 06:40 PM | Đồng ý hướng A + Ed25519. | Chốt hướng A và chữ ký Ed25519 cho chính sách; trình bày phần 1/6 của đặc tả. | Nhóm duyệt từng phần đặc tả rồi mới cho viết tiếp. |
| 11/11/2026 06:44 PM | Đổi tên `next-app/` → `dashboard/` cho khớp, phần 1 ổn. | Cập nhật tên thư mục và trình bày phần tiếp theo của đặc tả. | Nhóm duyệt nội dung trước khi chuyển bước. |
| 11/11/2026 06:50 PM | Dùng Windows Firewall và phần 4 ổn. | Chốt Windows Firewall; trình bày phần bảo mật và đề xuất thêm Caddy làm lớp TLS. | Nhóm xem xét phương án HTTPS cho Next.js. |
| 11/11/2026 06:52 PM | Đồng ý thêm Caddy làm lớp TLS và phần 5 ổn. | Chốt Caddy; trình bày phần kiểm thử, đo đạc M4/M5 và giao diện. | Nhóm rà soát tiêu chí kiểm thử. |
| 11/11/2026 06:56 PM | `git init` và gắn repo `networking_project.git`, phần 6 ổn. | Lưu đặc tả vào repo, khởi tạo git, gắn remote GitHub, thêm `.gitignore` tránh đẩy khóa và DB. | Nhóm tạo repo và cung cấp địa chỉ remote. |
| 11/11/2026 07:13 PM | Chia task từng tuần cho các subagent để hoàn thành trong ngày. | Chia việc cho nhiều tác nhân AI; sinh mã máy chủ, agent, dashboard, kiểm thử và bản nháp tài liệu (`f9dbd0f` … `873dc42`). | Nhóm đã chốt kiến trúc trước khi sinh mã. |
| 12/11/2026 07:04 AM | Hoàn thiện dashboard, fix `package.json` và `AGENTS.md` để chạy được giao diện web. | Hoàn thiện dashboard, chạy thử trên Chrome (đăng nhập, 6 trang phụ huynh, 3 trang của trẻ). | Nhóm đánh giá giao diện chưa đạt và yêu cầu làm lại ngày 14/11. |
| 12/11/2026 08:03 AM | Đọc lại toàn bộ thư mục, xóa tệp/thư mục không dùng. | Rà soát và xóa các tệp thừa (`8791c46`). | Nhóm kiểm tra cấu trúc thư mục sau dọn dẹp. |
| 14/11/2026 12:27 AM | Cải tiến front-end cho gọn hơn, thêm hiệu ứng cuộn (`lenis`). | Làm lại giao diện dashboard và thêm cuộn mượt (`703a8fc`). | Nhóm duyệt lại phần hiển thị front-end. |
| 20/11/2026 04:56 PM | Xem 2 video mẫu `@VID_1.mp4`, `@VID_2.mp4` của giảng viên để đối chiếu và nâng cấp BE/FE. | Phân tích video qua ảnh chụp từng đoạn, liệt kê các mục cần nâng cấp (báo rõ không nghe được tiếng). | Nhóm chọn thứ tự làm: mục 1, 8, 5, 3 trước; mục 2, 4, 6, 7 sau. |
| 20/11/2026 05:00 PM | Làm mục 1, 8, 5, 3 và nâng cấp màn hình phù hợp trẻ nhỏ. | Thêm bước trẻ đọc và đồng ý, xin thêm giờ, phụ huynh duyệt; làm lại màn hình trẻ (`c74dadc`, `333` ca đạt). | Nhóm kiểm tra luồng tương tác của trẻ. |
| 20/11/2026 05:29 PM | Chạy `next upgrade --agent=security`. | Nâng Next.js từ `16.4.4` lên `16.4.6` để vá lỗ hổng bảo mật (`808bb6d`). | Nhóm xác nhận bản vá bảo mật. |
| 20/11/2026 05:38 PM | Làm tiếp mục 2, 4, 6, 7 theo `@ui.md` và ảnh nền gia đình trên Next.js. | Hoàn thiện 4 mục còn lại và dựng lại dashboard Next.js theo mô tả (`6347691`). | Nhóm cung cấp mô tả `ui.md` và ảnh tham khảo. |
| 21/11/2026 08:43 PM | Giải thích lỗi `ECONNREFUSED 127.0.0.1:8000` khi chạy `npm run dev`. | Giải thích dashboard cổng `3000` chưa thấy API cổng `8000` đang tắt. | Lỗi phát sinh khi nhóm tự chạy thử dashboard. |
| 21/11/2026 08:47 PM | Sửa lỗi `Cannot read properties of undefined (reading 'toLowerCase')` ở `theme-provider.tsx`. | Sửa trình xử lý phím tắt đổi giao diện khi trình duyệt tự điền mật khẩu. | Nhóm phát hiện lỗi khi tự kiểm thử đăng nhập. |

## 2.2. Phiên 2: Rà soát và chuẩn bị chạy trên Windows (30/11/2026)

Mô hình sử dụng: **Opus 5.5, Sonnet 5.5, Sonnet 5**.

***Bảng 3.*** *Nhật ký Phiên 2 với Claude Code*

| **Thời gian** | **Yêu cầu của nhóm (Prompt)** | **Đầu ra của Claude Code** | **Human Review / Kiểm chứng** |
| --- | --- | --- | --- |
| 30/11/2026 05:59 PM | Đổi tiêu đề và rà soát toàn bộ dự án bằng `spec kit`. | Đối chiếu mã với đặc tả, chỉ ra `12` lỗi (1 rất nặng, 4 nặng ở máy chủ và agent). | Nhóm yêu cầu sửa toàn bộ `12` lỗi. |
| 30/11/2026 06:10 PM | Sửa các lỗi 1–5 rồi tiếp tục 6–12. | Viết kiểm thử trước cho lỗi 1–9, sửa đủ `12` lỗi (`379` ca kiểm thử đạt). | Nhóm kiểm tra kết quả kiểm thử sau sửa. |
| 30/11/2026 06:25 PM | Giải thích workflow từng bước để kết nối máy Windows thật (chỉ giải thích, không code). | Trình bày luồng kết nối cổng `443` và các bước cài đặt; lưu ý phần Windows chưa chạy thật. | Nhóm nắm quy trình chuẩn bị cài lên Windows. |
| 30/11/2026 06:29 PM | Hỏi phương án deploy lên VPS để không phải bật Mac liên tục. | Đề xuất chuyển máy chủ lên VPS và vẽ mô hình mới. | Nhóm từ chối chuyển sang VPS ở đồ án chính, giữ mô hình LAN và chỉ đưa VPS vào hướng phát triển. |
| 30/11/2026 06:33 PM | Tổng hợp 2 hướng vào 1 file Markdown (chính: LAN; phát triển: VPS). | Viết tài liệu hướng dẫn kết nối LAN và mục hướng phát triển VPS. | Nhóm duyệt phân tách phạm vi đồ án. |
| 30/11/2026 06:43 PM | Đọc và phân tích repo `chadyi/StudyOnTV` xem ứng dụng được gì. | So sánh hai dự án, phát hiện lỗ hổng trẻ tắt biểu tượng liên tục làm agent ngừng kiểm soát. | Nhóm yêu cầu không chép mã và ghi lại kịch bản để thử trên Windows thật. |
| 30/11/2026 06:49 PM | Viết rõ kịch bản lỗi tắt biểu tượng thành file Markdown để test trên Windows. | Lập kế hoạch thử việc tắt biểu tượng khay hệ thống trên Windows. | Nhóm chạy thử thực tế ngày 29/12: 3 lần đầu mở lại, sau đó tạm ngưng và báo đỏ phụ huynh. |

## 2.3. Phiên 3: Làm lại giao diện (13/12/2026)

Mô hình sử dụng: **Opus 5.5, Sonnet 5.5**.

***Bảng 4.*** *Nhật ký Phiên 3 với Claude Code*

| **Thời gian** | **Yêu cầu của nhóm (Prompt)** | **Đầu ra của Claude Code** | **Human Review / Kiểm chứng** |
| --- | --- | --- | --- |
| 13/12/2026 08:26 PM | Thiết kế lại website theo phong cách hiện đại (phông chữ, bảng màu, khoảng cách, thanh điều hướng). | Thiết kế lại trang đăng nhập, danh sách con, trang từng bé và màn hình trẻ. | Nhóm xem xong và yêu cầu làm lại theo trang tham khảo khác. |
| 13/12/2026 08:53 PM | Tham khảo UI/UX của `jellykit.site` để dựng lại phù hợp với đồ án. | Làm lại giao diện theo phong cách trang tham khảo, giữ nguyên tính năng. | Nhóm phát hiện thanh giờ hoạt động chưa ổn. |
| 13/12/2026 09:04 PM | Sửa phần thanh giờ hoạt động nhìn giống AI. | Thay 48 cột bằng một dải thời gian 24 giờ có ghi giờ trên từng khối. | Nhóm kiểm tra lại hiển thị dải 24 giờ. |
| 13/12/2026 09:16 PM | Chỉnh lại câu từ trên website để bớt giọng văn AI (`AI SLOP`). | Viết lại câu chữ trên trang phụ huynh và màn hình của trẻ, thống nhất cách xưng hô. | Nhóm duyệt lại toàn bộ nội dung giao diện. |

## 2.4. Phiên 4: Sửa lỗi, chạy trên Windows thật, đo đạc và tài liệu (24/12 – 29/12/2026)

Mô hình sử dụng: **Opus 5.6**.

***Bảng 5.*** *Nhật ký Phiên 4 với Claude Code*

| **Thời gian** | **Yêu cầu của nhóm (Prompt)** | **Đầu ra của Claude Code** | **Human Review / Kiểm chứng** |
| --- | --- | --- | --- |
| 24/12/2026 10:51 PM | Kiểm tra chéo toàn bộ thư mục với `QuanLyMayTinhTreEm.docx` và ảnh yêu cầu; rà soát giao diện. | Tìm thêm `11` lỗi mà `379` ca kiểm thử chưa bắt được; ghi nhận phần Windows chưa chạy thật. | Nhóm chọn sửa `6` lỗi trước rồi làm lại giao diện. |
| 24/12/2026 11:00 PM | Sửa `6` lỗi trước rồi làm lại giao diện. | Sửa `6` lỗi (gồm chính sách mặc định cho trẻ) và làm lại giao diện (`397` ca đạt). | Nhóm kiểm tra lại kết quả trước khi sửa tiếp. |
| 24/12/2026 11:35 PM | Commit vào `dev` rồi sửa `5` lỗi còn lại. | Sửa `5` lỗi còn lại (hạn mức tính theo bé thay vì theo máy; `414` ca đạt). | Nhóm chuẩn bị chạy thử thực tế trên Windows. |
| 24/12/2026 11:46 PM | Lập checklist Excel chi tiết để hoàn thành đồ án. | Tạo file Excel liệt kê đủ bước cài đặt, thử Windows, đo số liệu và tài liệu. | Nhóm dùng checklist để điều phối buổi test. |
| 25/12/2026 12:35 AM | Sửa mục M1.1 rồi commit vào `dev`. | Sửa thứ tự lọc DNS ở M1.1 cho khớp mã: bước chặn đứng trước SafeSearch (`517a55f`). | Nhóm rà soát khớp giữa tài liệu mạng và mã nguồn. |
| 25/12/2026 11:10 AM | Hỏi vì sao chờ 1 phút chưa thấy biểu tượng OGK xuất hiện. | Kiểm tra log máy chủ thấy thiết bị đã ghép đôi nhưng chưa gửi heartbeat, nghi service Windows chưa chạy. | Nhóm phát hiện khi cài trên laptop thật (kiểm thử trên Mac không bắt được). |
| 25/12/2026 12:13 PM | Sửa lỗi Teredo rồi đóng gói lại `ogk-src`. | Tìm nguyên nhân card ảo Teredo chỉ có IPv6 nên không giữ DNS `127.0.0.1`; sửa chỉ quản lý card có IPv4 (`417` ca đạt). | Nhóm kiểm tra lại trên môi trường Windows. |
| 25/12/2026 02:11 PM | Hỏi vì sao máy Windows gỡ rồi vẫn không nối Wi-Fi được. | Giải thích OGK đổi DNS sang `127.0.0.1` và đưa lệnh kiểm tra, trả DNS về tự động. | Nhóm phát hiện khi gỡ thử ngày 25/12 (ngày 29/12 không lặp lại). |
| 25/12/2026 09:09 PM | Dựng video demo từ `src_video` (lồng tiếng Hải Đăng, phụ đề, cắt ảnh cho báo cáo). | Cắt ghép video `5` phút `24` giây, lồng tiếng `VieNeu-TTS`, phụ đề và đoạn kết. | Nhóm tự quay toàn bộ cảnh máy thật; bản này sau đó được thay bằng video ngày 29/12. |
| 25/12/2026 11:15 PM – 11:38 PM | Chèn `9` ảnh vào báo cáo; sửa `README`, `AI_USAGE` và lỗi giữ luật cũ khi ghép đôi lại. | Chèn ảnh, đánh lại số hình/mục lục; sửa lỗi trùng số phiên bản luật khi ghép đôi lại (`420` ca đạt). | Nhóm kiểm tra lại bộ 60 tên miền sau khi sửa. |
| 26/12/2026 09:04 AM | Làm lại trang đăng nhập với con cú chuyển động theo giờ và ngủ khi bật nền tối. | Thiết kế lại trang đăng nhập có con cú theo giờ trong ngày và trạng thái ngủ. | Nhóm duyệt hiệu ứng giao diện đăng nhập. |
| 27/12/2026 07:53 AM | Điền số liệu, thông tin nhóm (`25CTT1`, `25120053`, `25120027`, `25120072`) vào báo cáo; phần thiếu tạm mô phỏng. | Điền CPU/RAM/DNS từ số đo Windows; phần còn lại chạy giả lập trên Mac và ghi rõ `"mô phỏng"`. | Ngày 29/12 nhóm đo thật lại trên Windows để thay thế. |
| 28/12/2026 09:38 PM – 10:15 PM | Dọn `docs/`, viết lại bằng `humanizer`, liệt kê tệp thừa trên git. | Đề nghị giữ `7/12` tệp `.md`; rút gọn `4` tệp `docs/` khoảng `39%` giữ nguyên số liệu; liệt kê `52/310` tệp thừa trên repo. | Nhóm duyệt danh sách tệp cần giữ và yêu cầu xóa tệp thừa khỏi git. |
| 29/12/2026 12:11 AM – 12:16 AM | Dùng `tcpdump` thay Wireshark theo yêu cầu giảng viên, chèn ảnh vào báo cáo. | Xác nhận đề cho phép `tcpdump`, viết script bắt gói, chèn ảnh và bảng gói tin; giữ nhãn `"mô phỏng"` cho phần chạy trên Mac. | Nhóm tự chạy `tcpdump` trên Mac, chụp ảnh và đo lại trên Windows trong ngày 29/12. |
| 29/12/2026 12:29 AM – 12:43 AM | Kiểm tra đủ yêu cầu F1–F5; bỏ `session.ip`; phát triển thêm thưởng giờ nhiệm vụ và nhắc nghỉ mắt 20-20-20. | Xác nhận đủ F1–F5; bỏ `session.ip` không dùng; chia 3 subagent cài đặt 2 tính năng mới ở server, agent, dashboard. | Nhóm chạy thử trực tiếp cả hai tính năng trên laptop Windows ngày 29/12. |
| 29/12/2026 09:10 AM – 12:19 PM | Sửa lỗi Wi-Fi nối chậm, sai số giây ngoài khung giờ, lỗi Python 3.11/3.12 (`asyncio.Runner`), thử đổi tên `Steam` → `MathTest`, sửa lặp dòng `Cài lại DNS`. | Sửa lỗi khởi động `OGKAgent` tương thích Python 3.11/3.12 (`466` ca đạt); hướng dẫn thử `MathTest.exe` (SHA-256); phân tích `netsh` tìm ra Windows nhận lại DNS IPv6 và vá giữ `::1`. | Nhóm tự chạy `MathTest.exe` (vẫn bị đóng), tự chạy `netsh` trên Windows gửi log cho AI. |
| 29/12/2026 01:02 PM – 02:07 PM | Gửi số liệu mục 46 (`16,4–19,3s`) và ảnh lỗi Bước 54 khi gỡ bằng mật khẩu. | Tính p50 `17,3s` (đính chính dự đoán cũ 5–10s là sai); xác nhận gỡ bằng mật khẩu mới xong một nửa. | Nhóm trực tiếp đo và phát hiện lỗi gỡ cài đặt trên Windows thật. |
| 29/12/2026 04:26 PM – 07:02 PM | Dựng lại video từ `src_video` (gồm 3 clip khóa máy `179...`), viết gọn báo cáo dưới 30 trang bằng `humanizer`, push `dev` và `main`. | Dựng video `6` phút `58` giây; cập nhật số đo từ clip (khóa từ xa `4,3s`, ngoài khung giờ `5,7s`); gộp nhánh và thêm 2 kiểm thử (`471` ca đạt). | Nhóm quay toàn bộ clip trên laptop Windows; phần gỡ cài đặt tiếp tục được kiểm chứng và sửa dứt điểm ở Antigravity. |

# 3. Nhật ký làm việc với Google Antigravity (25/12 – 29/12/2026)

Mô hình sử dụng: **Gemini Hydrogen Medium** (`3` phiên, tổng `87` lượt tương tác của nhóm).

## 3.1. Phiên 1: Kiểm tra tài liệu, cài đặt Windows và phát hiện lỗi service (25/12/2026)

***Bảng 6.*** *Nhật ký Phiên 1 với Google Antigravity (`22` lượt)*

| **Thời gian** | **Yêu cầu của nhóm (Prompt)** | **Đầu ra của Antigravity** | **Human Review / Kiểm chứng** |
| --- | --- | --- | --- |
| 25/12/2026 10:32 AM | Đọc `Checklist_hoan_thanh_do_an.xlsx`, `BaoCao.docx`, `QuanLyMayTinhTreEm.docx`; trích chi tiết Sheet `1 Cài đặt`, `2 Thử Windows` và lệnh PowerShell. | Trích xuất cấu hình tham số (`10.10.3.85`, SPKI) và toàn bộ lệnh PowerShell phần B–C và Sheet 2. | Nhóm rà soát checklist và bắt đầu cài đặt trên máy Windows thật. |
| 25/12/2026 10:37 AM – 10:42 AM | Báo lỗi `winget` không có trên máy, `py -3` trỏ về `miniconda3`; gửi `netstat -ano` cổng `53`. | Hướng dẫn tải bộ cài chính thức Python `3.12.8` amd64 (`InstallAllUsers=1 PrependPath=1`); xác nhận cổng `53` trống (chỉ có `5353/5355` mDNS/LLMNR và `TIME_WAIT`). | Nhóm tự chạy PowerShell Admin, kiểm tra `py -3` và `py -3.12` đều trỏ về `C:\Program Files\Python312\python.exe`. |
| 25/12/2026 10:44 AM – 10:52 AM | Hỏi đổi đường dẫn `ogk-src` sang `D:\ogk-src` và thay mã ghép đôi `VSQP-QXRS`. | Xác nhận đổi ổ `D:` hợp lệ (lưu ý quyền đọc cho `be_an`) và xuất lại bộ lệnh từ B7–E1 với `D:\ogk-src` và mã `VSQP-QXRS`. | Nhóm chủ động đặt mã nguồn ở `D:\ogk-src` và thực hiện cài đặt. |
| 25/12/2026 11:04 AM – 11:23 AM | Hỏi vị trí làm C4–C5; báo đã đăng nhập `be_an` nhưng không thấy biểu tượng OGK; gửi ảnh `Get-Service OGKAgent` và traceback Event Log. | Hướng dẫn kiểm tra Settings khay hệ thống và Event Log; chẩn đoán từ traceback lỗi `signal.set_wakeup_fd` trong `win_service.py:75` do `ProactorEventLoop` chạy trên worker thread; hướng dẫn vá `SelectorEventLoop` và kiểm tra `OGKAgent`, `nslookup`, `OGK-Block-DNS-UDP-IPv4`. | Nhóm phát hiện `OGKAgent` ở trạng thái `Stopped`, trích xuất Event Log cho AI, áp dụng bản vá và xác nhận DNS `127.0.0.1` + firewall hoạt động. |

## 3.2. Phiên 2: Khởi động lại quy trình, vá win_service.py và đo số liệu (25/12 – 27/12/2026)

***Bảng 7.*** *Nhật ký Phiên 2 với Google Antigravity (`28` lượt)*

| **Thời gian** | **Yêu cầu của nhóm (Prompt)** | **Đầu ra của Antigravity** | **Human Review / Kiểm chứng** |
| --- | --- | --- | --- |
| 25/12/2026 02:38 PM – 02:43 PM | Bắt đầu lại từ đầu theo checklist; kiểm tra và sửa `agent/service/win_service.py`; hướng dẫn chạy lại. | Sửa `OGKService.SvcDoRun()` trong `d:\ogk-src\agent\service\win_service.py` dùng `loop_factory=asyncio.SelectorEventLoop`, chạy `py_compile` + import thử `OGKAgent`, hướng dẫn chạy lại bước C2. | Nhóm phát hiện Python Windows chung chưa cài `pytest` và chạy lại quy trình cài đặt thực tế. |
| 25/12/2026 02:48 PM – 04:23 PM | Đối chiếu `Checklist_hoan_thanh_do_an1.xlsx` theo IP mới `172.18.209.138`; xuất file `.md` hướng dẫn tổng quát; dọn tiến trình cũ, xử lý lỗi tiếng Việt PowerShell, `Checkpoint-Computer`. | Tạo hướng dẫn `.md` trọn bộ từ đầu đến cuối; hướng dẫn gỡ sạch bản cũ để bắt đầu lại từ đầu và giải thích nguyên nhân lỗi hiển thị/encoding PowerShell. | Nhóm tự chạy lệnh kiểm tra `OGKAgent` và các điều kiện tiên quyết trên máy Windows. |
| 25/12/2026 05:07 PM – 05:32 PM | Tổng hợp lệnh chạy cho Admin và tài khoản `be_an`; tách riêng lệnh đo số liệu lưu ở chỗ `be_an` mở được; báo lệnh `p2` chạy lâu. | Tách riêng file `.md` chứa bộ lệnh đo cho `be_an` và giải thích hành vi thực thi của lệnh đo. | Nhóm tự đăng nhập `be_an` chạy trực tiếp các phép đo trên máy thật. |
| 25/12/2026 – 27/12/2026 | Ghi dữ liệu đã đo vào báo cáo, chỉ ra số liệu thiếu; cài skill `blader/humanizer`; tạo `BaoCao.md` có bìa, đánh số chân trang, rà văn phong và xuất PDF. | Tổng hợp số đo vào báo cáo; cài skill `humanizer`, dựng `BaoCao.md` đồng bộ cấu trúc `BaoCao.docx`, loại bỏ câu mang văn phong AI và xuất tệp PDF. | Nhóm rà soát nội dung báo cáo và đối chiếu với số liệu đo thực tế. |

## 3.3. Phiên 3: Triển khai Windows, sửa lỗi gỡ cài đặt, mở PR và hoàn thiện báo cáo (29/12/2026)

***Bảng 8.*** *Nhật ký Phiên 3 với Google Antigravity (`37` lượt)*

| **Thời gian** | **Yêu cầu của nhóm (Prompt)** | **Đầu ra của Antigravity** | **Human Review / Kiểm chứng** |
| --- | --- | --- | --- |
| 29/12/2026 10:16 AM – 10:47 AM | Thực hiện Phần B & soạn lệnh Phần C theo `OGK_quay_lai_tren_Windows.xlsx` với nguồn `D:\ogk-src2\ogk-src`; xử lý lỗi khóa tệp `hosts`, lỗi hiển thị tiếng Việt PowerShell và xóa Phần C để làm lại. | Kiểm tra gói mới (`SCHEDULE_SEC = 10`), vá `win_service.py` trong `ogk-src2`, soạn lệnh Phần B–C trỏ `D:\ogk-src2\ogk-src`, hướng dẫn ghi `hosts` qua `.NET WriteAllLines` / Notepad Admin và đổi font Console sang Consolas / Windows Terminal. | Nhóm giữ đường dẫn `D:\ogk-src2\ogk-src`, phân biệt lỗi hiển thị font (copy ra ngoài bình thường), chạy `install.ps1` thành công và chủ động dọn làm lại Phần C. |
| 29/12/2026 01:44 PM – 02:28 PM | Gỡ lỗi Bước 53 (bấm gỡ bằng mật khẩu phụ huynh không tắt chấm xanh mà hiện *"Đang kết nối lại OGK"*, Bước 54 vẫn còn `OGKAgent` `Stopped` và 2 thư mục `True`). | Qua `ogk-uninstall.log`, Event Log và chạy thử tái hiện `t.ps1` trong sandbox, phát hiện `DETACHED_PROCESS` làm `powershell.exe` 5.1 thoát mã `0` không chạy `-File uninstall.ps1`; đổi sang `CREATE_NO_WINDOW` + log `ogk-uninstall-svc.log` (`win_service.py`), thêm `on_exit` tự thoát tray sau `3s` (`overlay.py`, `main.py`), và thêm `Stop-Process -Force` + thử lại 5 lần ở Bước 2 & 5 + `ogk-uninstall-steps.log` (`uninstall.ps1`). | Nhóm cài lại và test Bước 53–54 nhiều vòng trên `be_an`, gửi đầy đủ log, Event Log và ảnh chụp giúp khoanh vùng đúng nguyên nhân gốc. |
| 29/12/2026 01:46 PM & 03:04 PM | Cài plugin GitHub, đối chiếu `D:\ogk-src2\ogk-src` với nhánh `main` của `networking_project` và mở PR cho các phần đã sửa. | Đối chiếu bỏ qua CRLF/LF (phát hiện 5 tệp mới và 31 tệp khác nội dung); mở **PR #3** (đã merge) cho `win_service.py` và **PR #4** (`fix/parent-uninstall-cleanup`) tách riêng 4 tệp sửa lỗi gỡ cài đặt. | Nhóm cài plugin GitHub, xác thực tài khoản và yêu cầu rà soát diff sạch trước khi mở PR. |
| 29/12/2026 06:10 PM – 07:25 PM | Cài global skill `microsoft/markitdown`, chuyển `BaoCao.docx` sang `BaoCao.md`, đối chiếu nội dung, chạy `/humanizer`, hướng dẫn đồng bộ Header/Footer Word và kiểm tra `BaoCao_7_23pm.pdf`. | Tạo global skill `markitdown` + `.venv` (`0.1.10`); xuất `BaoCao.md` (`65,663` bytes); xác nhận `593/593` đoạn nội dung chính (>15 ký tự) khớp 100%; đề xuất `15` điểm sửa văn phong + `15` chỗ ghi *"mô phỏng / chưa thử"*; hướng dẫn `Link to Previous` trong Word; rà soát đủ `29` trang `BaoCao_7_23pm.pdf` (chỉ ra lỗi ký tự `VieNeuTTS` và 7 chỗ chưa cập nhật hết). | Nhóm tự sửa văn phong, đồng bộ Header/Footer, cập nhật Mục lục/Danh mục trong `BaoCao.docx`, xuất `BaoCao_7_23pm.pdf` và yêu cầu loại bỏ các ghi chú chưa chạy thử sau khi đã kiểm chứng đủ trên Windows. |

# 4. Tổng hợp mức độ sử dụng AI và kiểm chứng của nhóm

***Bảng 9.*** *Tổng hợp vai trò của AI và phần kiểm chứng của nhóm theo từng hạng mục*

| **Hạng mục** | **Công cụ AI** | **AI thực hiện** | **Nhóm tự thực hiện và kiểm chứng** |
| --- | --- | --- | --- |
| **Kiến trúc và đặc tả** | Claude Code | Phân tích đề bài, gợi ý phương án và soạn đặc tả. | Trả lời hỏi đáp, chọn 10 quyết định `D1–D10`, loại bỏ hướng VPS khỏi phạm vi chính, đối chiếu đề bài. |
| **Máy chủ, lõi agent, giao diện** | Claude Code | Sinh mã nguồn FastAPI, `ogk_core`, `ogk_win`, `service`, `tray`, Next.js; viết `471` ca kiểm thử. | Chạy thử dashboard, phát hiện lỗi UI/UX (`AI SLOP`, thanh giờ, trang đăng nhập), đề xuất tính năng nhiệm vụ & nghỉ mắt, quyết định bỏ `session.ip`. |
| **Triển khai & gỡ lỗi trên Windows thật** | Google Antigravity, Claude Code | Chẩn đoán Event Log, vá `win_service.py` (`SelectorEventLoop`, `CREATE_NO_WINDOW`), `tray` (`on_exit`), `uninstall.ps1`; mở PR #3 và PR #4. | Cài đặt trên laptop Windows 11 thật, tự chạy toàn bộ kịch bản kiểm thử (`be_an`, `be_hai`, `MathTest.exe`, `netsh`, `tcpdump`), cung cấp log và ảnh chụp xác minh. |
| **Báo cáo và video demo** | Claude Code, Google Antigravity, VieNeu-TTS | Dựng khung báo cáo, cắt ghép video, phụ đề, lồng tiếng; cài `markitdown` & `humanizer` để đối chiếu và rà văn phong. | Quay toàn bộ clip và chụp ảnh thực tế trên Windows/Mac, biên tập nội dung cuối trong `BaoCao.docx`, đồng bộ Header/Footer, Mục lục |
