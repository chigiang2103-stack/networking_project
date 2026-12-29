"""SQLite state of the agent (spec 2.3). One connection + lock: the Local API runs in its own thread."""
import json
import os
import sqlite3
import threading

from .adapter import WinAdapter

_SCHEMA = """
CREATE TABLE IF NOT EXISTS policy_cache(id INTEGER PRIMARY KEY CHECK(id=1), version INTEGER, body TEXT,
  signature TEXT, received_server_time TEXT);
CREATE TABLE IF NOT EXISTS usage(day_key TEXT, grp TEXT, used_sec REAL, PRIMARY KEY(day_key, grp));
CREATE TABLE IF NOT EXISTS event_queue(idem_key TEXT PRIMARY KEY, json TEXT, sent INTEGER DEFAULT 0,
  seq INTEGER);
CREATE TABLE IF NOT EXISTS clock(id INTEGER PRIMARY KEY CHECK(id=1), server_time_at_sync TEXT,
  monotonic_at_sync REAL, last_trusted_time TEXT);
CREATE TABLE IF NOT EXISTS secrets(k TEXT PRIMARY KEY, v BLOB);
CREATE TABLE IF NOT EXISTS processed_cmds(cmd_id INTEGER PRIMARY KEY);
CREATE TABLE IF NOT EXISTS pending_requests(id INTEGER PRIMARY KEY AUTOINCREMENT, json TEXT);
"""


