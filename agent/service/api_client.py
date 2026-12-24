"""HTTPS client to the OGK server: lab-CA-only trust + SPKI pin + token refresh."""
import asyncio
import hashlib
import logging
import ssl
from datetime import datetime

import httpx
from cryptography import x509
from cryptography.hazmat.primitives import serialization

from .config import AgentConfig
from .store import Store


log = logging.getLogger("ogk.api")


class PinMismatch(Exception):
    pass


class ApiError(Exception):
    def __init__(self, status: int, text: str = ""):
        super().__init__(f"HTTP {status}")
        self.status = status


class _PinMixin:
    def _check_pin(self) -> None:
        pin = getattr(self.context, "pin", None)
        if pin is None:
            return
        der = self.getpeercert(binary_form=True)
        if not der or spki_sha256_of(der) != pin.lower():
            raise ssl.SSLError("chứng chỉ máy chủ không khớp mã ghim")

    def do_handshake(self, *a, **k):
        super().do_handshake(*a, **k)
        self._check_pin()  # on the very connection that will carry data, before any byte is sent


class _PinnedSock(_PinMixin, ssl.SSLSocket):
    pass


class _PinnedObj(_PinMixin, ssl.SSLObject):
    pass


class PinnedContext(ssl.SSLContext):
    """Lab-CA-only TLS context that also requires the server SPKI to match `pin` in every handshake."""
    pin: str | None = None
    sslsocket_class = property(lambda self: _PinnedSock)
    sslobject_class = property(lambda self: _PinnedObj)


def build_ssl_context(ca_file: str, pin: str | None = None) -> ssl.SSLContext:
    ctx = PinnedContext(ssl.PROTOCOL_TLS_CLIENT)  # no system store: only the lab CA is trusted
    ctx.load_verify_locations(cafile=ca_file)
    ctx.minimum_version = ssl.TLSVersion.TLSv1_2
    ctx.pin = pin.lower() if pin else None
    return ctx


def spki_sha256_of(cert_der: bytes) -> str:
    spki = x509.load_der_x509_certificate(cert_der).public_key().public_bytes(
        serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo)
    return hashlib.sha256(spki).hexdigest()


def parse_utc(s: str) -> datetime:
    return datetime.fromisoformat(s.replace("Z", "")).replace(tzinfo=None)


class ApiClient:
    def __init__(self, config: AgentConfig, store: Store, client: httpx.AsyncClient | None = None,
                 pin_check=None):
        self.config, self.store = config, store
        self.access: str | None = None
        self.revoked = False
        self._lock = asyncio.Lock()
        if client is None:
            self._ctx = build_ssl_context(config.ca_file, config.spki_sha256)
            self._client = httpx.AsyncClient(base_url=config.server_url, verify=self._ctx, timeout=10,
                                             trust_env=False)
        else:  # injected client (tests) brings its own transport
            self._ctx, self._client = None, client
        self._pin_check = pin_check  # optional extra hook for tests

    @property
    def ssl_context(self):
        return self._ctx

    async def aclose(self) -> None:
        await self._client.aclose()

    async def ensure_pin(self) -> None:
        """The pin itself is enforced inside every TLS handshake (PinnedContext); this only runs a test hook."""
        if self._pin_check is not None:
            await self._pin_check()

    async def _send(self, method: str, path: str, body=None, auth=True) -> httpx.Response:
        await self.ensure_pin()
        headers = {"Authorization": f"Bearer {self.access}"} if auth and self.access else {}
        try:
            return await self._client.request(method, path, json=body, headers=headers)
        except httpx.TransportError as e:
            if "mã ghim" in str(e):
                raise PinMismatch(str(e)) from e
            raise

    async def refresh(self) -> bool:
        """Rotate tokens; False (and revoked=True) when the server refuses the refresh token."""
        async with self._lock:
            rt = self.store.get_secret("refresh_token")
            if not rt:
                self.revoked = True
                return False
            try:
                r = await self._send("POST", "/api/device/token/refresh", {"refresh_token": rt}, auth=False)
            except httpx.TransportError:
                # if the server rotated but the reply was lost, next round's retry with the same token is
                # accepted: the server only treats it as a reuse once the new access token has been used
                log.warning("refresh request failed on the network; will try again next round")
                raise
            if r.status_code == 200:
                d = r.json()
                self.store.set_secret("refresh_token", d["refresh_token"])  # saved before the pair is ever used
                self.access = d["access_token"]
                return True
            if r.status_code in (400, 401, 403):
                self.revoked = True
                return False
            raise ApiError(r.status_code)

    async def _call(self, method: str, path: str, body=None) -> httpx.Response:
        if self.revoked:
            raise ApiError(401, "revoked")
        if self.access is None and not await self.refresh():
            raise ApiError(401, "revoked")
        r = await self._send(method, path, body)
        if r.status_code == 401:
            if not await self.refresh():
                raise ApiError(401, "revoked")
            r = await self._send(method, path, body)
        return r

    @staticmethod
    def _ok(r: httpx.Response) -> httpx.Response:
        if r.status_code >= 400:
            raise ApiError(r.status_code)
        return r

    async def enroll(self, code: str, fp_hash: str, device_name: str) -> dict:
        r = await self._send("POST", "/api/enroll",
                             {"code": code, "fp_hash": fp_hash, "device_name": device_name}, auth=False)
        d = self._ok(r).json()
        self.access = d["access_token"]
        return d

    async def heartbeat(self, hb: dict) -> dict:
        return self._ok(await self._call("POST", "/api/device/heartbeat", hb)).json()

    async def get_policy(self) -> dict:
        return self._ok(await self._call("GET", "/api/device/policy")).json()

    async def post_events(self, events: list[dict]) -> dict:
        return self._ok(await self._call("POST", "/api/device/events", {"events": events})).json()

    async def post_request(self, type: str, subject: str, minutes: int | None) -> dict:
        return self._ok(await self._call("POST", "/api/device/requests",
                                         {"type": type, "subject": subject, "minutes": minutes})).json()

    async def post_audit(self, action: str, detail: dict) -> None:
        self._ok(await self._call("POST", "/api/device/audit", {"action": action, "detail": detail}))

    async def kid_link(self) -> str:
        return self._ok(await self._call("POST", "/api/device/kid-link")).json()["url"]

    async def uninstall(self, parent_password: str) -> dict:
        r = await self._call("POST", "/api/device/uninstall", {"parent_password": parent_password})
        if r.status_code == 403:
            return {"ok": False}
        if r.status_code in (423, 429):
            return {"ok": False, "message": "Đã nhập sai nhiều lần. Hãy thử lại sau 15 phút."}
        return self._ok(r).json()
