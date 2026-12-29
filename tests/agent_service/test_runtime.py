import asyncio
import json
import threading
import time
import urllib.request

import pytest

from service.config import AgentConfig
from service.notices import NoticeQueue
from service.runtime import AgentRuntime
from service.store import Store


def cfg(adapter, tmp_path):
    (tmp_path / "default_policy.json").write_text(open("data/default_policy.json").read())
    (tmp_path / "categories.csv").write_text(open("data/categories.csv").read())
    # ca_file is only read for enrolled devices; point at a real (any) PEM
    return AgentConfig("https://127.0.0.1:1", "00", str(tmp_path / "ca.pem"), adapter.data_dir(),
                       str(tmp_path), dns_port=0, local_port=0)


def get(port, path, tok):
    req = urllib.request.Request(f"http://127.0.0.1:{port}{path}", headers={"X-OGK-Local": tok})
    return json.loads(urllib.request.urlopen(req, timeout=3).read())


def drive(rt, check):
    async def main():
        t = asyncio.create_task(rt.run())
        await asyncio.sleep(0.3)
        await asyncio.get_running_loop().run_in_executor(None, check)
        threading.Thread(target=rt.request_stop).start()
        await asyncio.wait_for(t, 5)
    asyncio.run(main())


def test_unenrolled_runs_local_api_only(adapter, tmp_path):
    rt = AgentRuntime(adapter, cfg(adapter, tmp_path), tray_interval=0.05)
    seen = {}

    def check():
        # local_port=0: find it via the server object is awkward, so read notices through the adapter token only
        seen["token"] = adapter.tray_token
    drive(rt, check)
    assert seen["token"] and ("set_dns", "Wi-Fi", ["127.0.0.1"]) not in adapter.calls
    assert any(c[0] == "start_tray" for c in adapter.calls)


def _enrolled(adapter, tmp_path):
    ca = tmp_path / "ca.pem"
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.x509.oid import NameOID
    import datetime
    k = ec.generate_private_key(ec.SECP256R1())
    n = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "ca")])
    now = datetime.datetime(2026, 1, 1)
    c = (x509.CertificateBuilder().subject_name(n).issuer_name(n).public_key(k.public_key()).serial_number(1)
         .not_valid_before(now).not_valid_after(now + datetime.timedelta(days=5)).sign(k, hashes.SHA256()))
    ca.write_bytes(c.public_bytes(serialization.Encoding.PEM))
    s = Store(adapter)
    s.set_secret("device_id", "1")
    s.close()


def test_enrolled_applies_dns_and_restores_on_stop(adapter, tmp_path):
    _enrolled(adapter, tmp_path)
    rt = AgentRuntime(adapter, cfg(adapter, tmp_path), sync_interval=0.05, tray_interval=0.05)
    seen = {}

    def check():
        seen["dns"] = dict(adapter.dns)
    drive(rt, check)
    assert seen["dns"] == {"Wi-Fi": ["127.0.0.1"]}
    assert adapter.dns == {"Wi-Fi": ["192.0.2.53"]} and not adapter.firewall


def test_filter_turns_on_when_the_network_comes_up_after_the_service(adapter, tmp_path, monkeypatch):
    _enrolled(adapter, tmp_path)
    said = []
    monkeypatch.setattr(NoticeQueue, "push", lambda self, kind, title, *a, **k: said.append(title))
    adapter.dns = {}  # after a reboot the service runs before Wi-Fi is connected
    rt = AgentRuntime(adapter, cfg(adapter, tmp_path), sync_interval=0.05, watchdog_interval=0.05, tray_interval=0.05)
    seen = {}

    def check():
        seen["no_network"] = dict(adapter.dns), adapter.firewall
        adapter.dns = {"Wi-Fi": ["192.0.2.53"]}
        time.sleep(0.5)
        seen["network"] = dict(adapter.dns), adapter.firewall
    drive(rt, check)
    assert seen == {"no_network": ({}, False), "network": ({"Wi-Fi": ["127.0.0.1"]}, True)}
    assert said.count("Chưa bật được lọc tên miền") == 1  # told once, not at every try
    assert adapter.dns == {"Wi-Fi": ["192.0.2.53"]} and not adapter.firewall  # put back on stop


def test_busy_dns_port_leaves_dns_untouched(adapter, tmp_path):
    import dataclasses
    import socket
    _enrolled(adapter, tmp_path)
    blocker = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    blocker.bind(("127.0.0.1", 0))
    c = dataclasses.replace(cfg(adapter, tmp_path), dns_port=blocker.getsockname()[1])
    rt = AgentRuntime(adapter, c, sync_interval=0.05, tray_interval=0.05)
    seen = {}
    drive(rt, lambda: seen.update(dns=dict(adapter.dns)))
    blocker.close()
    assert seen["dns"] == {"Wi-Fi": ["192.0.2.53"]}
    assert not [c for c in adapter.calls if c[0] == "set_dns"]


def test_firewall_failure_restores_dns(adapter, tmp_path):
    _enrolled(adapter, tmp_path)

    def boom(exe):
        raise OSError("firewall")
    adapter.ensure_firewall = boom
    rt = AgentRuntime(adapter, cfg(adapter, tmp_path), sync_interval=0.05, tray_interval=0.05)
    seen = {}
    drive(rt, lambda: seen.update(dns=dict(adapter.dns)))
    assert seen["dns"] == {"Wi-Fi": ["192.0.2.53"]}  # restored right away, not left on 127.0.0.1
    assert adapter.dns == {"Wi-Fi": ["192.0.2.53"]}


def _busy_cfg(adapter, tmp_path):
    import dataclasses
    import socket
    blocker = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    blocker.bind(("127.0.0.1", 0))
    return blocker, dataclasses.replace(cfg(adapter, tmp_path), dns_port=blocker.getsockname()[1])


def test_busy_port_with_crash_record_restores_original_dns(adapter, tmp_path):
    import json
    _enrolled(adapter, tmp_path)
    s = Store(adapter)
    s.set_secret("original_dns", json.dumps({"Wi-Fi": ["192.0.2.53"]}))
    s.close()
    adapter.dns = {"Wi-Fi": ["127.0.0.1"]}  # previous run crashed with DNS on the agent
    blocker, c = _busy_cfg(adapter, tmp_path)
    drive(AgentRuntime(adapter, c, sync_interval=0.05, tray_interval=0.05), lambda: None)
    blocker.close()
    assert adapter.dns == {"Wi-Fi": ["192.0.2.53"]}
    s = Store(adapter)
    assert s.get_secret("original_dns") == ""
    s.close()


def test_busy_port_without_record_touches_no_dns(adapter, tmp_path):
    _enrolled(adapter, tmp_path)
    blocker, c = _busy_cfg(adapter, tmp_path)
    drive(AgentRuntime(adapter, c, sync_interval=0.05, tray_interval=0.05), lambda: None)
    blocker.close()
    assert adapter.dns == {"Wi-Fi": ["192.0.2.53"]}
    assert not [x for x in adapter.calls if x[0] == "set_dns"]
    assert ("remove_firewall",) in adapter.calls  # OGK-only cleanup always runs (spec rule 3)
    s = Store(adapter)
    assert s.get_secret("original_dns") is None
    s.close()
