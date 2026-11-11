import asyncio

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from .. import models as m
from ..clock import utcnow
from ..security import tokens
from ..services import commands


class Hub:
    """device_id -> live WebSocket (one per device; a newer connection replaces the older)."""

    def __init__(self) -> None:
        self._conns: dict[int, WebSocket] = {}

    def register(self, device_id: int, ws: WebSocket) -> None:
        self._conns[device_id] = ws

    def unregister(self, device_id: int, ws: WebSocket) -> None:
        if self._conns.get(device_id) is ws:
            del self._conns[device_id]

    async def send(self, device_id: int, msg: dict) -> bool:
        ws = self._conns.get(device_id)
        if ws is None:
            return False
        try:
            await ws.send_json(msg)
            return True
        except Exception:
            self.unregister(device_id, ws)
            return False

    async def close(self, device_id: int, code: int = 4401) -> None:
        ws = self._conns.pop(device_id, None)
        if ws is not None:
            try:
                await ws.close(code)
            except Exception:
                pass


router = APIRouter()


def _authenticate(app, token: str) -> int | None:
    try:
        claims = tokens.verify(app.state.settings.jwt_sk, token, "device")
    except tokens.TokenError:
        return None
    with app.state.SessionLocal() as db:
        dev = db.get(m.Device, int(claims["sub"]))
        return dev.id if dev is not None and dev.revoked_at is None else None


@router.websocket("/ws/device")
async def ws_device(ws: WebSocket):
    await ws.accept()
    app = ws.app
    try:
        first = await asyncio.wait_for(ws.receive_json(), timeout=10)
        device_id = _authenticate(app, first["token"]) if isinstance(first, dict) else None
    except (asyncio.TimeoutError, WebSocketDisconnect, ValueError, KeyError, TypeError):
        device_id = None
    if device_id is None:
        await ws.close(4401)
        return
    hub: Hub = app.state.hub
    hub.register(device_id, ws)
    try:
        while True:
            msg = await ws.receive_json()
            if isinstance(msg, dict) and isinstance(msg.get("ack"), int):
                # shortcut: session SQLAlchemy sync trong async endpoint chặn event loop vài ms; chấp nhận với SQLite một tiến trình.
                with app.state.SessionLocal() as db:
                    commands.ack(db, device_id, msg["ack"], utcnow())
    except (WebSocketDisconnect, RuntimeError, ValueError):
        pass
    finally:
        hub.unregister(device_id, ws)
