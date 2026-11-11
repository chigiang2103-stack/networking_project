"""Integration harness: real server (uvicorn+TLS, lab CA, SQLite file) + real agent service logic."""
import asyncio
import importlib.util
import json
import os
import shutil
import socket
import ssl
import sys
import threading
import time
from pathlib import Path

import httpx
import pytest
import uvicorn

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tests" / "agent_service"))  # FakeWinAdapter

from fake_adapter import FakeWinAdapter  # noqa: E402

from app import models as m  # noqa: E402,F401
from app.config import Settings  # noqa: E402
from app.db import Base  # noqa: E402
from app.main import create_app  # noqa: E402
from app.services import accounts  # noqa: E402
from ogk_core.clock import TrustedClock  # noqa: E402
from ogk_core.domain_rules import load_categories  # noqa: E402
from ogk_core.screentime import ScreenTime  # noqa: E402
from service.api_client import ApiClient  # noqa: E402
from service.commands import CommandHandler  # noqa: E402
from service.config import AgentConfig  # noqa: E402
from service.dns_proxy import DnsProxy  # noqa: E402
from service.enforcer import Enforcer, IdleTracker  # noqa: E402
from service.enrollment import enroll  # noqa: E402
from service.events import EventLog  # noqa: E402
from service.notices import AuditOutbox, NoticeQueue  # noqa: E402
from service.policy_manager import PolicyManager  # noqa: E402
from service.store import Store  # noqa: E402
from service.sync import SyncLoop  # noqa: E402
from service.ws_client import WsClient  # noqa: E402

_spec = importlib.util.spec_from_file_location("make_ca", ROOT / "scripts" / "make_ca.py")
make_ca = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(make_ca)

EMAIL, PASSWORD = "ph@ogk.lab", "mat-khau-demo-1"


def wait_for(pred, timeout=5.0, step=0.02):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if pred():
            return True
        time.sleep(step)
    return False


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def add_aki(certs: Path) -> None:
    """Python >= 3.13 verifies strictly and rejects a leaf without Authority/Subject Key Identifier, which
    scripts/make_ca.py does not add (reported as a product bug). Re-issue CA and leaf (same keys, same SPKI pin) with SKI/AKI."""
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    ca = x509.load_pem_x509_certificate((certs / "ca.pem").read_bytes())
    ca_key = serialization.load_pem_private_key((certs / "ca.key").read_bytes(), None)
    nb = x509.CertificateBuilder().subject_name(ca.subject).issuer_name(ca.subject).public_key(ca.public_key())
    nb = nb.serial_number(ca.serial_number).not_valid_before(ca.not_valid_before_utc)
    nb = nb.not_valid_after(ca.not_valid_after_utc)
    for ext in ca.extensions:
        nb = nb.add_extension(ext.value, ext.critical)
    nb = nb.add_extension(x509.SubjectKeyIdentifier.from_public_key(ca.public_key()), False)
    ca = nb.sign(ca_key, hashes.SHA256())
    (certs / "ca.pem").write_bytes(ca.public_bytes(serialization.Encoding.PEM))
    leaf = x509.load_pem_x509_certificate((certs / "server.pem").read_bytes())
    b = (x509.CertificateBuilder().subject_name(leaf.subject).issuer_name(ca.subject)
         .public_key(leaf.public_key()).serial_number(leaf.serial_number)
         .not_valid_before(leaf.not_valid_before_utc).not_valid_after(leaf.not_valid_after_utc))
    for ext in leaf.extensions:
        b = b.add_extension(ext.value, ext.critical)
    b = b.add_extension(x509.AuthorityKeyIdentifier.from_issuer_public_key(ca.public_key()), False)
    (certs / "server.pem").write_bytes(b.sign(ca_key, hashes.SHA256()).public_bytes(serialization.Encoding.PEM))


class Server:
    def __init__(self, tmp: Path):
        self.port = _free_port()
        self.url = f"https://127.0.0.1:{self.port}"
        self.certs = tmp / "certs"
        self.pin = make_ca.build(self.certs, "127.0.0.1")
        add_aki(self.certs)
        self.ca = str(self.certs / "ca.pem")
        self.settings = Settings(db_url=f"sqlite:///{tmp / 'server.db'}", origin=self.url,
                                 policy_sk=os.urandom(32), jwt_sk=os.urandom(32),
                                 data_key=os.urandom(32), run_jobs=False)
        self.app = create_app(self.settings)
        Base.metadata.create_all(self.app.state.SessionLocal.kw["bind"])
        self._uv = uvicorn.Server(uvicorn.Config(
            self.app, host="127.0.0.1", port=self.port, log_level="warning",
            ssl_keyfile=str(self.certs / "server.key"), ssl_certfile=str(self.certs / "server.pem")))
        self._t = threading.Thread(target=self._uv.run, daemon=True)

    def start(self):
        self._t.start()
        assert wait_for(lambda: self._uv.started, 10), "server did not start"

    def stop(self):
        self._uv.should_exit = True
        self._t.join(10)

    def db(self):
        return self.app.state.SessionLocal()


