"""Luật Windows Firewall `OGK-*` (nhìn thấy được trong wf.msc, không ẩn).

Windows Firewall luôn ưu tiên luật block hơn luật allow, nên một luật
"block mọi chương trình ra cổng 53" sẽ chặn cả DNS proxy của service. Vì vậy luật
block cổng 53 áp cho MỌI địa chỉ đích TRỪ các máy chủ upstream mà proxy dùng
(và loopback): service vẫn hỏi được upstream, còn đổi DNS sang 8.8.8.8 hay
máy chủ lạ thì bị chặn. Luật allow theo `program=` chỉ có tác dụng khi chính
sách outbound mặc định là Block."""
import ipaddress

from ogk_win import run

PREFIX = "OGK-"
DOH_IPS = (
    "8.8.8.8", "8.8.4.4", "1.1.1.1", "1.0.0.1", "9.9.9.9", "149.112.112.112",
    "2001:4860:4860::8888", "2001:4860:4860::8844",
    "2606:4700:4700::1111", "2606:4700:4700::1001",
    "2620:fe::fe", "2620:fe::9",
)
DESCRIPTION = "OGK parental companion: DNS filter protection (see OGK README)"

# Không bao giờ chặn: 0.0.0.0 / :: (không phải đích thật) và loopback (DNS proxy cục bộ).
_ALWAYS_EXCLUDED = {
    4: [ipaddress.ip_network("0.0.0.0/32"), ipaddress.ip_network("127.0.0.0/8")],
    6: [ipaddress.ip_network("::/127")],
}
_ALL = {4: ipaddress.ip_network("0.0.0.0/0"), 6: ipaddress.ip_network("::/0")}


def complement_ranges(upstreams: list[str], version: int) -> list[str]:
    """Danh sách remoteip dạng netsh ("a-b" hoặc "a") phủ mọi địa chỉ của họ
    `version` trừ upstream và các địa chỉ luôn loại trừ."""
    excluded = list(_ALWAYS_EXCLUDED[version])
    for s in upstreams:
        ip = ipaddress.ip_address(s.split("%", 1)[0])
        if ip.version == version:
            excluded.append(ipaddress.ip_network(ip))
    spans = sorted((int(n[0]), int(n[-1])) for n in excluded)
    cls = ipaddress.IPv4Address if version == 4 else ipaddress.IPv6Address
    out, start = [], int(_ALL[version][0])
    for lo, hi in spans:
        if lo > start:
            a, b = cls(start), cls(lo - 1)
            out.append(str(a) if a == b else f"{a}-{b}")
        start = max(start, hi + 1)
    last = int(_ALL[version][-1])
    if start <= last:
        a, b = cls(start), cls(last)
        out.append(str(a) if a == b else f"{a}-{b}")
    return out


def _rule(name: str, action: str, protocol: str, port: int, extra: list[str]) -> list[str]:
    return ["netsh", "advfirewall", "firewall", "add", "rule", f"name={PREFIX}{name}",
            "dir=out", f"action={action}", f"protocol={protocol}", f"remoteport={port}",
            "profile=any", "enable=yes", *extra, f"description={DESCRIPTION}"]


def build_firewall_rules(service_exe: str, upstreams: list[str]) -> list[list[str]]:
    rules = []
    for proto in ("UDP", "TCP"):
        rules.append(_rule(f"Allow-DNS-Service-{proto}", "allow", proto, 53, [f"program={service_exe}"]))
    if upstreams:
        for proto in ("UDP", "TCP"):
            for v in (4, 6):
                rules.append(_rule(f"Block-DNS-{proto}-IPv{v}", "block", proto, 53,
                                   [f"remoteip={','.join(complement_ranges(upstreams, v))}"]))
    for proto in ("TCP", "UDP"):  # DoT (TCP) và DNS-over-QUIC (UDP) dùng cổng 853
        rules.append(_rule(f"Block-DoT-{proto}", "block", proto, 853, []))
    for v in (4, 6):
        ips = [s for s in DOH_IPS if ipaddress.ip_address(s).version == v]
        rules.append(_rule(f"Block-DoH-IPv{v}", "block", "TCP", 443, [f"remoteip={','.join(ips)}"]))
    return rules


def rule_names(rules: list[list[str]]) -> list[str]:
    return [a.split("=", 1)[1] for r in rules for a in r if a.startswith("name=")]


# Mọi tên luật adapter có thể tạo (để xóa; netsh không xóa theo ký tự đại diện).
ALL_RULE_NAMES = rule_names(build_firewall_rules("x.exe", ["192.0.2.1"]))


def build_delete_argv(name: str) -> list[str]:
    return ["netsh", "advfirewall", "firewall", "delete", "rule", f"name={name}"]


def remove_firewall() -> None:
    for name in ALL_RULE_NAMES:
        run(build_delete_argv(name), check=False)  # netsh trả lỗi khi không có luật nào khớp


def ensure_firewall(service_exe: str, upstreams: list[str]) -> None:
    remove_firewall()  # idempotent: xóa rồi tạo lại đúng bộ luật hiện tại
    for argv in build_firewall_rules(service_exe, upstreams):
        run(argv)
