"""Lấy mẫu CPU% và RSS (MB) của tiến trình service agent theo thời gian."""
import argparse
import os
import sys
import time

sys.path.insert(0, os.path.dirname(__file__))
import stats  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--pid", type=int, required=True, help="PID của tiến trình service agent")
    ap.add_argument("--seconds", type=float, default=300, help="tổng thời gian đo")
    ap.add_argument("--interval", type=float, default=1.0, help="khoảng giữa hai mẫu (giây)")
    ap.add_argument("--out", default="agent_resources.csv")
    a = ap.parse_args()
    try:
        import psutil
    except ImportError:
        sys.exit("thiếu thư viện psutil: pip install -r agent/requirements.txt")
    p = psutil.Process(a.pid)
    p.cpu_percent(None)
    rows, end = [], time.monotonic() + a.seconds
    while time.monotonic() < end:
        time.sleep(a.interval)
        rows.append((round(time.time(), 2), p.cpu_percent(None), p.memory_info().rss / 1048576))
    if len(rows) < 30:
        print(f"cảnh báo: chỉ có {len(rows)} mẫu (< 30)")
    stats.write_csv(a.out, ["unix_time", "cpu_percent", "rss_mb"], rows)
    stats.print_table(f"CPU của PID {a.pid}", "%", [r[1] for r in rows])
    stats.print_table(f"RSS của PID {a.pid}", "MB", [r[2] for r in rows])
    print(f"ghi {a.out}")


if __name__ == "__main__":
    main()
