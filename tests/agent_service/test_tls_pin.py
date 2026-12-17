import asyncio
import datetime
import http.server
import json
import ssl
import sys
import threading
from pathlib import Path

import httpx
import pytest
import websockets
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
import make_ca  # noqa: E402

from service.api_client import ApiClient, PinMismatch, spki_sha256_of  # noqa: E402
from service.config import AgentConfig  # noqa: E402


def second_cert(out: Path):
    """Another server cert signed by the SAME lab CA (different key -> different SPKI)."""
    ca = x509.load_pem_x509_certificate((out / "ca.pem").read_bytes())
    ca_key = serialization.load_pem_private_key((out / "ca.key").read_bytes(), None)
    key = ec.generate_private_key(ec.SECP256R1())
    old = x509.load_pem_x509_certificate((out / "server.pem").read_bytes())
    now = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(minutes=5)
    cert = (x509.CertificateBuilder().subject_name(old.subject).issuer_name(ca.subject)
            .public_key(key.public_key()).serial_number(x509.random_serial_number())
            .not_valid_before(now).not_valid_after(now + datetime.timedelta(days=30))
            .add_extension(old.extensions.get_extension_for_class(x509.SubjectAlternativeName).value, False)
            .sign(ca_key, hashes.SHA256()))
    (out / "server2.pem").write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    (out / "server2.key").write_bytes(key.private_bytes(
        serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
    return spki_sha256_of(cert.public_bytes(serialization.Encoding.DER))


@pytest.fixture
def lab(tmp_path):
    pin = make_ca.build(tmp_path, "127.0.0.1")
    pin2 = second_cert(tmp_path)
    hits = []

    class H(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            hits.append(self.path)
            body = json.dumps({"version": 1, "body": {}, "signature": "s"}).encode()
            self.send_response(200)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Connection", "close")
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *a):
            pass

    sctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    sctx.load_cert_chain(tmp_path / "server.pem", tmp_path / "server.key")
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
    srv.socket = sctx.wrap_socket(srv.socket, server_side=True)
    srv.daemon_threads = True
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield type("Lab", (), dict(dir=tmp_path, pin=pin, pin2=pin2, hits=hits, sctx=sctx,
                               port=srv.server_address[1]))
    srv.shutdown()
    srv.server_close()


def api_for(lab, store, pin):
    cfg = AgentConfig(f"https://127.0.0.1:{lab.port}", pin, str(lab.dir / "ca.pem"), "d", "a")
    api = ApiClient(cfg, store)
    api.access = "tok"
    return api


def test_correct_pin_request_succeeds(lab, store):
    async def go():
        api = api_for(lab, store, lab.pin)
        try:
            assert (await api.get_policy())["version"] == 1
        finally:
            await api.aclose()
    asyncio.run(asyncio.wait_for(go(), 15))
    assert lab.hits == ["/api/device/policy"]


def test_wrong_pin_server_receives_nothing(lab, store):
    async def go():
        api = api_for(lab, store, "ab" * 32)
        try:
            with pytest.raises(PinMismatch):
                await api.get_policy()
        finally:
            await api.aclose()
    asyncio.run(asyncio.wait_for(go(), 15))
    assert lab.hits == []


def test_pin_checked_again_on_every_new_connection(lab, store):
    async def go():
        api = api_for(lab, store, lab.pin)
        try:
            await api.get_policy()  # connection 1 (server closes it)
            lab.sctx.load_cert_chain(lab.dir / "server2.pem", lab.dir / "server2.key")
            with pytest.raises(PinMismatch):  # same CA, other key
                await api.get_policy()
        finally:
            await api.aclose()
    asyncio.run(asyncio.wait_for(go(), 15))
    assert len(lab.hits) == 1


def test_websocket_pinned(lab, store):
    got = []

    async def handler(ws):
        got.append(await ws.recv())

    async def go(pin):
        sctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        sctx.load_cert_chain(lab.dir / "server.pem", lab.dir / "server.key")
        async with websockets.serve(handler, "127.0.0.1", 0, ssl=sctx) as srv:
            port = srv.sockets[0].getsockname()[1]
            api = api_for(lab, store, pin)
            try:
                async with websockets.connect(f"wss://127.0.0.1:{port}", ssl=api.ssl_context) as ws:
                    await ws.send("hello")
                    await asyncio.sleep(0.1)
            finally:
                await api.aclose()
    asyncio.run(asyncio.wait_for(go(lab.pin), 15))
    assert got == ["hello"]
    got.clear()
    with pytest.raises(Exception):
        asyncio.run(asyncio.wait_for(go("cd" * 32), 15))
    assert got == []
