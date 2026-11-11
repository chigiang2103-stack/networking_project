"""Đo độ trễ lệnh khẩn add_minutes (1 phút) từ lúc gửi đến lúc thiết bị xác nhận (giây).

Giới hạn: API phụ huynh hiện không trả acked_at (chỉ POST /api/devices/{id}/commands -> {id, delivered}),
nên script đo đến lúc phản hồi có delivered: true (lệnh đã đẩy được qua WebSocket) và, nếu không có
WebSocket, báo lỗi vì khi đó lệnh chờ heartbeat và không đo được từ phía phụ huynh. Đây là cận dưới
của độ trễ đến thiết bị; độ trễ đến lúc thực thi cần xem log agent.
Lưu ý: mỗi mẫu cộng 1 phút vào quota của trẻ; chạy trên máy thử.
Mật khẩu: OGK_PARENT_PASSWORD hoặc hỏi tại dòng lệnh.
"""
import argparse
import os
import sys
import time

sys.path.insert(0, os.path.dirname(__file__))
import stats  # noqa: E402
from _parent import ParentSession  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--base-url", default="https://ogk.lab")
    ap.add_argument("--ca", default="certs/ca.pem")
    ap.add_argument("--email", required=True)
    ap.add_argument("--device-id", type=int, required=True)
    ap.add_argument("--samples", type=int, default=30)
    ap.add_argument("--out", default="command_latency.csv")
    a = ap.parse_args()
    s = ParentSession(a.base_url, a.ca, a.email)
    rows = []
    for i in range(a.samples):
        t0 = time.perf_counter()
        r = s.http.post(f"/api/devices/{a.device_id}/commands", json={"type": "add_minutes", "minutes": 1})
        r.raise_for_status()
        dt = time.perf_counter() - t0
        if not r.json().get("delivered"):
            sys.exit("lệnh không đẩy được qua WebSocket (delivered=false); kiểm tra agent đang chạy và kết nối")
        rows.append((i, r.json()["id"], dt))
        time.sleep(0.5)
    stats.write_csv(a.out, ["sample", "command_id", "seconds"], rows)
    stats.print_table("Độ trễ gửi lệnh đến thiết bị (delivered)", "giây", [r[2] for r in rows])


if __name__ == "__main__":
    main()
