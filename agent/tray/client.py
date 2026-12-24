"""Client của Local API do service OGK cung cấp (chỉ dùng thư viện chuẩn)."""
import json
import os
import urllib.error
import urllib.request

BASE_URL = "http://127.0.0.1:47600"
TOKEN_PATH = os.path.join(os.environ.get("ProgramData", r"C:\ProgramData"), "OGK", "tray.token")


class LocalApiError(Exception):
    """Local API không trả lời hoặc trả lỗi; tray xử lý bằng cách thử lại."""

    def __init__(self, message: str, status: int | None = None):
        super().__init__(message)
        self.status = status


def read_token(path: str = TOKEN_PATH) -> str:
    try:
        with open(path, encoding="ascii") as f:
            return f.read().strip()
    except OSError:
        return ""


class LocalClient:
    def __init__(self, base_url: str, token: str):
        self.base_url = base_url.rstrip("/")
        self.token = token

    def _call(self, method: str, path: str, body: dict | None = None, timeout: float = 5):
        data = None if body is None else json.dumps(body).encode()
        req = urllib.request.Request(self.base_url + path, data=data, method=method,
                                     headers={"X-OGK-Local": self.token,
                                              "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                raw = r.read()
                return json.loads(raw) if raw else None
        except urllib.error.HTTPError as e:
            raise LocalApiError(f"HTTP {e.code} on {path}", e.code) from None
        except (OSError, ValueError) as e:  # URLError, timeout, ConnectionRefused, JSON hỏng
            raise LocalApiError(f"{path}: {e}") from None

    def status(self) -> dict:
        return self._call("GET", "/status")

    def idle(self, idle_sec: float, fg_pid: int | None = None) -> None:
        self._call("POST", "/idle", {"idle_sec": idle_sec, "fg_pid": fg_pid})

    def notices(self, wait: int = 25) -> list[dict]:
        return (self._call("GET", f"/notices?wait={wait}", timeout=wait + 10) or {}).get("notices", [])

    def request(self, type: str, subject: str, minutes: int | None = None) -> dict:
        return self._call("POST", "/request", {"type": type, "subject": subject, "minutes": minutes})

    def kid_link(self) -> str | None:
        """URL trang /kid; None khi service báo offline (503)."""
        try:
            return self._call("GET", "/kid-link")["url"]
        except LocalApiError as e:
            if e.status == 503:
                return None
            raise

    def uninstall(self, parent_password: str) -> dict:
        return self._call("POST", "/uninstall", {"parent_password": parent_password}, timeout=60)
