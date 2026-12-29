import ipaddress

from ogk_win import acl, firewall, netcfg, sessions
from ogk_win.processes import is_tray_cmdline

SHOW_V4 = """
Configuration for interface "Ethernet 2"
    DNS servers configured through DHCP:  192.168.1.1
                                          192.168.1.2
    Register with which suffix:           Primary only

Configuration for interface "Wi-Fi"
    Statically Configured DNS Servers:    127.0.0.1
    Register with which suffix:           Primary only

Configuration for interface "Loopback Pseudo-Interface 1"
    Statically Configured DNS Servers:    None
    Register with which suffix:           Primary only

"""

SHOW_V6 = """
Configuration for interface "Ethernet 2"
    DNS servers configured through DHCP:  fec0:0:0:ffff::1%1
                                          fec0:0:0:ffff::2%1
    Register with which suffix:           Primary only

Configuration for interface "Wi-Fi"
    Statically Configured DNS Servers:    ::1
                                          2001:db8::53
    Register with which suffix:           Primary only
"""


def test_parse_show_dns():
    assert netcfg.parse_show_dns(SHOW_V4) == {
        "Ethernet 2": ["192.168.1.1", "192.168.1.2"],
        "Wi-Fi": ["127.0.0.1"],
        "Loopback Pseudo-Interface 1": [],
    }
    assert netcfg.parse_show_dns(SHOW_V6) == {
        "Ethernet 2": ["fec0:0:0:ffff::1%1", "fec0:0:0:ffff::2%1"],
        "Wi-Fi": ["::1", "2001:db8::53"],
    }
    assert netcfg._is_placeholder("fec0:0:0:ffff::1%1")
    assert not netcfg._is_placeholder("192.168.1.1")


def test_build_set_dns_argv_static_and_dhcp():
    servers = ["127.0.0.1", "::1", "192.0.2.53"]
    assert netcfg.build_set_dns_argv("Ethernet 2", servers, "ipv4") == [
        ["netsh", "interface", "ipv4", "set", "dnsservers", "name=Ethernet 2", "source=static",
         "address=127.0.0.1", "register=primary", "validate=no"],
        ["netsh", "interface", "ipv4", "add", "dnsservers", "name=Ethernet 2",
         "address=192.0.2.53", "index=2", "validate=no"],
    ]
    assert netcfg.build_set_dns_argv("Wi-Fi", servers, "ipv6") == [
        ["netsh", "interface", "ipv6", "set", "dnsservers", "name=Wi-Fi", "source=static",
         "address=::1", "register=primary", "validate=no"]]
    assert netcfg.build_set_dns_argv("Wi-Fi", [], "ipv4") == [
        ["netsh", "interface", "ipv4", "set", "dnsservers", "name=Wi-Fi", "source=dhcp"]]
    # OGK chiếm DNS → IPv6 trỏ về ::1. Để rỗng thì Windows vẫn dùng DNS IPv6 mà mạng tự cấp, đi vòng qua proxy
    assert netcfg.build_set_dns_argv("Wi-Fi", ["127.0.0.1"], "ipv6") == [
        ["netsh", "interface", "ipv6", "set", "dnsservers", "name=Wi-Fi", "source=static",
         "address=::1", "register=primary", "validate=no"]]
    # khôi phục DNS gốc chỉ có IPv4 → IPv6 về DHCP
    assert netcfg.build_set_dns_argv("Wi-Fi", ["192.168.1.1"], "ipv6")[0][-1] == "source=dhcp"


def _arg(rule, key):
    return next(a.split("=", 1)[1] for a in rule if a.startswith(key + "="))