class Parent:
    """Parent side over real HTTPS (cookie + CSRF + Origin like the dashboard)."""

    def __init__(self, server: Server):
        self.s = server
        with server.db() as db:
            accounts.create_parent(db, EMAIL, PASSWORD)
        self.http = httpx.Client(base_url=server.url, verify=ssl.create_default_context(cafile=server.ca), timeout=10,
                                 headers={"Origin": server.url})
        r = self.http.post("/api/auth/login", json={"email": EMAIL, "password": PASSWORD})
        assert r.status_code == 200, r.text
        self.http.headers["X-CSRF-Token"] = r.json()["csrf_token"]
        r = self.http.post("/api/children", json={"nickname": "An", "birth_year": 2017})
        assert r.status_code == 201, r.text
        self.child_id = r.json()["id"]

    def code(self) -> str:
        r = self.http.post(f"/api/children/{self.child_id}/enroll-codes", json={"guardian_confirmed": True})
        assert r.status_code in (200, 201), r.text
        return r.json()["code"]

    def put_policy(self, **domains) -> dict:
        """New policy version: whole day allowed (so tests do not depend on wall-clock hours)."""
        cur = self.http.get(f"/api/children/{self.child_id}/policy").json()
        body = json.loads((ROOT / "data" / "default_policy.json").read_text())
        body["schedule"] = ["1" * 48] * 7
        body["domains"].update(domains)
        r = self.http.put(f"/api/children/{self.child_id}/policy", json={**body, "base_version": cur["version"]})
        assert r.status_code == 200, r.text
        return r.json()

    def devices(self) -> list[dict]:
        return self.http.get(f"/api/children/{self.child_id}/devices").json()

    def command(self, device_id: int, type: str, minutes=None) -> dict:
        r = self.http.post(f"/api/devices/{device_id}/commands", json={"type": type, "minutes": minutes})
        assert r.status_code == 200, r.text
        return r.json()


class Agent:
    """The real agent service components wired like AgentRuntime, minus netguard, on a background loop."""

    def __init__(self, server: Server, tmp: Path, *, ws=True, dns=False, upstreams=None,
                 sync_interval=30.0, enf_interval=0.1):
        (tmp / "agent-data").mkdir()
        self.server, self.adapter = server, FakeWinAdapter(str(tmp / "agent-data"))
        assets = tmp / "assets"
        assets.mkdir()
        for f in ("default_policy.json", "categories.csv"):
            shutil.copy(ROOT / "data" / f, assets / f)
        self.cfg = AgentConfig(server.url, server.pin, server.ca, self.adapter.data_dir(), str(assets), dns_port=0)
        self.use_ws, self.use_dns, self.upstreams = ws, dns, upstreams or []
        self.sync_interval, self.enf_interval = sync_interval, enf_interval
        self.offline = False
        self.handled: list[int] = []  # cmd_ids whose handle() returned True
        self.loop: asyncio.AbstractEventLoop | None = None
        self._t: threading.Thread | None = None
        self._stop: asyncio.Event | None = None
        self.ready = threading.Event()
        self.error: BaseException | None = None

    def enroll(self, code: str):
        asyncio.run(enroll(self.adapter, self.cfg, code, "PC-An"))

    def start(self):
        self._t = threading.Thread(target=lambda: asyncio.run(self._main()), daemon=True)
        self._t.start()
        assert self.ready.wait(10), f"agent did not start: {self.error!r}"

    def stop(self):
        if self.loop and self._stop:
            self.loop.call_soon_threadsafe(self._stop.set)
        if self._t:
            self._t.join(10)

    def call(self, coro, timeout=10):
        return asyncio.run_coroutine_threadsafe(coro, self.loop).result(timeout)

    async def _main(self):
        self.loop, self._stop = asyncio.get_running_loop(), asyncio.Event()
        tasks = []
        try:
            cfg, a = self.cfg, self.adapter
            self.store = store = Store(a)
            self.notices, self.outbox = NoticeQueue(), AuditOutbox()
            self.clock = TrustedClock()
            self.events = EventLog(store, self.clock)
            self.st = ScreenTime()
            self.pm = PolicyManager(store, self.clock, os.path.join(cfg.assets_dir, "default_policy.json"),
                                    self.notices, self.outbox.add)
            self.cmds = CommandHandler(store, self.st, self.events)
            real_handle = self.cmds.handle

            def handle(cmd):
                ok = real_handle(cmd)
                if ok:
                    self.handled.append(cmd["cmd_id"])
                return ok
            self.cmds.handle = handle
            self.api = ApiClient(cfg, store)
            real_send = self.api._send

            async def send(*args, **kw):
                if self.offline:
                    raise httpx.ConnectError("offline (test)")
                return await real_send(*args, **kw)
            self.api._send = send
            self.enf = Enforcer(a, self.pm, self.st, self.cmds, self.events, self.notices, store,
                                self.clock, IdleTracker())
            self.sync = SyncLoop(self.api, store, self.clock, self.pm, self.cmds, self.notices, self.outbox,
                                 self.st, self.events, state_fn=self.enf.heartbeat_state,
                                 interval=self.sync_interval)
            self.wsc = WsClient(cfg, self.api, self.cmds, self.sync.sync_policy)
            self.categories = load_categories(os.path.join(cfg.assets_dir, "categories.csv"))
            self.dns = None
            if self.use_dns:
                self.dns = DnsProxy(self.pm, self.categories, self.events, self.notices, self.upstreams,
                                    port=0, clock=self.clock)
                await self.dns.start()
            tasks = [asyncio.create_task(self.enf.run(self.enf_interval)), asyncio.create_task(self.sync.run())]
            if self.use_ws:
                tasks.append(asyncio.create_task(self.wsc.run()))
            self.ready.set()
            await self._stop.wait()
        except BaseException as e:  # surfaced by start()
            self.error = e
            raise
        finally:
            for t in tasks:
                t.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
            if self.dns:
                await self.dns.stop()
            if getattr(self, "api", None):
                await self.api.aclose()
            if getattr(self, "store", None):
                self.store.close()


