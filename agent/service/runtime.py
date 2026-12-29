"""Wires every component together and runs them until request_stop()."""
import asyncio
import logging
import os
import secrets
import threading
import time

from ogk_core.clock import TrustedClock
from ogk_core.domain_rules import load_categories
from ogk_core.policy import author_label
from ogk_core.screentime import ScreenTime

from .adapter import WinAdapter
from .api_client import ApiClient, parse_utc
from .commands import CommandHandler
from .config import AgentConfig
from .dns_proxy import DnsProxy
from .enforcer import Enforcer, IdleTracker
from .events import EventLog
from .local_api import LocalApi
from .netguard import Netguard, NetguardError
from .notices import AuditOutbox, NoticeQueue
from .policy_manager import PolicyManager
from .store import Store
from .sync import SyncLoop
from .tray_supervisor import TraySupervisor
from .ws_client import WsClient

log = logging.getLogger("ogk.runtime")
UNINSTALL_MARK = "uninstall.ok"  # plain file: uninstall.ps1 continues when it exists


class AgentRuntime:
    def __init__(self, adapter: WinAdapter, config: AgentConfig, *, sync_interval: float = 60,
                 enforcer_interval: float = 1.0, watchdog_interval: float = 30, tray_interval: float = 5):
        self.a, self.cfg = adapter, config
        self.sync_interval, self.enf_interval = sync_interval, enforcer_interval
        self.wd_interval, self.tray_interval = watchdog_interval, tray_interval
        self._loop: asyncio.AbstractEventLoop | None = None
        self._stop: asyncio.Event | None = None
        self._stop_early = threading.Event()

    def request_stop(self) -> None:
        self._stop_early.set()
        if self._loop is not None and self._stop is not None:
            self._loop.call_soon_threadsafe(self._stop.set)

    async def run(self) -> None:
        self._loop, self._stop = asyncio.get_running_loop(), asyncio.Event()
        if self._stop_early.is_set():
            self._stop.set()
        a, cfg = self.a, self.cfg
        a.secure_data_dir()
        store = Store(a)
        notices, outbox = NoticeQueue(), AuditOutbox()
        clock = TrustedClock()
        last = store.last_trusted_time()
        if last:
            clock.restore(parse_utc(last))
        events = EventLog(store, clock)
        idle = IdleTracker()
        token = secrets.token_urlsafe(32)
        a.write_tray_token(token)
        tray = TraySupervisor(a, outbox.add)
        tasks = [asyncio.create_task(tray.run(self.tray_interval))]
        enrolled = store.get_secret("device_id") is not None
        netguard = dns = api = None
        state = {"enforcer": None, "pm": None, "sync": None}

        def status() -> dict:
            enf, pm, sync = state["enforcer"], state["pm"], state["sync"]
            if enf is None:
                return {"remaining_sec": None, "state": "paused", "grace_left_sec": None,
                        "policy_author": "", "policy_version": 0, "fallback": False, "online": False}
            pol = pm.effective()
            return {**enf.status_info, "policy_author": author_label(pol),
                    "policy_version": pol.get("version", 0), "fallback": pm.fallback,
                    "online": sync.online}

        async def submit(t, s, m):
            if state["sync"] is None:
                raise RuntimeError("not enrolled")
            return await state["sync"].submit_request(t, s, m)

        async def kid_link():
            return await api.kid_link()

        async def uninstall(pw: str) -> dict:
            if api is None:
                return {"ok": False, "message": "Máy chưa được ghép đôi với Bố/Mẹ."}
            try:
                r = await api.uninstall(pw)
            except Exception:
                return {"ok": False, "message": "Không kết nối được máy chủ. Hãy thử lại khi có mạng."}
            if not r.get("ok"):
                return {"ok": False, "message": r.get("message") or "Mật khẩu chưa đúng."}
            if netguard:
                netguard.restore()
            with open(os.path.join(a.data_dir(), UNINSTALL_MARK), "w") as f:
                f.write("ok")
            self._loop.call_later(2, self._stop.set)  # let the HTTP answer reach the tray first
            return {"ok": True, "message": "Đã xác nhận. Đang gỡ cài đặt."}

        local = LocalApi(token, cfg.local_port, status=status, idle=idle, notices=notices,
                         submit_request=submit, kid_link=kid_link, uninstall=uninstall, loop=self._loop)
        local.start()
        try:
            if not enrolled:
                notices.push("info", "Máy chưa được ghép đôi",
                             "Máy này chưa được ghép đôi với Bố/Mẹ nên chưa có luật nào được áp dụng.")
            else:
                st = ScreenTime()
                pm = PolicyManager(store, clock, os.path.join(cfg.assets_dir, "default_policy.json"),
                                   notices, outbox.add)
                cmds = CommandHandler(store, st, events, now=clock.now)
                api = ApiClient(cfg, store)
                today = clock.now()
                from ogk_core.clock import vn_day
                saved = store.load_screentime(vn_day(today).isoformat())
                if saved:
                    st.__init__(saved)
                enf = Enforcer(a, pm, st, cmds, events, notices, store, clock, idle, paused=lambda: tray.paused)
                sync = SyncLoop(api, store, clock, pm, cmds, notices, outbox, st, events,
                                state_fn=enf.heartbeat_state, interval=self.sync_interval)
                ws = WsClient(cfg, api, cmds, sync.on_policy_pushed)
                state.update(enforcer=enf, pm=pm, sync=sync)

                async def start_filter() -> bool:
                    nonlocal netguard, dns
                    netguard = Netguard(a, store, outbox.add)
                    try:
                        # proxy first: DNS is only redirected once something is listening
                        dns = DnsProxy(pm, load_categories(os.path.join(cfg.assets_dir, "categories.csv")),
                                       events, notices, netguard.upstreams, port=cfg.dns_port, clock=clock,
                                       paused=lambda: tray.paused, blocked_groups=lambda: enf.blocked_groups)
                        enf.web_groups = dns.web_groups
                        await dns.start()
                        netguard.apply()
                        return True
                    except Exception as e:
                        log.error("DNS control not started: %s", e)
                        await self._safe(asyncio.to_thread(netguard.restore))  # apply() may have switched DNS already
                        if dns:
                            await self._safe(dns.stop())  # only after DNS points back at the real servers
                        dns = netguard = None
                        return False

                async def keep_filter(on: bool) -> None:
                    while not on:  # after a reboot Wi-Fi is often connected later than this service starts
                        await asyncio.sleep(self.wd_interval)
                        on = await start_filter()
                    await netguard.watchdog(self.wd_interval)

                filtering = await start_filter()
                if not filtering:
                    notices.push("info", "Chưa bật được lọc tên miền",
                                 "Máy chưa bật được bộ lọc trang web. OGK sẽ tự thử lại.")
                tasks += [asyncio.create_task(keep_filter(filtering)),
                          asyncio.create_task(enf.run(self.enf_interval)),
                          asyncio.create_task(sync.run()), asyncio.create_task(ws.run())]
            await self._stop.wait()
        finally:
            for t in tasks:
                t.cancel()
            await self._safe(asyncio.gather(*tasks, return_exceptions=True))
            if netguard:
                await self._safe(asyncio.to_thread(netguard.restore))  # DNS back first: it matters most
            await self._safe(asyncio.to_thread(local.stop))
            if dns:
                await self._safe(dns.stop())
            if api:
                await self._safe(api.aclose())
            if state["enforcer"]:
                await self._safe(asyncio.to_thread(state["enforcer"].flush_app_use))
            await self._safe(asyncio.to_thread(store.close))

    @staticmethod
    async def _safe(aw) -> None:
        try:
            await aw
        except Exception:
            log.exception("cleanup step failed")
