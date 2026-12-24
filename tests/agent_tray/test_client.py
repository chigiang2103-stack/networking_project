import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from tray.client import LocalApiError, LocalClient
from tray.main import child_window, idle_seconds, poll_notices, refresh

STATUS = {"remaining_sec": 240, "state": "ok", "grace_left_sec": None, "policy_author": "Mẹ",
          "policy_version": 3, "fallback": False, "online": True}


@pytest.fixture
def server():
    seen = []

    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _send(self, code, body=None):
            raw = b"" if body is None else json.dumps(body).encode()
            self.send_response(code)
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def do_GET(self):
            seen.append(("GET", self.path, self.headers.get("X-OGK-Local"), None))
            if self.headers.get("X-OGK-Local") != "secret":
                return self._send(401, {"detail": "no"})
            if self.path == "/status":
                return self._send(200, STATUS)
            if self.path.startswith("/notices"):
                return self._send(200, {"notices": [
                    {"id": 1, "kind": "blocked_domain", "title": "t", "message": "m",
                     "subject": "game.example", "can_appeal": True}]})
            if self.path == "/kid-link":
                return self._send(503, {"detail": "offline"})
            self._send(404)

        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            seen.append(("POST", self.path, self.headers.get("X-OGK-Local"), body))
            if self.path == "/idle":
                return self._send(204)
            if self.path == "/request":
                return self._send(200, {"ok": True, "queued": False})
            self._send(404)

    httpd = HTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_port}", seen
    httpd.shutdown()
    httpd.server_close()


def test_sends_header_and_parses_status(server):
    url, seen = server
    c = LocalClient(url, "secret")
    assert c.status() == STATUS
    assert seen[-1][2] == "secret"
    c.idle(12.5)
    assert seen[-1] == ("POST", "/idle", "secret", {"idle_sec": 12.5, "fg_pid": None})
    refresh(c, 1.0, 77)
    assert ("POST", "/idle", "secret", {"idle_sec": 1.0, "fg_pid": 77}) in seen
    assert c.request("more_time", "screen_time", 15) == {"ok": True, "queued": False}
    assert seen[-1][3] == {"type": "more_time", "subject": "screen_time", "minutes": 15}
    assert c.kid_link() is None  # 503 = offline
    assert c.notices(wait=1)[0]["subject"] == "game.example"
    assert seen[-1][1] == "/notices?wait=1"


def test_wrong_token_raises_controlled_error(server):
    url, _ = server
    with pytest.raises(LocalApiError) as e:
        LocalClient(url, "wrong").status()
    assert e.value.status == 401


def test_loop_helpers_survive_server_down(server):
    url, _ = server
    c = LocalClient(url, "secret")
    assert refresh(c, 3.0) == STATUS
    # service khởi động lại → id lặp lại; notice ở cả hai lần poll đều phải được hiển thị
    assert [n["id"] for n in poll_notices(c)] == [1]
    assert [n["id"] for n in poll_notices(c)] == [1]

    down = LocalClient("http://127.0.0.1:1", "secret")  # cổng không ai nghe
    with pytest.raises(LocalApiError):
        down.status()
    assert refresh(down, 3.0) is None
    assert poll_notices(down) is None


def test_idle_seconds_handles_tick_wraparound():
    assert idle_seconds(10_000, 4_000) == 6.0
    assert idle_seconds(500, 0xFFFFFFFF - 499) == 1.0


def test_foreground_pid_hides_the_trays_own_windows():
    assert child_window(55, own={10, 11}) == 55
    assert child_window(11, own={10, 11}) is None  # "Hôm nay em đã dùng gì" is not an app the child used
    assert child_window(0, own=set()) is None  # no window in front
