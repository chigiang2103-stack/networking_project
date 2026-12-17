import logging
import os
from datetime import datetime

from ogk_core import policy as core_policy

from .store import Store

log = logging.getLogger("ogk.policy")


def _iso(dt) -> str:
    return dt.isoformat(timespec="seconds") + "Z"


class PolicyManager:
    def __init__(self, store: Store, clock, default_path: str, notices, audit):
        self._store, self._clock, self._notices, self._audit = store, clock, notices, audit
        self._default = core_policy.load_default(default_path)
        self._fallback_announced = False
        self.fallback = False
        cached = store.load_policy()
        self._body = cached[1] if cached else None
        self._signature = cached[2] if cached else None
        self._confirmed = datetime.fromisoformat(cached[3].replace("Z", "")) if cached else None

    @property
    def version(self) -> int:
        return self._body.get("version", 0) if self._body else 0

    def apply(self, body: dict, signature: str) -> bool:
        """Verify and adopt a new policy; a rejected one is only logged locally (spec 3.2)."""
        pubkey = self._store.get_secret("policy_pubkey")
        child_id = self._store.get_secret("child_id")
        try:
            if pubkey is None:
                raise core_policy.PolicyRejected("chưa có khóa công khai")
            # First policy: child_id is learnt from a body whose signature verifies, then pinned.
            cid = int(child_id) if child_id else body.get("child_id")
            core_policy.accept(body, signature, pubkey, cid, self.version)
        except core_policy.PolicyRejected as e:
            log.warning("chính sách bị từ chối: %s", e)
            return False
        self._store.set_secret("child_id", str(body["child_id"]))
        now = self._clock.now()
        self._store.save_policy(body["version"], body, signature, _iso(now))
        self._body, self._signature, self._confirmed = body, signature, now
        self._fallback_announced = False
        return True

    def confirm(self) -> None:
        """The server (over the pinned channel) says the cached version is still the latest: the 7 days
        restart, so rules nobody edits do not expire on a machine that is online."""
        self._confirmed = self._clock.now()
        self._store.confirm_policy(_iso(self._confirmed))
        self._fallback_announced = False

    def effective(self) -> dict:
        body, fallback = core_policy.effective(self._body, self._clock.now(), self._default, self._confirmed)
        if fallback and not self._fallback_announced:
            self._fallback_announced = True
            self._notices.push(
                "fallback", "Đang dùng luật mặc định",
                "Máy chưa nhận được luật mới từ Bố/Mẹ nên tạm dùng luật mặc định. "
                "Khi có mạng lại, luật của Bố/Mẹ sẽ được cập nhật.")
            self._audit("policy_fallback", {})
        self.fallback = fallback
        return body

    @property
    def author(self) -> str:
        return self.effective().get("author", "")
