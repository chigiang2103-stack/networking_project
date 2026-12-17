import asyncio
import json

import websockets

from ogk_core.screentime import ScreenTime
from service.commands import CommandHandler
from service.config import AgentConfig
from service.ws_client import WsClient


class FakeApi:
    ssl_context = None
    revoked = False

    def __init__(self):
        self.access = "tok1"
        self.refreshes = 0

    async def ensure_pin(self):
        pass

    async def refresh(self):
        self.refreshes += 1
        self.access = "tok2"
        return True


def test_ws_commands_ack_policy_changed_and_reconnect_after_4401(store, events):
    got = {"msgs": [], "acks": [], "policy": 0, "conns": 0}

    async def server(ws):
        got["conns"] += 1
        got["msgs"].append(json.loads(await ws.recv()))
        if got["conns"] == 1:
            await ws.close(4401)
            return
        await ws.send(json.dumps({"cmd_id": 9, "type": "lock_now"}))
        await ws.send(json.dumps({"type": "policy_changed", "version": 4}))
        got["acks"].append(json.loads(await ws.recv()))
        await asyncio.sleep(0.05)

    async def go():
        async with websockets.serve(server, "127.0.0.1", 0) as srv:
            port = srv.sockets[0].getsockname()[1]
            cmds = CommandHandler(store, ScreenTime(), events)
            api = FakeApi()

            async def changed():
                got["policy"] += 1

            async def fast(_):
                await asyncio.sleep(0.01)
            c = WsClient(AgentConfig(f"http://127.0.0.1:{port}", "00", "", "", ""), api, cmds, changed,
                         sleep=fast)
            t = asyncio.create_task(c.run())
            for _ in range(100):
                if got["acks"] and got["policy"]:
                    break
                await asyncio.sleep(0.02)
            t.cancel()
            return cmds
    cmds = asyncio.run(go())
    assert got["msgs"][0] == {"token": "tok1"} and got["msgs"][1] == {"token": "tok2"}
    assert got["acks"] == [{"ack": 9}] and got["policy"] >= 1 and cmds.force_locked


def test_backoff_resets_only_after_stable_session(store, events):
    from service.ws_client import WsClient as W
    sleeps, clock = [], {"t": 0.0}

    class Conn:
        def __init__(self, life):
            self.life = life

        async def __aenter__(self):
            clock["t"] += self.life
            return self

        async def __aexit__(self, *a):
            return False

        async def send(self, m):
            pass

        close_code = 1000

        def __aiter__(self):
            return self

        async def __anext__(self):
            raise StopAsyncIteration

    lives = iter([1, 1, 1, 40, 1])

    async def sleep(d):
        sleeps.append(round(d, 2))
        if len(sleeps) >= 5:
            raise asyncio.CancelledError

    async def go():
        c = W(AgentConfig("http://127.0.0.1:1", "00", "", "", ""), FakeApi(), None, None,
              connect=lambda url, **k: Conn(next(lives)), sleep=sleep, rng=lambda: 0.5,
              monotonic=lambda: clock["t"])
        try:
            await c.run()
        except asyncio.CancelledError:
            pass
    asyncio.run(asyncio.wait_for(go(), 10))
    assert sleeps == [1.0, 2.0, 4.0, 1.0, 2.0]
