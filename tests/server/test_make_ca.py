import hashlib
import importlib.util
import ipaddress
import stat
from pathlib import Path

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec

_spec = importlib.util.spec_from_file_location(
    "make_ca", Path(__file__).resolve().parents[2] / "scripts" / "make_ca.py")
make_ca = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(make_ca)


def test_make_ca_chain_san_and_pin(tmp_path):
    pin = make_ca.build(tmp_path, "192.168.1.10")
    ca = x509.load_pem_x509_certificate((tmp_path / "ca.pem").read_bytes())
    srv = x509.load_pem_x509_certificate((tmp_path / "server.pem").read_bytes())
    ca.public_key().verify(srv.signature, srv.tbs_certificate_bytes, ec.ECDSA(hashes.SHA256()))
    assert srv.issuer == ca.subject
    san = srv.extensions.get_extension_for_class(x509.SubjectAlternativeName).value
    assert "ogk.lab" in san.get_values_for_type(x509.DNSName)
    assert ipaddress.ip_address("192.168.1.10") in san.get_values_for_type(x509.IPAddress)
    spki = srv.public_key().public_bytes(serialization.Encoding.DER,
                                         serialization.PublicFormat.SubjectPublicKeyInfo)
    assert pin == hashlib.sha256(spki).hexdigest()
    assert (ca.not_valid_after_utc - ca.not_valid_before_utc).days == 730
    assert (srv.not_valid_after_utc - srv.not_valid_before_utc).days == 365
    for k in ("ca.key", "server.key"):
        assert stat.S_IMODE((tmp_path / k).stat().st_mode) == 0o600
