import socket
import ssl
import sys
import threading

import pytest

import os
sys.path.insert(0, os.path.dirname(__file__))
from harness import make_ca  # noqa: E402
from service.api_client import build_ssl_context  # noqa: E402


@pytest.mark.xfail(strict=True, condition=sys.version_info >= (3, 13),
                   reason="BUG scripts/make_ca.py: CA has no SubjectKeyIdentifier and leaf no AuthorityKeyIdentifier; "
                          "Python >= 3.13 strict X509 verification rejects the chain, so the agent cannot connect")
def test_agent_ssl_context_trusts_cert_made_by_make_ca(tmp_path):
    make_ca.build(tmp_path, "127.0.0.1")
    srv_ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    srv_ctx.load_cert_chain(tmp_path / "server.pem", tmp_path / "server.key")
    lsn = socket.socket()
    lsn.bind(("127.0.0.1", 0))
    lsn.listen(1)
    lsn.settimeout(5)

    def serve():
        try:
            c, _ = lsn.accept()
            with srv_ctx.wrap_socket(c, server_side=True):
                pass
        except (OSError, ssl.SSLError):
            pass
    t = threading.Thread(target=serve, daemon=True)
    t.start()
    ctx = build_ssl_context(str(tmp_path / "ca.pem"))
    try:
        with socket.create_connection(lsn.getsockname(), timeout=5) as raw:
            with ctx.wrap_socket(raw, server_hostname="127.0.0.1"):
                pass
    finally:
        t.join(5)
        lsn.close()
