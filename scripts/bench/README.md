# Script đo hiệu năng (M4)

Chạy từ gốc repo: `.venv/bin/python` trên macOS/Linux; trên máy trẻ dùng Python chung đã cài cho agent (`py -3`).
Mỗi script ghi một file CSV (`--out`) và in bảng tóm tắt `n, min, p50, p95, max, mean`. Mặc định >= 30 mẫu.
Xem `--help` của từng script để biết đủ tham số. Số liệu đưa vào báo cáo phải lấy từ các lần chạy thật,
không ước lượng.

Trạng thái: bốn script đo độ trễ đã được chạy thử trên macOS với server + agent tích hợp (agent dùng `FakeWinAdapter`),
chỉ để kiểm tra script chạy đúng; riêng `agent_resources.py` chưa chạy vì venv macOS chưa cài `psutil`.
Chưa có số đo nào trên VM Windows/LAN thật: nhóm cần đo lại và điền kết quả.

| Phép đo | Lệnh | Ghi chú điều kiện đo |
|---|---|---|
| Độ trễ DNS | `python scripts/bench/dns_latency.py --server 127.0.0.1 --port 53 --domains data/testset_domains.csv --samples 200 --out dns_agent.csv` | Chạy trên máy trẻ, có agent. |
| Độ trễ DNS (đối chứng) | `python scripts/bench/dns_latency.py --server <DNS gốc> --samples 200 --out dns_goc.csv` | Cùng máy, cùng giờ, DNS của card mạng trước khi cài agent (xem `nslookup` hoặc `ipconfig /all`). |
| CPU và RAM của agent | `python scripts/bench/agent_resources.py --pid <PID> --seconds 300 --interval 1 --out res_idle.csv` | PID của tiến trình service (`tasklist /fi "imagename eq pythonservice.exe"` hoặc Task Manager). Cần `psutil`. |
| Độ trễ chính sách | `set OGK_PARENT_PASSWORD=...` rồi `python scripts/bench/policy_latency.py --base-url https://ogk.lab --ca certs/ca.pem --email <email> --child-id <id> --device-id <id> --samples 30 --out policy.csv` | Agent đang chạy và online. |
| Độ trễ lệnh khẩn | `python scripts/bench/command_latency.py --email <email> --device-id <id> --samples 30 --out cmd.csv` | Cần kênh WebSocket đang kết nối; mỗi mẫu cộng 1 phút quota. |

Điều kiện "lúc rảnh" và "cao điểm" (dùng cho hai lần đo CPU/RAM và DNS):
- Rảnh: máy trẻ đăng nhập, không mở ứng dụng nặng, không tải file; đo 5 phút.
- Cao điểm: trong 5 phút đo, mở một trình duyệt với khoảng 10 tab, phát một video, đồng thời chạy
  `dns_latency.py` với `--samples 500`.
Ghi rõ cấu hình máy (CPU, RAM, Windows), kiểu mạng (LAN/Wi-Fi) và giờ đo vào báo cáo.

Giới hạn cần nêu trong báo cáo:
- `policy_latency.py` đo tới lúc `applied_version` của thiết bị đổi. Agent gửi heartbeat ngay sau khi áp chính sách
  nhận qua WebSocket nên số đo sát độ trễ thật; nếu WebSocket đang đứt, số đo sẽ theo chu kỳ heartbeat (60 giây).
- `command_latency.py` đo tới lúc server đẩy được lệnh xuống WebSocket (`delivered: true`), vì API phụ huynh
  không trả `acked_at`.

Điền kết quả vào `docs/BaoCaoKyThuatMang.md`: lấy dòng p50/p95 của bảng in ra (hoặc tính lại từ CSV), điền vào bảng
đo hiệu năng của báo cáo, và đính kèm các file CSV làm phụ lục.
