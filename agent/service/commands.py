import logging
from datetime import datetime, timedelta, timezone

from ogk_core.clock import vn_day

from .store import Store

log = logging.getLogger("ogk.commands")


class CommandHandler:
    def __init__(self, store: Store, screentime, events, now=None):
        self._store, self._st, self._events = store, screentime, events
        # trusted naive-UTC clock in the service; plain UTC in tests
        self._now = now or (lambda: datetime.now(timezone.utc).replace(tzinfo=None))
        self.force_locked = store.get_secret("force_lock") == "1"
        raw = store.get_secret("break_until")  # survives a restart in the middle of a break
        self.break_until = datetime.fromisoformat(raw) if raw else None
        self.pending_acks: list[int] = []  # executed but not yet acknowledged to the server
        self.granted: list[int] = []  # minutes just added; the enforcer tells the child and empties it

    def handle(self, cmd: dict) -> bool:
        """Run a server command once; returns False for a repeated cmd_id or unknown type."""
        cid = cmd["cmd_id"]
        if self._store.cmd_seen(cid):
            self.pending_acks.append(cid) if cid not in self.pending_acks else None
            return False
        t = cmd.get("type")
        if t == "lock_now":
            self.force_locked = True
            self._store.set_secret("force_lock", "1")
        elif t == "unlock":
            self.force_locked = False
            self._store.set_secret("force_lock", "0")
            self._set_break(None)
        elif t == "take_break":
            self._set_break(self._now() + timedelta(minutes=int(cmd.get("minutes") or 15)))
        elif t == "lift_limit":
            self._st.lift_limit(vn_day(self._now()))
            self._events.record("override_granted", "lift_limit")
        elif t == "add_minutes":
            minutes = int(cmd.get("minutes") or 0)
            self._st.add_bonus(minutes)
            self._events.record("override_granted", "add_minutes", minutes * 60)
            self.granted.append(minutes)
        elif t == "wipe_local":
            self._store.wipe_local()
            self._st.__init__({})
        else:
            log.warning("unknown command type %r (id %s); acknowledging so it is not resent", t, cid)
            self._store.mark_cmd(cid)
            self.pending_acks.append(cid)
            return False
        if t in ("add_minutes", "lift_limit"):  # on disk before the command counts as done
            self._store.save_screentime(self._st.to_state())
        self._store.mark_cmd(cid)
        self.pending_acks.append(cid)
        return True

    def _set_break(self, until: datetime | None) -> None:
        self.break_until = until
        self._store.set_secret("break_until", until.isoformat() if until else "")

    def on_break(self, now: datetime) -> bool:
        return self.break_until is not None and now < self.break_until

    def acked(self, cmd_id: int) -> None:
        if cmd_id in self.pending_acks:
            self.pending_acks.remove(cmd_id)
