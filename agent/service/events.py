"""Writes events into the persistent queue with trusted timestamps."""
from ogk_core.events import new_event

from .store import Store


class EventLog:
    def __init__(self, store: Store, clock):
        self._store, self._clock = store, clock

    def record(self, type: str, subject: str, duration_sec: int | None = None) -> dict:
        ev = new_event(type, subject, self._clock.now(), duration_sec)
        self._store.enqueue_event(ev)
        return ev

    def add(self, ev: dict) -> None:
        self._store.enqueue_event(ev)
