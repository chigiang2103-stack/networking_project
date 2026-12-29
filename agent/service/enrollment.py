import hashlib

from ogk_core.clock import TrustedClock

from .adapter import WinAdapter
from .api_client import ApiClient, parse_utc
from .config import AgentConfig
from .notices import AuditOutbox, NoticeQueue
from .policy_manager import PolicyManager
from .store import Store


def fingerprint(machine_guid: str) -> str:
    return hashlib.sha256((machine_guid + "ogk-fp-v1").encode()).hexdigest()


async def enroll(adapter: WinAdapter, config: AgentConfig, code: str, device_name: str) -> None:
    adapter.secure_data_dir()
    store = Store(adapter)
    api = ApiClient(config, store)
    try:
        d = await api.enroll(code, fingerprint(adapter.machine_guid()), device_name)
        store.forget_pairing()  # only now: a refused code must leave the current rules in place
        store.set_secret("device_id", str(d["device_id"]))
        store.set_secret("refresh_token", d["refresh_token"])
        store.set_secret("policy_pubkey", d["policy_pubkey"])
        server_time = parse_utc(d["server_time"])
        clock = TrustedClock()
        clock.sync(server_time)
        store.set_last_trusted(d["server_time"])
        pol = await api.get_policy()
        pm = PolicyManager(store, clock, f"{config.assets_dir}/default_policy.json",
                           NoticeQueue(), AuditOutbox().add)
        pm.apply(pol["body"], pol["signature"])
    finally:
        await api.aclose()
        store.close()
