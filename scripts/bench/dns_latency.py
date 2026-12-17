"""Đo thời gian phân giải DNS (ms) qua một máy chủ DNS cho trước.

Chạy hai lần để so sánh: có agent (--server 127.0.0.1) và không có agent (--server <DNS gốc>).
Mỗi mẫu là một truy vấn UDP loại A tới một tên miền lấy vòng tròn từ file CSV (cột 'domain').
Truy vấn không có phản hồi trong --timeout giây được ghi là lỗi, không tính vào thống kê.
"""
import argparse
import csv
import os
import socket
import sys
import time

sys.path.insert(0, os.path.dirname(__file__))
import stats  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--server", default="127.0.0.1", help="địa chỉ máy chủ DNS")
    ap.add_argument("--port", type=int, default=53)
    ap.add_argument("--domains", default="data/testset_domains.csv", help="CSV có cột 'domain'")
    ap.add_argument("--samples", type=int, default=200, help="số mẫu (mặc định 200, tối thiểu nên >= 30)")
    ap.add_argument("--timeout", type=float, default=3.0)
    ap.add_argument("--out", default="dns_latency.csv")
    a = ap.parse_args()
    from dnslib import DNSRecord
    with open(a.domains, encoding="utf-8", newline="") as f:
        names = [r["domain"] for r in csv.DictReader(f)]
    if not names:
        sys.exit("file tên miền rỗng")
    rows, errors = [], 0
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.settimeout(a.timeout)
    for i in range(a.samples):
        name = names[i % len(names)]
        q = DNSRecord.question(name).pack()
        t0 = time.perf_counter()
        try:
            s.sendto(q, (a.server, a.port))
            s.recvfrom(4096)
        except OSError:
            errors += 1
            continue
        rows.append((name, (time.perf_counter() - t0) * 1000))
    if not rows:
        sys.exit("không có phản hồi nào; kiểm tra --server/--port")
    stats.write_csv(a.out, ["domain", "ms"], rows)
    stats.print_table(f"Độ trễ DNS qua {a.server}:{a.port}", "ms", [r[1] for r in rows])
    print(f"lỗi/quá hạn: {errors}; ghi {a.out}")


if __name__ == "__main__":
    main()