def test_firewall_rules():
    exe = r"C:\Program Files\OGK\agent\venv\pythonservice.exe"
    rules = firewall.build_firewall_rules(exe, ["192.168.1.1", "fe80::1%12"])
    assert all(r[:5] == ["netsh", "advfirewall", "firewall", "add", "rule"] for r in rules)
    assert all(_arg(r, "name").startswith("OGK-") for r in rules)
    covered = {(_arg(r, "action"), _arg(r, "protocol"), _arg(r, "remoteport")) for r in rules}
    for proto, port in (("UDP", "53"), ("TCP", "53"), ("TCP", "853")):
        assert ("block", proto, port) in covered
    assert ("allow", "UDP", "53") in covered
    allow = [r for r in rules if _arg(r, "action") == "allow"]
    assert all(_arg(r, "program") == exe for r in allow)
    doh = {ip for r in rules if _arg(r, "remoteport") == "443" for ip in _arg(r, "remoteip").split(",")}
    assert {"8.8.8.8", "8.8.4.4", "1.1.1.1", "1.0.0.1", "9.9.9.9", "149.112.112.112"} <= doh


def _in_ranges(ip, ranges):
    ip = ipaddress.ip_address(ip)
    for r in ranges:
        lo, _, hi = r.partition("-")
        lo = ipaddress.ip_address(lo)
        hi = ipaddress.ip_address(hi or str(lo))
        if lo.version == ip.version and lo <= ip <= hi:
            return True
    return False


def test_port53_block_spares_upstream_and_loopback_only():
    v4 = firewall.complement_ranges(["192.168.1.1", "fe80::1%12"], 4)
    assert not _in_ranges("192.168.1.1", v4)
    assert not _in_ranges("127.0.0.1", v4)
    for ip in ("8.8.8.8", "192.168.1.0", "192.168.1.2", "1.1.1.1", "255.255.255.255"):
        assert _in_ranges(ip, v4)
    v6 = firewall.complement_ranges(["192.168.1.1", "fe80::1%12"], 6)
    assert not _in_ranges("::1", v6) and not _in_ranges("fe80::1", v6)
    assert _in_ranges("2001:4860:4860::8888", v6)


def test_no_upstream_means_no_port53_block():
    rules = firewall.build_firewall_rules("svc.exe", [])
    assert not [r for r in rules if _arg(r, "action") == "block" and _arg(r, "remoteport") == "53"]
    assert "OGK-Block-DNS-UDP-IPv4" in firewall.ALL_RULE_NAMES
    assert firewall.build_delete_argv("OGK-Block-DoT-TCP") == [
        "netsh", "advfirewall", "firewall", "delete", "rule", "name=OGK-Block-DoT-TCP"]


def test_icacls_argv():
    assert acl.build_secure_dir_argv(r"C:\ProgramData\OGK") == [[
        "icacls", r"C:\ProgramData\OGK", "/inheritance:r", "/grant:r",
        "*S-1-5-18:(OI)(CI)F", "*S-1-5-32-544:(OI)(CI)F", "*S-1-5-32-545:RX"]]
    assert acl.build_token_acl_argv(r"C:\ProgramData\OGK\tray.token") == [
        "icacls", r"C:\ProgramData\OGK\tray.token", "/grant", "*S-1-5-4:R"]


def test_session_lock_tracking():
    locked: set[int] = set()
    sessions.apply_session_event(locked, sessions.WTS_SESSION_LOCK, 2)
    assert locked == {2}
    sessions.apply_session_event(locked, sessions.WTS_SESSION_UNLOCK, 2)
    assert locked == set()
    sessions.apply_session_event(locked, sessions.WTS_CONSOLE_DISCONNECT, 3)
    sessions.apply_session_event(locked, sessions.WTS_SESSION_LOGON, 3)
    assert locked == set()
    assert sessions.is_interactive(1, sessions.WTS_ACTIVE, "con")
    assert sessions.is_interactive(1, sessions.WTS_DISCONNECTED, "con")
    assert not sessions.is_interactive(0, sessions.WTS_ACTIVE, "SYSTEM")
    assert not sessions.is_interactive(1, 1, "")  # WTSConnected: màn hình đăng nhập


def test_tray_cmdline_detection():
    assert is_tray_cmdline([r"C:\x\pythonw.exe", "-m", "tray.main"])
    assert not is_tray_cmdline([r"C:\x\pythonw.exe", "-m", "tray.webview"])
