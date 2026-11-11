import tempfile

from service.adapter import ProcInfo, SessionInfo


class FakeWinAdapter:
    def __init__(self, data_dir: str | None = None):
        self._dir = data_dir or tempfile.mkdtemp(prefix="ogk-test-")
        self.session_list = [SessionInfo(1, "kid", False, False)]
        self.procs: dict[int, list[ProcInfo]] = {}
        self.dns = {"Wi-Fi": ["192.0.2.53"]}
        self.calls: list[tuple] = []
        self.killed: list[int] = []
        self.disconnected: list[int] = []
        self.tray_ok = True
        self.tray_alive: set[int] = set()
        self.boot = 0
        self.tray_token: str | None = None
        self.firewall = False

    def sessions(self):
        return list(self.session_list)

    def note_session_event(self, event_type, session_id):
        self.calls.append(("note_session_event", event_type, session_id))

    def disconnect_session(self, session_id):
        self.disconnected.append(session_id)
        self.session_list = [SessionInfo(x.session_id, x.username, x.is_admin, True)
                             if x.session_id == session_id else x for x in self.session_list]
        self.calls.append(("disconnect_session", session_id))

    def list_processes(self, session_id):
        return list(self.procs.get(session_id, []))

    def kill_tree(self, pid):
        self.killed.append(pid)
        self.calls.append(("kill_tree", pid))
        for sid in self.procs:
            self.procs[sid] = [p for p in self.procs[sid] if p.pid != pid]

    def add_proc(self, pid, name, exe=None, sid=1):
        self.procs.setdefault(sid, []).append(ProcInfo(pid, name, exe, sid, 0.0))

    def get_dns(self):
        return {k: list(v) for k, v in self.dns.items()}

    def set_dns(self, iface, servers):
        self.calls.append(("set_dns", iface, list(servers)))
        self.dns[iface] = list(servers)

    def flush_dns_cache(self):
        self.calls.append(("flush_dns_cache",))

    def ensure_firewall(self, service_exe):
        self.firewall = True
        self.calls.append(("ensure_firewall", service_exe))

    def remove_firewall(self):
        self.firewall = False
        self.calls.append(("remove_firewall",))

    def apply_browser_policy(self):
        self.calls.append(("apply_browser_policy",))

    def remove_browser_policy(self):
        self.calls.append(("remove_browser_policy",))

    def protect(self, data):
        return data[::-1]

    def unprotect(self, blob):
        return blob[::-1]

    def machine_guid(self):
        return "guid-1234"

    def boot_mode(self):
        return self.boot

    def start_tray(self, session_id):
        self.calls.append(("start_tray", session_id))
        if self.tray_ok:
            self.tray_alive.add(session_id)
        return self.tray_ok

    def tray_running(self, session_id):
        return session_id in self.tray_alive

    def data_dir(self):
        return self._dir

    def secure_data_dir(self):
        self.calls.append(("secure_data_dir",))

    def write_tray_token(self, token):
        self.tray_token = token


class FakeClock:
    """Shared fake monotonic/wall for TrustedClock and components."""

    def __init__(self):
        from datetime import datetime
        self.mono = 1000.0
        self.wall_dt = datetime(2026, 11, 11, 3, 0, 0)  # 10:00 Wednesday in Vietnam

    def monotonic(self):
        return self.mono

    def wall(self):
        return self.wall_dt

    def advance(self, sec):
        from datetime import timedelta
        self.mono += sec
        self.wall_dt += timedelta(seconds=sec)
