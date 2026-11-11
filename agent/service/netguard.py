"""DNS takeover and tamper watchdog (spec 4.1, 4.5)."""
import asyncio
import ipaddress
import json
import logging
import sys

log = logging.getLogger("ogk.netguard")
LOOPBACK = ["127.0.0.1"]


class NetguardError(Exception):
    pass


def _loopback(s: str) -> bool:
    try:
        return ipaddress.ip_address(s).is_loopback
    except ValueError:
        return False


class Netguard:
    def __init__(self, adapter, store, audit, exe: str | None = None):
        self.a, self.store, self.audit, self.exe = adapter, store, audit, exe or sys.executable
        self.original: dict[str, list[str]] = {}
        self.upstreams: list[str] = []  # shared (mutable) with DnsProxy

    def _note_boot(self) -> None:
        mode = self.a.boot_mode()
        if mode != 0:
            self.store.set_secret("last_boot_mode", str(mode))
        elif self.store.get_secret("last_boot_mode") not in (None, "0"):
            self.audit("safe_mode_boot", {})
            self.store.set_secret("last_boot_mode", "0")

    def _remember(self, current: dict[str, list[str]]) -> None:
        for iface, servers in current.items():
            if iface not in self.original and servers != LOOPBACK:
                self.original[iface] = list(servers)
            for s in self.original.get(iface, []):
                if not _loopback(s) and s not in self.upstreams:
                    self.upstreams.append(s)
        self.store.set_secret("original_dns", json.dumps(self.original))

    def apply(self) -> None:
        self._note_boot()
        saved = self.store.get_secret("original_dns")  # survives a crash after set_dns
        if saved:
            self.original = json.loads(saved)
        current = self.a.get_dns()
        self._remember(current)
        if not self.upstreams:
            raise NetguardError("Không tìm thấy máy chủ DNS gốc để chuyển tiếp; không tự chọn DNS bên ngoài.")
        for iface in current:
            self.a.set_dns(iface, LOOPBACK)
        self.a.ensure_firewall(self.exe)
        self.a.apply_browser_policy()
        self.a.flush_dns_cache()

    def check(self) -> None:
        """One watchdog pass: put back any card whose DNS was changed."""
        current = self.a.get_dns()
        self._remember(current)
        changed = False
        for iface, servers in current.items():
            if servers != LOOPBACK:
                self.a.set_dns(iface, LOOPBACK)
                self.audit("dns_reset", {"iface": iface})
                changed = True
        if changed:
            self.a.flush_dns_cache()

    async def watchdog(self, interval: float = 30) -> None:
        while True:
            await asyncio.sleep(interval)
            try:
                self.check()
            except Exception:
                log.exception("watchdog failed")

    def restore(self) -> None:
        for iface, servers in self.original.items():
            self.a.set_dns(iface, servers)
        self.a.remove_firewall()
        self.a.remove_browser_policy()
        self.a.flush_dns_cache()
        self.store.set_secret("original_dns", "")
