"""Loopback HTTP API for the tray (spec 3.7). stdlib server in its own thread."""
import asyncio
import hmac
import json
import math
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

MAX_WAIT = 30
ASYNC_TIMEOUT = 20


class LocalApi:
    def __init__(self, token: str, port: int, *, status, idle, notices, submit_request, kid_link,
                 uninstall, loop: asyncio.AbstractEventLoop):
        """status() -> dict; idle.report(float, pid | None); submit_request/kid_link/uninstall are coroutine functions run on `loop`."""
        self.token, self.status, self.idle, self.notices = token, status, idle, notices
        self.submit_request, self.kid_link, self.uninstall, self.loop = submit_request, kid_link, uninstall, loop
        api = self

        class H(BaseHTTPRequestHandler):
            timeout = 10  # a stalled client must not pin a handler thread forever

            def log_message(self, *a):
                pass

            def _send(self, code: int, obj=None):
                data = b"" if obj is None else json.dumps(obj, ensure_ascii=False).encode()
                self.send_response(code)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def _auth(self) -> bool:
                got = self.headers.get("X-OGK-Local", "")
                if hmac.compare_digest(got.encode(), api.token.encode()):
                    return True
                self._send(401, {"error": "unauthorized"})
                return False

            def _body(self) -> dict:
                n = int(self.headers.get("Content-Length") or 0)
                if n < 0 or n > 65536:
                    raise ValueError("bad content length")
                obj = json.loads(self.rfile.read(n) or b"{}")
                if not isinstance(obj, dict):
                    raise ValueError("object expected")
                return obj

            def _run(self, coro):
                return asyncio.run_coroutine_threadsafe(coro, api.loop).result(ASYNC_TIMEOUT)

            def do_GET(self):
                if not self._auth():
                    return
                u = urlparse(self.path)
                if u.path == "/status":
                    self._send(200, api.status())
                elif u.path == "/notices":
                    try:
                        wait = min(max(float(parse_qs(u.query).get("wait", ["0"])[0]), 0), MAX_WAIT)
                    except ValueError:
                        wait = 0
                    self._send(200, {"notices": api.notices.drain(wait)})
                elif u.path == "/kid-link":
                    try:
                        self._send(200, {"url": self._run(api.kid_link())})
                    except Exception:
                        self._send(503, {"error": "offline"})
                else:
                    self._send(404, {"error": "not found"})

            def do_POST(self):
                if not self._auth():
                    return
                path = urlparse(self.path).path
                try:
                    body = self._body()
                    if path == "/idle":
                        v = float(body["idle_sec"])
                        if not math.isfinite(v) or v < 0:
                            raise ValueError("idle_sec")
                        fg = body.get("fg_pid")  # only a pid: the service looks the name up itself
                        if fg is not None and (type(fg) is not int or fg <= 0):
                            raise ValueError("fg_pid")
                        api.idle.report(v, fg)
                        self._send(204)
                    elif path == "/request":
                        t, subj = body["type"], str(body["subject"])
                        if t not in ("more_time", "wrong_block") or not 0 < len(subj) <= 253 \
                                or "/" in subj or ":" in subj:
                            raise ValueError("bad request")
                        minutes = body.get("minutes")
                        if t == "more_time" and (type(minutes) is not int or not 5 <= minutes <= 120):
                            return self._send(400, {"error": "Số phút phải từ 5 đến 120."})
                        if t == "wrong_block":
                            minutes = None
                        queued = self._run(api.submit_request(t, subj, minutes))
                        self._send(200, {"ok": True, "queued": queued})
                    elif path == "/uninstall":
                        self._send(200, self._run(api.uninstall(str(body["parent_password"]))))
                    else:
                        self._send(404, {"error": "not found"})
                except (ValueError, KeyError, TypeError):
                    self._send(400, {"error": "bad request"})
                except Exception:
                    self._send(500, {"error": "internal"})

        self._httpd = ThreadingHTTPServer(("127.0.0.1", port), H)
        self._httpd.daemon_threads = True
        self.port = self._httpd.server_address[1]
        self._thread = threading.Thread(target=self._httpd.serve_forever, daemon=True)

    def start(self) -> None:
        self._thread.start()

    def stop(self) -> None:
        self._httpd.shutdown()
        self._httpd.server_close()
