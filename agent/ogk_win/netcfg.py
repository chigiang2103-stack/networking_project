"""Đọc/đặt DNS của các card mạng bằng netsh (IPv4 + IPv6)."""
import ipaddress
import logging
import subprocess
import sys

from ogk_win import run

if sys.platform == "win32":
    import psutil
    import winreg

log = logging.getLogger(__name__)

FAMILIES = ("ipv4", "ipv6")
OWN_V6 = "::1"  # đi kèm 127.0.0.1 khi OGK chiếm DNS
_NET_CLASS = r"SYSTEM\CurrentControlSet\Control\Network\{4D36E972-E325-11CE-BFC1-08002BE10318}"
_TCPIP_IFACES = {"ipv4": r"SYSTEM\CurrentControlSet\Services\Tcpip\Parameters\Interfaces",
                 "ipv6": r"SYSTEM\CurrentControlSet\Services\Tcpip6\Parameters\Interfaces"}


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


def build_set_dns_argv(iface: str, servers: list[str], family: str,
                       was_dhcp: bool = False) -> list[list[str]]:
    """argv netsh đặt DNS tĩnh cho một họ địa chỉ (ipv4|ipv6).

    `was_dhcp`: trước khi OGK chiếm DNS, card lấy DNS họ này từ DHCP. Khi đó khôi phục
    (`servers` không có loopback) trả về DHCP thay vì đóng cứng IP cũ.

    Họ không có máy chủ nào trong `servers`:
    - `servers` chỉ gồm loopback (OGK chiếm DNS) → ::1, proxy cũng nghe ở đó. Đặt rỗng không đủ:
      Windows vẫn dùng DNS IPv6 mà mạng tự cấp (DHCPv6/RA), đi vòng qua proxy;
    - còn lại (khôi phục, hoặc [] ) → DHCP."""
    version = 4 if family == "ipv4" else 6
    ips = [ip for s in servers if (ip := _ip(s))]
    mine = [s for s in servers if (ip := _ip(s)) and ip.version == version]
    base = ["netsh", "interface", family]
    name = f"name={iface}"
    if was_dhcp and ips and not any(ip.is_loopback for ip in ips):
        return [base + ["set", "dnsservers", name, "source=dhcp"]]
    if not mine:
        if ips and all(ip.is_loopback for ip in ips):
            mine = [OWN_V6]
        else:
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
        # Phải có IPv4: đường hầm chỉ IPv6 (Teredo, 6to4) không giữ được 127.0.0.1, watchdog sẽ báo nhầm mãi.
        if st.isup and any(ip.version == 4 and not ip.is_loopback for ip in ips):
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
                # fec0:0:0:ffff::1..3 là địa chỉ giữ chỗ Windows hiện khi chưa có DNS IPv6; ::1 là của OGK.
                result[name] += [s for s in servers if s != OWN_V6 and not _is_placeholder(s)]
    return result


def set_dns(iface: str, servers: list[str], dhcp_families=()) -> None:
    for family in FAMILIES:
        try:
            for argv in build_set_dns_argv(iface, servers, family, family in dhcp_families):
                run(argv)
        except subprocess.CalledProcessError:
            if family == "ipv4":
                raise
            # Card tắt IPv6 → netsh ipv6 báo lỗi; không được làm hỏng việc đặt DNS IPv4.
            log.warning("netsh ipv6 dnsservers failed for %s", iface, exc_info=True)


def dhcp_sources(ifaces, guid_of: dict[str, str], nameserver) -> dict[str, list[str]]:
    """{họ: [card lấy DNS từ DHCP]}. Giá trị registry NameServer rỗng = DHCP (không phụ thuộc ngôn ngữ)."""
    out: dict[str, list[str]] = {f: [] for f in FAMILIES}
    for name in ifaces:
        guid = guid_of.get(name)
        if guid is None:
            continue
        for family in FAMILIES:
            if not nameserver(family, guid).strip():
                out[family].append(name)
    return out


def _iface_guids() -> dict[str, str]:
    out = {}
    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, _NET_CLASS) as k:
        for i in range(winreg.QueryInfoKey(k)[0]):
            guid = winreg.EnumKey(k, i)
            try:
                with winreg.OpenKey(k, guid + r"\Connection") as c:
                    out[winreg.QueryValueEx(c, "Name")[0]] = guid
            except OSError:
                continue
    return out


def _nameserver(family: str, guid: str) -> str:
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, _TCPIP_IFACES[family] + "\\" + guid) as k:
            return winreg.QueryValueEx(k, "NameServer")[0] or ""
    except OSError:
        return ""


def read_dhcp_sources(ifaces) -> dict[str, list[str]]:
    return dhcp_sources(ifaces, _iface_guids(), _nameserver)


def flush_dns_cache() -> None:
    run(["ipconfig", "/flushdns"])
