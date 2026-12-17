import time

from fastapi import HTTPException, Request


class TokenBucket:
    # shortcut: bucket trong RAM chỉ đúng với 1 tiến trình Uvicorn; chuyển sang bảng DB nếu chạy nhiều worker.
    def __init__(self, capacity: int, per_seconds: float):
        self.capacity = capacity
        self.rate = capacity / per_seconds
        self._state: dict[str, tuple[float, float]] = {}

    def allow(self, key: str, now: float | None = None) -> bool:
        now = time.monotonic() if now is None else now
        tokens, last = self._state.get(key, (float(self.capacity), now))
        tokens = min(self.capacity, tokens + (now - last) * self.rate)
        ok = tokens >= 1
        self._state[key] = (tokens - 1 if ok else tokens, now)
        return ok


def limit_auth(request: Request) -> None:
    host = request.client.host if request.client else "unknown"
    if not request.app.state.auth_bucket.allow(host):
        raise HTTPException(429, "Quá nhiều yêu cầu, thử lại sau")
