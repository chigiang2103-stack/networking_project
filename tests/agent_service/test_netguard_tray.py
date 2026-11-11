import pytest

from service.netguard import Netguard, NetguardError
from service.tray_supervisor import TraySupervisor


def test_apply_sets_loopback_and_firewall(adapter, store, audit):
    adapter.dns = {"Wi-Fi": ["192.0.2.53", "192.0.2.54"], "Eth": ["192.0.2.55"]}
    ng = Netguard(adapter, store, audit.add, exe="svc.exe")
    ng.apply()
    assert adapter.dns == {"Wi-Fi": ["127.0.0.1"], "Eth": ["127.0.0.1"]}
    assert ng.upstreams == ["192.0.2.53", "192.0.2.54", "192.0.2.55"]
    names = [c[0] for c in adapter.calls]
    assert "ensure_firewall" in names and "apply_browser_policy" in names and names[-1] == "flush_dns_cache"


def test_watchdog_resets_and_audits(adapter, store, audit):
    ng = Netguard(adapter, store, audit.add)
    ng.apply()
    adapter.dns["Wi-Fi"] = ["8.8.8.8"]
    ng.check()
    assert adapter.dns["Wi-Fi"] == ["127.0.0.1"]
    assert [a for a, _ in audit.drain()] == ["dns_reset"]
    ng.check()
    assert audit.drain() == []


def test_restore_returns_original(adapter, store, audit):
    adapter.dns = {"Wi-Fi": ["192.0.2.53"]}
    ng = Netguard(adapter, store, audit.add)
    ng.apply()
    ng.restore()
    assert adapter.dns == {"Wi-Fi": ["192.0.2.53"]} and not adapter.firewall


def test_crash_recovery_keeps_original(adapter, store, audit):
    adapter.dns = {"Wi-Fi": ["192.0.2.53"]}
    Netguard(adapter, store, audit.add).apply()  # crash: no restore, DNS is now loopback
    ng2 = Netguard(adapter, store, audit.add)
    ng2.apply()
    assert ng2.upstreams == ["192.0.2.53"]
    ng2.restore()
    assert adapter.dns == {"Wi-Fi": ["192.0.2.53"]}


def test_no_upstream_is_clear_error(adapter, store, audit):
    adapter.dns = {"Wi-Fi": ["127.0.0.1"]}
    with pytest.raises(NetguardError, match="DNS"):
        Netguard(adapter, store, audit.add).apply()
    assert ("set_dns", "Wi-Fi", ["127.0.0.1"]) not in adapter.calls


def test_safe_mode_boot_audited_next_normal_run(adapter, store, audit):
    adapter.boot = 2
    Netguard(adapter, store, audit.add).apply()
    assert audit.drain() == []
    adapter.boot = 0
    Netguard(adapter, store, audit.add).apply()
    assert [a for a, _ in audit.drain()] == ["safe_mode_boot"]


def test_tray_three_failures_pause_then_recover(adapter, audit, fc):
    adapter.tray_ok = False
    ts = TraySupervisor(adapter, audit.add, monotonic=fc.monotonic)
    for _ in range(3):
        ts.tick()
    assert ts.paused and [a for a, _ in audit.drain()] == ["tray_missing"]
    n = len([c for c in adapter.calls if c[0] == "start_tray"])
    ts.tick()  # within the 60s retry gap
    assert len([c for c in adapter.calls if c[0] == "start_tray"]) == n
    fc.advance(61)
    adapter.tray_ok = True
    ts.tick()
    assert not ts.paused


def test_tray_started_when_missing_only(adapter, audit, fc):
    ts = TraySupervisor(adapter, audit.add, monotonic=fc.monotonic)
    ts.tick()
    ts.tick()
    assert len([c for c in adapter.calls if c[0] == "start_tray"]) == 1 and not ts.paused


def test_restore_is_best_effort_per_card(adapter, store, audit):
    adapter.dns = {"A": ["192.0.2.1"], "B": ["192.0.2.2"]}
    ng = Netguard(adapter, store, audit.add)
    ng.apply()
    real = adapter.set_dns

    def flaky(iface, servers):
        if iface == "A":
            raise OSError("boom")
        real(iface, servers)
    adapter.set_dns = flaky
    ng.restore()
    assert adapter.dns["B"] == ["192.0.2.2"] and not adapter.firewall


def test_later_dns_not_added_to_upstreams(adapter, store, audit):
    ng = Netguard(adapter, store, audit.add)
    ng.apply()
    adapter.dns["New"] = ["8.8.8.8"]
    ng.check()
    assert ng.upstreams == ["192.0.2.53"] and adapter.dns["New"] == ["127.0.0.1"]
    ng.restore()
    assert adapter.dns["New"] == ["8.8.8.8"]
