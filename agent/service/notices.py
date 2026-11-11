"""Notices for the tray (shown to the child) and the audit outbox; both thread-safe."""
import threading
import time


class NoticeQueue:
    def __init__(self, monotonic=time.monotonic):
        self._mono = monotonic
        self._cv = threading.Condition()
        self._items: list[dict] = []
        self._next_id = 1
        self._last: dict[str, float] = {}

    def push(self, kind: str, title: str, message: str, subject: str | None = None,
             can_appeal: bool = False, key: str | None = None, min_interval: float = 0) -> bool:
        """Queue a notice; with key+min_interval repeats inside the window are dropped."""
        with self._cv:
            now = self._mono()
            if key is not None and min_interval and now - self._last.get(key, -1e18) < min_interval:
                return False
            if key is not None:
                self._last[key] = now
            self._items.append({"id": self._next_id, "kind": kind, "title": title, "message": message,
                                "subject": subject, "can_appeal": can_appeal})
            self._next_id += 1
            self._cv.notify_all()
            return True

    def drain(self, wait: float = 0) -> list[dict]:
        """Return and remove queued notices, waiting up to `wait` seconds if none."""
        with self._cv:
            if not self._items and wait > 0:
                self._cv.wait(timeout=wait)
            out, self._items = self._items, []
            return out


class AuditOutbox:
    """Audit actions waiting for the sync loop (keeps the sync components free of network code)."""

    def __init__(self):
        self._lock = threading.Lock()
        self._items: list[tuple[str, dict]] = []

    def add(self, action: str, detail: dict | None = None) -> None:
        with self._lock:
            self._items.append((action, detail or {}))
            del self._items[:-100]  # shortcut: keep the newest 100 while offline, raise if audits matter more

    def drain(self) -> list[tuple[str, dict]]:
        with self._lock:
            out, self._items = self._items, []
            return out