class Store:
    def __init__(self, adapter: WinAdapter, path: str | None = None):
        self._adapter = adapter
        self._lock = threading.RLock()
        self._db = sqlite3.connect(path or os.path.join(adapter.data_dir(), "agent.db"),
                                   check_same_thread=False)
        with self._lock:
            self._db.executescript(_SCHEMA)
            self._db.commit()

    def close(self) -> None:
        with self._lock:
            self._db.close()

    def _run(self, sql: str, args=()):
        with self._lock:
            cur = self._db.execute(sql, args)
            self._db.commit()
            return cur

    def _all(self, sql: str, args=()):
        with self._lock:
            return self._db.execute(sql, args).fetchall()

    # --- policy_cache ---
    def save_policy(self, version: int, body: dict, signature: str, received: str) -> None:
        self._run("INSERT OR REPLACE INTO policy_cache VALUES(1,?,?,?,?)",
                  (version, json.dumps(body), signature, received))

    def confirm_policy(self, received: str) -> None:
        self._run("UPDATE policy_cache SET received_server_time=?", (received,))

    def load_policy(self) -> tuple[int, dict, str, str] | None:
        r = self._all("SELECT version, body, signature, received_server_time FROM policy_cache")
        return (r[0][0], json.loads(r[0][1]), r[0][2], r[0][3]) if r else None

    # --- usage: group "*" = total, "#..." = counters of ScreenTime (bonus, grace, warnings) ---
    def save_screentime(self, state: dict) -> None:
        day = state.get("day")
        if not day:
            return
        rows = {"*": state["used_sec"], "#bonus": state["bonus_sec"], "#grace": state["grace_sec"],
                "#elseused": state.get("else_used", 0.0), "#elsebonus": state.get("else_bonus", 0.0),
                **{f"#else:{g}": v for g, v in state.get("else_groups", {}).items()},
                **{g: v for g, v in state["group_used"].items()},
                **{f"#warn{m}": 1 for m in state["warned"]}}
        lifted = state.get("no_limit_day")
        with self._lock:
            self._db.execute("DELETE FROM usage WHERE day_key=?", (day,))
            self._db.executemany("INSERT INTO usage VALUES(?,?,?)", [(day, g, v) for g, v in rows.items()])
            if lifted and lifted >= day:  # may already be the next day around midnight
                self._db.execute("INSERT OR REPLACE INTO usage VALUES(?,'#nolimit',1)", (lifted,))
            self._db.commit()

    def load_screentime(self, day: str) -> dict | None:
        rows = dict(self._all("SELECT grp, used_sec FROM usage WHERE day_key=?", (day,)))
        if not rows:
            return None
        return {"day": day, "used_sec": rows.get("*", 0.0), "bonus_sec": rows.get("#bonus", 0.0),
                "grace_sec": rows.get("#grace", 0.0), "no_limit_day": day if "#nolimit" in rows else None,
                "else_used": rows.get("#elseused", 0.0), "else_bonus": rows.get("#elsebonus", 0.0),
                "else_groups": {g[6:]: v for g, v in rows.items() if g.startswith("#else:")},
                "warned": [int(g[5:]) for g in rows if g.startswith("#warn")],
                "group_used": {g: v for g, v in rows.items() if not g.startswith("#") and g != "*"}}

    # --- event_queue ---
    def enqueue_event(self, ev: dict) -> None:
        self._run("INSERT OR IGNORE INTO event_queue(idem_key, json, sent, seq) VALUES(?,?,0,"
                  "(SELECT COALESCE(MAX(seq),0)+1 FROM event_queue))", (ev["idem_key"], json.dumps(ev)))

    def pending_events(self, limit: int = 100) -> list[dict]:
        return [json.loads(r[0]) for r in
                self._all("SELECT json FROM event_queue WHERE sent=0 ORDER BY seq LIMIT ?", (limit,))]

    def mark_sent(self, keys: list[str]) -> None:
        with self._lock:
            self._db.executemany("UPDATE event_queue SET sent=1 WHERE idem_key=?", [(k,) for k in keys])
            self._db.execute("DELETE FROM event_queue WHERE sent=1")  # nothing reads sent rows again
            self._db.commit()

    def queue_len(self) -> int:
        return self._all("SELECT COUNT(*) FROM event_queue WHERE sent=0")[0][0]

    # --- clock ---
    def save_sync(self, server_time: str, mono: float, last_trusted: str) -> None:
        self._run("INSERT OR REPLACE INTO clock VALUES(1,?,?,?)", (server_time, mono, last_trusted))

    def set_last_trusted(self, last_trusted: str) -> None:
        self._run("INSERT INTO clock(id, last_trusted_time) VALUES(1,?) "
                  "ON CONFLICT(id) DO UPDATE SET last_trusted_time=excluded.last_trusted_time", (last_trusted,))

    def last_trusted_time(self) -> str | None:
        r = self._all("SELECT last_trusted_time FROM clock")
        return r[0][0] if r else None

    # --- secrets (DPAPI via adapter) ---
    def set_secret(self, key: str, value: str) -> None:
        self._run("INSERT OR REPLACE INTO secrets VALUES(?,?)", (key, self._adapter.protect(value.encode())))

    def get_secret(self, key: str) -> str | None:
        r = self._all("SELECT v FROM secrets WHERE k=?", (key,))
        return self._adapter.unprotect(bytes(r[0][0])).decode() if r else None

    # --- processed_cmds ---
    def cmd_seen(self, cmd_id: int) -> bool:
        return bool(self._all("SELECT 1 FROM processed_cmds WHERE cmd_id=?", (cmd_id,)))

    def mark_cmd(self, cmd_id: int) -> None:
        self._run("INSERT OR IGNORE INTO processed_cmds VALUES(?)", (cmd_id,))

    # --- pending_requests ---
    def add_request(self, req: dict) -> None:
        self._run("INSERT INTO pending_requests(json) VALUES(?)", (json.dumps(req),))

    def list_requests(self) -> list[tuple[int, dict]]:
        return [(r[0], json.loads(r[1])) for r in self._all("SELECT id, json FROM pending_requests ORDER BY id")]

    def delete_request(self, rid: int) -> None:
        self._run("DELETE FROM pending_requests WHERE id=?", (rid,))

    def forget_pairing(self) -> None:
        """Rules, child and command ids belong to one pairing; the next server numbers them from 1 again."""
        with self._lock:
            self._db.execute("DELETE FROM policy_cache")
            self._db.execute("DELETE FROM processed_cmds")
            self._db.execute("DELETE FROM secrets WHERE k='child_id'")
            self._db.commit()

    def wipe_local(self) -> None:
        with self._lock:
            self._db.execute("DELETE FROM usage")
            self._db.execute("DELETE FROM event_queue")
            self._db.commit()
