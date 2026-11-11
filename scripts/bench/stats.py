"""Thống kê mô tả cho các phép đo (stdlib)."""


def percentile(values, p):
    """Phân vị p (0..100), nội suy tuyến tính giữa hai mẫu kề nhau."""
    if not values:
        raise ValueError("danh sách rỗng")
    v = sorted(values)
    k = (len(v) - 1) * p / 100
    lo = int(k)
    hi = min(lo + 1, len(v) - 1)
    return v[lo] + (v[hi] - v[lo]) * (k - lo)


def summary(values) -> dict:
    return {"n": len(values), "min": min(values), "p50": percentile(values, 50),
            "p95": percentile(values, 95), "max": max(values), "mean": sum(values) / len(values)}


def print_table(title: str, unit: str, values) -> None:
    s = summary(values)
    print(f"\n{title} ({unit})")
    print("n      min      p50      p95      max     mean")
    print(f"{s['n']:<5} {s['min']:8.2f} {s['p50']:8.2f} {s['p95']:8.2f} {s['max']:8.2f} {s['mean']:8.2f}")


def write_csv(path: str, header: list[str], rows) -> None:
    import csv
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)
