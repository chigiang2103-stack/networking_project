"""Đo độ trễ từ lúc phụ huynh lưu chính sách mới đến lúc thiết bị báo applied_version mới (giây).

Mỗi mẫu: PUT chính sách (đảo bật/tắt safesearch, giữ nguyên phần còn lại, gửi đúng base_version) rồi
thăm dò GET /api/children/{id}/devices mỗi --poll giây. Độ phân giải đo = --poll. Kết thúc khôi phục
giá trị safesearch ban đầu (mỗi lần PUT tạo thêm một phiên bản chính sách và một dòng nhật ký).
Mật khẩu: biến môi trường OGK_PARENT_PASSWORD hoặc hỏi tại dòng lệnh (không nhận qua tham số).
Lưu ý: applied_version do heartbeat cập nhật, nên kết quả gồm cả chu kỳ heartbeat (mặc định 60 giây)
nếu kênh WebSocket không hoạt động.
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
    ap.add_argument("--child-id", type=int, required=True)
    ap.add_argument("--device-id", type=int, required=True)
    ap.add_argument("--samples", type=int, default=30)
    ap.add_argument("--poll", type=float, default=0.2)
    ap.add_argument("--timeout", type=float, default=130, help="chờ tối đa mỗi mẫu (giây)")
    ap.add_argument("--out", default="policy_latency.csv")
    a = ap.parse_args()
    s = ParentSession(a.base_url, a.ca, a.email)
    url = f"/api/children/{a.child_id}/policy"
    cur = s.http.get(url).json()
    original = cur["body"]["domains"]["safesearch"]

    def put(flag: bool) -> int:
        cur = s.http.get(url).json()
        body = {k: v for k, v in cur["body"].items()
                if k in ("quota", "schedule", "apps", "domains")}
        body["domains"] = {**body["domains"], "safesearch": flag}
        r = s.http.put(url, json={**body, "base_version": cur["version"]})
        r.raise_for_status()
        return r.json()["version"]

    rows = []
    try:
        for i in range(a.samples):
            t0 = time.perf_counter()
            v = put(original if i % 2 else not original)
            while s.device(a.child_id, a.device_id)["applied_version"] != v:
                if time.perf_counter() - t0 > a.timeout:
                    sys.exit(f"mẫu {i}: thiết bị không áp dụng phiên bản {v} trong {a.timeout}s")
                time.sleep(a.poll)
            rows.append((i, v, time.perf_counter() - t0))
    finally:
        put(original)
    stats.write_csv(a.out, ["sample", "version", "seconds"], rows)
    stats.print_table("Độ trễ áp dụng chính sách", "giây", [r[2] for r in rows])


if __name__ == "__main__":
    main()
