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

    def _remember(self, current: dict[str, list[str]], learn_upstreams: bool = False) -> None:
        for iface, servers in current.items():
            if iface not in self.original and servers != LOOPBACK:
                self.original[iface] = list(servers)
            if learn_upstreams:  # only what existed at start-up, never DNS someone set later
                for s in self.original.get(iface, []):
                    if not _loopback(s) and s not in self.upstreams:
                        self.upstreams.append(s)
        self.store.set_secret("original_dns", json.dumps(self.original))

    def _load_saved(self) -> None:
        saved = self.store.get_secret("original_dns")  # survives a crash after set_dns
        if saved and not self.original:
            self.original = json.loads(saved)

    def apply(self) -> None:
        self._note_boot()
        self._load_saved()
        current = self.a.get_dns()
        self._remember(current, learn_upstreams=True)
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
        self._load_saved()
        if not self.original:
            return  # nothing known to restore: touch nothing, keep any record
        steps = [lambda i=i, sv=sv: self.a.set_dns(i, sv) for i, sv in self.original.items()]
        steps += [self.a.remove_firewall, self.a.remove_browser_policy, self.a.flush_dns_cache,
                  lambda: self.store.set_secret("original_dns", "")]
        for step in steps:  # best effort: one failing card must not leave the rest unrestored
            try:
                step()
            except Exception:
                log.exception("restore step failed")
