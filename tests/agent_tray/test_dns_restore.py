import subprocess
from types import SimpleNamespace

import pytest

from ogk_win import adapter as ad
from ogk_win import netcfg


def test_dhcp_sources_from_registry_values():
    guids = {"Ethernet": "{A}", "Wi-Fi": "{B}"}
    ns = {("ipv4", "{A}"): "", ("ipv6", "{A}"): "", ("ipv4", "{B}"): "192.168.1.1", ("ipv6", "{B}"): " "}
    got = netcfg.dhcp_sources(["Ethernet", "Wi-Fi", "Unknown"], guids, lambda f, g: ns[(f, g)])
    assert got == {"ipv4": ["Ethernet"], "ipv6": ["Ethernet", "Wi-Fi"]}


def test_restore_dhcp_card_goes_back_to_dhcp_not_static():
    restore = netcfg.build_set_dns_argv("Ethernet", ["192.168.1.1"], "ipv4", was_dhcp=True)
    assert restore == [["netsh", "interface", "ipv4", "set", "dnsservers", "name=Ethernet", "source=dhcp"]]
    takeover = netcfg.build_set_dns_argv("Ethernet", ["127.0.0.1"], "ipv4", was_dhcp=True)
    assert "address=127.0.0.1" in takeover[0]
    static = netcfg.build_set_dns_argv("Ethernet", ["192.168.1.1"], "ipv4", was_dhcp=False)
    assert "address=192.168.1.1" in static[0]


def _fake_run(fail_family):
    calls = []

    def run(argv, check=True):
        calls.append(argv)
        if argv[2] == fail_family:
            raise subprocess.CalledProcessError(1, argv)
        return ""
    return run, calls


def test_set_dns_tolerates_ipv6_failure_but_not_ipv4(monkeypatch):
    run, calls = _fake_run("ipv6")
    monkeypatch.setattr(netcfg, "run", run)
    netcfg.set_dns("Ethernet", ["127.0.0.1"])  # IPv6 tắt trên card: không ném lỗi
    assert [c[2] for c in calls] == ["ipv4", "ipv6"]
    run, _ = _fake_run("ipv4")
    monkeypatch.setattr(netcfg, "run", run)
    with pytest.raises(subprocess.CalledProcessError):
        netcfg.set_dns("Ethernet", ["127.0.0.1"])


def test_adapter_remembers_dhcp_cards_until_remove_firewall(monkeypatch, tmp_path):
    run, calls = _fake_run(None)
    monkeypatch.setattr(netcfg, "run", run)
    monkeypatch.setattr(ad, "DATA_DIR", str(tmp_path))
    monkeypatch.setattr(ad.firewall, "remove_firewall", lambda: None)
    dns = {"Ethernet": ["192.168.1.1"]}
    monkeypatch.setattr(netcfg, "get_dns", lambda: dict(dns))
    monkeypatch.setattr(netcfg, "read_dhcp_sources", lambda ifaces: {"ipv4": ["Ethernet"], "ipv6": []})

    a = ad.RealWinAdapter()
    a.get_dns()  # lần đầu: ghi lại nguồn DHCP
    monkeypatch.setattr(netcfg, "read_dhcp_sources", lambda ifaces: pytest.fail("chỉ đọc một lần"))
    a.set_dns("Ethernet", ["127.0.0.1"])
    b = ad.RealWinAdapter()  # service khởi động lại: vẫn nhớ từ file
    b.get_dns()
    calls.clear()
    b.set_dns("Ethernet", ["192.168.1.1"])
    assert calls[0][-1] == "source=dhcp"
    b.remove_firewall()
    assert not (tmp_path / ad.DHCP_FILE).exists()


def test_tunnel_card_without_ipv4_is_left_alone(monkeypatch):
    """Teredo chỉ có IPv6 nên không giữ được 127.0.0.1: coi nó là card mạng thì watchdog báo nhầm mỗi 30 giây."""
    def addr(*ips):
        return [SimpleNamespace(address=ip) for ip in ips]
    monkeypatch.setattr(netcfg, "psutil", SimpleNamespace(
        net_if_stats=lambda: {n: SimpleNamespace(isup=n != "Ethernet 2") for n in
                              ("Wi-Fi", "Teredo Tunneling Pseudo-Interface", "Loopback", "Ethernet 2", "Ethernet 3")},
        net_if_addrs=lambda: {
            "Wi-Fi": addr("80-47-15-DF-B5-0E", "192.168.1.7", "fe80::1%12"),
            "Teredo Tunneling Pseudo-Interface": addr("2001:0:2851:782c:1c2b::1", "fe80::ffff:ffff:fffe%5"),
            "Loopback": addr("127.0.0.1", "::1"),
            "Ethernet 2": addr("10.0.0.5"),
            "Ethernet 3": addr("169.254.10.2", "2405:4800::7")}), raising=False)  # mạng chỉ có IPv6: vẫn phải giữ
    monkeypatch.setattr(netcfg, "run", lambda argv, check=True: "")
    assert set(netcfg.get_dns()) == {"Wi-Fi", "Ethernet 3"}


def test_ipv6_dns_from_the_network_is_seen_and_our_own_is_not(monkeypatch):
    """Máy thật 29/12: Wi-Fi có IPv4 = 127.0.0.1 nhưng còn DNS IPv6 do mạng cấp."""
    monkeypatch.setattr(netcfg, "_connected_ifaces", lambda: {"Wi-Fi"})
    v6 = {}
    monkeypatch.setattr(netcfg, "run", lambda argv, check=True:
                        'Configuration for interface "Wi-Fi"\n    DNS: ' + ("127.0.0.1" if "ipv4" in argv else v6["ip"]))
    v6["ip"] = "2001:db8:160:9435::d9"
    assert netcfg.get_dns() == {"Wi-Fi": ["127.0.0.1", "2001:db8:160:9435::d9"]}
    v6["ip"] = "::1"  # OGK đã đặt: watchdog không được coi là bị đổi
    assert netcfg.get_dns() == {"Wi-Fi": ["127.0.0.1"]}
