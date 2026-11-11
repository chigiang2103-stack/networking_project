import logging

from .store import Store

log = logging.getLogger("ogk.commands")


class CommandHandler:
    def __init__(self, store: Store, screentime, events):
        self._store, self._st, self._events = store, screentime, events
        self.force_locked = store.get_secret("force_lock") == "1"
        self.pending_acks: list[int] = []  # executed but not yet acknowledged to the server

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
        elif t == "add_minutes":
            minutes = int(cmd.get("minutes") or 0)
            self._st.add_bonus(minutes)
            self._events.record("override_granted", "add_minutes", minutes * 60)
        elif t == "wipe_local":
            self._store.wipe_local()
            self._st.__init__({})
        else:
            log.warning("unknown command type %r (id %s); acknowledging so it is not resent", t, cid)
            self._store.mark_cmd(cid)
            self.pending_acks.append(cid)
            return False
        self._store.mark_cmd(cid)
        self.pending_acks.append(cid)
        return True

    def acked(self, cmd_id: int) -> None:
        if cmd_id in self.pending_acks:
            self.pending_acks.remove(cmd_id)
