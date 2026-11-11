"""Đọc/đặt DNS của các card mạng bằng netsh (IPv4 + IPv6)."""
import ipaddress
import sys

from ogk_win import run

if sys.platform == "win32":
    import psutil

FAMILIES = ("ipv4", "ipv6")


def _ip(token: str):
    try:
        return ipaddress.ip_address(token.split("%", 1)[0])
    except ValueError:
        return None


def parse_show_dns(output: str) -> dict[str, list[str]]:
    """Phân tích `netsh interface ipv4|ipv6 show dnsservers`.

    Không dựa vào chữ tiếng Anh (netsh có thể được bản địa hóa): dòng không thụt lề
    chứa tên card trong ngoặc kép mở một card mới; mọi token là địa chỉ IP trong
    các dòng sau thuộc về card đó."""
    result: dict[str, list[str]] = {}
    current = None
    for line in output.splitlines():
        if line and not line[0].isspace() and line.count('"') >= 2:
            current = line.split('"')[1]
            result[current] = []
        elif current is not None:
            result[current] += [t for t in line.split() if _ip(t)]
    return result


def build_set_dns_argv(iface: str, servers: list[str], family: str) -> list[list[str]]:
    """argv netsh đặt DNS tĩnh cho một họ địa chỉ (ipv4|ipv6).

    Họ không có máy chủ nào trong `servers`:
    - `servers` chỉ gồm loopback (OGK chiếm DNS) → tĩnh, không máy chủ: không để DNS
      IPv6 từ DHCP/RA đi vòng qua proxy (proxy chỉ nghe 127.0.0.1);
    - còn lại (khôi phục, hoặc [] ) → DHCP."""
    version = 4 if family == "ipv4" else 6
    ips = [ip for s in servers if (ip := _ip(s))]
    mine = [s for s in servers if (ip := _ip(s)) and ip.version == version]
    base = ["netsh", "interface", family]
    name = f"name={iface}"
    if not mine:
        if ips and all(ip.is_loopback for ip in ips):
            return [base + ["set", "dnsservers", name, "source=static", "address=none", "validate=no"]]
        return [base + ["set", "dnsservers", name, "source=dhcp"]]
    cmds = [base + ["set", "dnsservers", name, "source=static", f"address={mine[0]}",
                    "register=primary", "validate=no"]]
    for i, s in enumerate(mine[1:], start=2):
        cmds.append(base + ["add", "dnsservers", name, f"address={s}", f"index={i}", "validate=no"])
    return cmds


def _connected_ifaces() -> set[str]:
    stats = psutil.net_if_stats()
    addrs = psutil.net_if_addrs()
    up = set()
    for name, st in stats.items():
        ips = [_ip(a.address) for a in addrs.get(name, [])]
        ips = [ip for ip in ips if ip]
        if st.isup and ips and not all(ip.is_loopback for ip in ips):
            up.add(name)
    return up


def _is_placeholder(server: str) -> bool:
    ip = _ip(server)
    return ip.version == 6 and ip.is_site_local


def get_dns() -> dict[str, list[str]]:
    up = _connected_ifaces()
    result: dict[str, list[str]] = {name: [] for name in up}
    for family in FAMILIES:
        for name, servers in parse_show_dns(run(["netsh", "interface", family, "show", "dnsservers"])).items():
            if name in up:
                # fec0:0:0:ffff::1..3 là địa chỉ giữ chỗ Windows hiện khi chưa có DNS IPv6.
                result[name] += [s for s in servers if not _is_placeholder(s)]
    return result


def set_dns(iface: str, servers: list[str]) -> None:
    for family in FAMILIES:
        for argv in build_set_dns_argv(iface, servers, family):
            run(argv)


def flush_dns_cache() -> None:
    run(["ipconfig", "/flushdns"])
