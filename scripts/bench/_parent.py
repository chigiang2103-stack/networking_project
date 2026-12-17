"""Phiên phụ huynh dùng chung cho policy_latency.py và command_latency.py (đăng nhập, CSRF, CA phòng lab)."""
import getpass
import os
import ssl

import httpx


class ParentSession:
    def __init__(self, base_url: str, ca: str, email: str):
        pw = os.environ.get("OGK_PARENT_PASSWORD") or getpass.getpass(f"Mật khẩu của {email}: ")
        # PROTOCOL_TLS_CLIENT như agent; create_default_context bật kiểm tra chặt mà chứng chỉ của make_ca.py không đáp ứng
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        ctx.load_verify_locations(cafile=ca)
        self.base = base_url.rstrip("/")
        self.http = httpx.Client(base_url=self.base, verify=ctx, timeout=15, headers={"Origin": self.base})
        r = self.http.post("/api/auth/login", json={"email": email, "password": pw})
        r.raise_for_status()
        self.http.headers["X-CSRF-Token"] = r.json()["csrf_token"]

    def device(self, child_id: int, device_id: int) -> dict:
        r = self.http.get(f"/api/children/{child_id}/devices")
        r.raise_for_status()
        return next(d for d in r.json() if d["id"] == device_id)
