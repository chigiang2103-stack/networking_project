"""Mô phỏng trên Mac/Linux các phép đo chưa làm được trên Windows (mã agent và máy chủ thật, lớp Windows giả lập).

Dùng: .venv/bin/python scripts/bench/mo_phong.py <kich_ban> [--out docs/so_lieu]
  lenh       độ trễ đổi luật và lệnh khẩn, 30 mẫu mỗi loại
  khung_gio  từ lúc hết khung giờ tới lúc khóa, 30 mẫu, có tài khoản thường thứ hai
  dong_ho    lùi đồng hồ máy 3 giờ; đếm tên miền VPN và DoH bị chặn
  dns        từ lúc DNS bị đổi tới lúc agent đặt lại, 30 mẫu
  mat_mang   cắt mạng 10 phút rồi nối lại, 8 agent
  may_chu    tắt máy chủ 2 phút rồi bật lại, 8 agent
  tat_agent  kill -9 agent 10 lần, chờ 5 giây như Service Recovery rồi chạy lại
Chu kỳ giữ như bản thật: ép luật 1 giây, nhịp tim 60 giây, canh DNS 30 giây.
Đây KHÔNG phải số đo trên Windows: khi đưa vào báo cáo phải ghi là mô phỏng.
"""
import argparse
import asyncio
import json
import os
import random
import signal
import socket
import subprocess
import sys
import tempfile
import threading
import time
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
for p in ("server", "agent", "tests/integration", "tests/agent_service", "scripts/bench"):
    sys.path.insert(0, str(ROOT / p))

import stats  # noqa: E402
from ogk_core.clock import _utc_now  # noqa: E402

RNG = random.Random(25)
SLOT_END = 42  # 21:00, giờ Việt Nam


def harness():
    import harness as h
    return h


def report(out: Path, name: str, unit: str, values: list[float]) -> None:
    out.mkdir(parents=True, exist_ok=True)
    stats.write_csv(str(out / f"mo_phong_{name}.csv"), ["mau", unit], [(i, round(v, 4)) for i, v in enumerate(values)])
    stats.print_table(name, unit, values)


def new_agent(h, server, parent, tmp: Path, i: int, **kw):
    """Mỗi agent một trẻ và một máy riêng, để hạn mức không dùng chung."""
    r = parent.http.post("/api/children", json={"nickname": f"An{i}", "birth_year": 2017})
    parent.child_id = r.json()["id"]
    parent.put_policy()  # luật mặc định, giờ nào cũng được dùng
    d = tmp / f"a{i}"
    d.mkdir()
    ag = h.Agent(server, d, sync_interval=60, enf_interval=1.0, guid=f"guid-{i}", **kw)
    ag.enroll(parent.code())
    ag.start()
    ag.wsc.on_policy_changed = ag.sync.on_policy_pushed  # như runtime.py: nhận luật xong gửi nhịp tim ngay
    ag.child_id = parent.child_id
    return ag


def ask(port: int, name: str, timeout=0.3):
    from dnslib import DNSRecord
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        s.settimeout(timeout)
        try:
            s.sendto(DNSRecord.question(name).pack(), ("127.0.0.1", port))
            return [str(r.rdata) for r in DNSRecord.parse(s.recv(4096)).rr]
        except OSError:
            return None


def world(n: int = 1):
    h = harness()
    tmp = Path(tempfile.mkdtemp())
    server = h.Server(tmp)
    server.start()
    parent = h.Parent(server)
    ags = [new_agent(h, server, parent, tmp, i) for i in range(n)]
    assert all(h.wait_for(lambda a=a: a.wsc.connected and a.sync.online, 20) for a in ags)
    return h, server, parent, ags


# ---------------------------------------------------------------- các phép đo ngắn
def lenh(out: Path) -> None:
    from app import models as m
    h, server, parent, (ag,) = world()
    dev = parent.devices()[0]["id"]
    common = ["--base-url", server.url, "--ca", server.ca, "--email", h.EMAIL, "--device-id", str(dev), "--samples", "30"]
    env = {**os.environ, "OGK_PARENT_PASSWORD": h.PASSWORD}
    out.mkdir(parents=True, exist_ok=True)
    for script, extra in (("policy_latency", ["--child-id", str(ag.child_id), "--poll", "0.05"]), ("command_latency", [])):
        subprocess.run([sys.executable, str(ROOT / "scripts/bench" / f"{script}.py"), *common, *extra,
                        "--out", str(out / f"mo_phong_{script}.csv")], env=env, check=True)
    with server.db() as db:  # lệnh: tới lúc agent xác nhận đã làm, không chỉ tới lúc gửi
        report(out, "lenh_xac_nhan", "giay", [(c.acked_at - c.created_at).total_seconds() for c in db.query(m.Command) if c.acked_at])


def khung_gio(out: Path, workers=5, rounds=6) -> None:
    from service.adapter import SessionInfo
    h, server, parent, ags = world(workers)
    end = datetime.combine((_utc_now() + timedelta(hours=7)).date(), datetime.min.time()) + timedelta(hours=21 - 7)
    first, second = [], []

    def work(ag):
        hits: dict[int, float] = {}
        real = ag.adapter.disconnect_session
        ag.adapter.disconnect_session = lambda sid: (hits.setdefault(sid, time.monotonic()), real(sid))
        for _ in range(rounds):
            lead = 1.2 + RNG.random()
            hits.clear()
            ag.clock.sync(end - timedelta(seconds=lead))
            t_end = time.monotonic() + lead
            ag.adapter.session_list = [SessionInfo(1, "be_an", False, False), SessionInfo(2, "be_an2", False, False),
                                       SessionInfo(3, "bo_me", True, False)]
            assert h.wait_for(lambda: 1 in hits and 2 in hits, 15), hits
            assert 3 not in hits, "tài khoản quản trị không được bị khóa"
            first.append(hits[1] - t_end)
            second.append(hits[2] - t_end)
    for ag in ags:
        cur = parent.http.get(f"/api/children/{ag.child_id}/policy").json()
        body = {**{k: cur["body"][k] for k in ("quota", "apps", "domains")},
                "schedule": ["1" * SLOT_END + "0" * (48 - SLOT_END)] * 7, "base_version": cur["version"]}
        v = parent.http.put(f"/api/children/{ag.child_id}/policy", json=body).raise_for_status().json()["version"]
        assert h.wait_for(lambda: ag.pm.version == v, 10)
    ts = [threading.Thread(target=work, args=(a,)) for a in ags]
    [t.start() for t in ts]
    [t.join() for t in ts]
    assert len(first) == workers * rounds
    report(out, "khung_gio", "giay", first)
    print("tài khoản thường thứ hai cũng bị khóa:", len(second), "lần; chậm nhất", round(max(second), 2), "giây")


def dong_ho(out: Path) -> None:
    from app import models as m
    from ogk_core.domain_rules import decide
    h, server, parent, (ag,) = world()
    # chỉnh đồng hồ: lùi 3 giờ khi đang có mạng
    before, t0, now0 = ag.st.used_sec, time.monotonic(), ag.clock.now()
    ag.clock._wall = lambda: _utc_now() - timedelta(hours=3)
    time.sleep(5)
    ag.call(ag.sync.run_once())
    ag.call(ag.sync.run_once())
    drift = (ag.clock.now() - now0).total_seconds() - (time.monotonic() - t0)
    with server.db() as db:
        tampers = [json.loads(a.new_json or "{}") for a in db.query(m.AuditLog).filter_by(action="clock_tamper")]
    print(f"lùi 3 giờ: giờ tin cậy lệch {drift:.2f} giây; đã dùng {before:.0f} -> {ag.st.used_sec:.0f} giây; nhật ký clock_tamper: {tampers}")

    # nhóm bị chặn theo luật mặc định
    policy = json.loads((ROOT / "data/default_policy.json").read_text())
    for cat in ("vpn_proxy", "doh"):
        names = [d for d, c in ag.categories.items() if c == cat]
        n = sum(decide(d, policy, ag.categories).action != "forward" for d in names)
        print(f"nhóm {cat}: {n}/{len(names)} tên miền không phân giải được")


def dns(out: Path) -> None:
    report(out, "dat_lai_dns", "giay", asyncio.run(_dns_reset()))


async def _dns_reset() -> list[float]:
    from fake_adapter import FakeWinAdapter
    from service.netguard import Netguard
    from service.store import Store

    async def one() -> float:
        a = FakeWinAdapter()
        g = Netguard(a, Store(a), lambda *x: None)
        g.apply()
        t = asyncio.create_task(g.watchdog(30))
        await asyncio.sleep(RNG.uniform(1, 31))
        a.dns["Wi-Fi"], t0 = ["8.8.8.8"], time.monotonic()
        while a.dns["Wi-Fi"] != ["127.0.0.1"]:
            await asyncio.sleep(0.02)
        t.cancel()
        return time.monotonic() - t0
    return list(await asyncio.gather(*[one() for _ in range(30)]))


# ---------------------------------------------------------------- mất mạng
class Cable:
    """Dây mạng giữa agent và máy chủ: rút ra (đóng mọi kết nối, từ chối kết nối mới) rồi cắm lại."""

    def __init__(self, target: int):
        self.target, self.loop = target, asyncio.new_event_loop()
        threading.Thread(target=self.loop.run_forever, daemon=True).start()
        self.port, self.conns, self.srv = harness()._free_port(), set(), None
        self.plug()

    def _do(self, coro):
        return asyncio.run_coroutine_threadsafe(coro, self.loop).result(10)

    def plug(self):
        async def go():
            self.srv = await asyncio.start_server(self._conn, "127.0.0.1", self.port)
        self._do(go())

    def pull(self):
        async def go():
            self.srv.close()
            for w in list(self.conns):
                w.transport.abort()
        self._do(go())

    async def _conn(self, r, w):
        try:
            r2, w2 = await asyncio.open_connection("127.0.0.1", self.target)
        except OSError:
            w.close()
            return
        self.conns |= {w, w2}

        async def pipe(src, dst):
            try:
                while data := await src.read(65536):
                    dst.write(data)
                    await dst.drain()
            except OSError:
                pass
            finally:
                dst.close()
        await asyncio.gather(pipe(r, w2), pipe(r2, w))
        self.conns -= {w, w2}


class Via:
    def __init__(self, server, port):
        self.url, self.pin, self.ca = f"https://127.0.0.1:{port}", server.pin, server.ca


def when(preds: list, timeout: float) -> list[float | None]:
    """Số giây tới khi từng điều kiện đúng lần đầu."""
    t0, res = time.monotonic(), [None] * len(preds)
    while None in res and time.monotonic() - t0 < timeout:
        for i, p in enumerate(preds):
            if res[i] is None and p():
                res[i] = time.monotonic() - t0
        time.sleep(0.05)
    return res


def mat_mang(out: Path, seconds=600, n=8) -> None:
    h = harness()
    from app import models as m
    tmp = Path(tempfile.mkdtemp())
    server = h.Server(tmp)
    server.start()
    parent = h.Parent(server)
    cable = Cable(server.port)
    ags = [new_agent(h, Via(server, cable.port), parent, tmp, i, dns=True, upstreams=["127.0.0.1:9"]) for i in range(n)]
    assert all(h.wait_for(lambda a=a: a.wsc.connected and a.sync.online, 20) for a in ags)
    time.sleep(3)
    used0, t0 = [a.st.used_sec for a in ags], time.monotonic()
    cable.pull()
    sent = asked = blocked = 0
    while time.monotonic() - t0 < seconds:
        for a in ags:
            a.events.record("app_start", f"app{sent}.exe")
            asked += 1
            blocked += ask(a.dns.port, "tiktok.com") == ["0.0.0.0"]
        sent += 1
        time.sleep(max(0, 5 - (time.monotonic() - t0) % 5))
    counted = [a.st.used_sec - u for a, u in zip(ags, used0)]
    real = time.monotonic() - t0
    queued = [a.store.queue_len() for a in ags]
    cable.plug()
    both = when([lambda a=a: a.wsc.connected for a in ags]
                + [lambda a=a: a.sync.online and a.store.queue_len() == 0 for a in ags], 120)
    ws, synced = both[:n], both[n:]
    with server.db() as db:
        per = [db.query(m.Event).filter_by(child_id=a.child_id, type="app_start").count() for a in ags]
        subj = [db.query(m.Event.subject).filter_by(child_id=a.child_id, type="app_start").distinct().count() for a in ags]
    print(f"mất mạng {real:.0f} giây; chặn tiktok.com {blocked}/{asked} lần hỏi; hàng đợi {queued}")
    print(f"máy chủ nhận {per} sự kiện app_start, khác nhau {subj}, mỗi agent ghi {sent}")
    report(out, "mat_mang_sai_so_dem_gio", "giay", [c - real for c in counted])
    report(out, "mat_mang_websocket", "giay", ws)
    report(out, "mat_mang_dong_bo_xong", "giay", synced)
    for a in ags:
        a.stop()


# ---------------------------------------------------------------- máy chủ ngừng
def may_chu(out: Path, seconds=120, n=8) -> None:
    import uvicorn
    h = harness()
    tmp = Path(tempfile.mkdtemp())
    server = h.Server(tmp)
    server.start()
    parent = h.Parent(server)
    ags = [new_agent(h, server, parent, tmp, i) for i in range(n)]
    assert all(h.wait_for(lambda a=a: a.wsc.connected and a.sync.online, 20) for a in ags)
    time.sleep(35)  # kết nối sống trên 30 giây thì thời gian chờ mới về 1 giây
    used0, t0 = [a.st.used_sec for a in ags], time.monotonic()
    server.stop()
    time.sleep(seconds - (time.monotonic() - t0))
    counted, real = [a.st.used_sec - u for a, u in zip(ags, used0)], time.monotonic() - t0
    server._uv = uvicorn.Server(server._uv.config)
    server._uv.config.loaded = False
    server._t = threading.Thread(target=server._uv.run, daemon=True)
    server.start()
    ws = when([lambda a=a: a.wsc.connected for a in ags], 120)
    print(f"máy chủ ngừng {real:.0f} giây; sai số đếm giờ {[round(c - real, 2) for c in counted]}")
    report(out, "may_chu_websocket_noi_lai", "giay", ws)
    for a in ags:
        a.stop()


# ---------------------------------------------------------------- agent bị tắt
def _child(cfg_path: str) -> None:
    """Tiến trình agent đầy đủ (AgentRuntime), chỉ lớp Windows là giả lập."""
    from fake_adapter import FakeWinAdapter
    from service.config import load_config
    from service.runtime import AgentRuntime
    cfg = load_config(cfg_path)
    a = FakeWinAdapter(cfg.data_dir)
    a.write_tray_token = lambda t: Path(cfg.data_dir, "token").write_text(t)
    asyncio.run(AgentRuntime(a, cfg).run())


def tat_agent(out: Path, workers=5, rounds=2) -> None:
    import httpx
    from dataclasses import asdict
    h = harness()
    tmp = Path(tempfile.mkdtemp())
    server = h.Server(tmp)
    server.start()
    parent = h.Parent(server)
    back, lost, lock = [], [], threading.Lock()
    jobs = []
    for i in range(workers):
        ag = new_agent(h, server, parent, tmp, i)
        ag.stop()
        cfg = {**asdict(ag.cfg), "dns_port": h._free_port(), "local_port": h._free_port()}
        path = tmp / f"cfg{i}.json"
        path.write_text(json.dumps(cfg))
        jobs.append((cfg, str(path)))

    def left(cfg) -> float:
        tok = Path(cfg["data_dir"], "token").read_text()
        r = httpx.get(f"http://127.0.0.1:{cfg['local_port']}/status", headers={"X-OGK-Local": tok}, timeout=3)
        return r.raise_for_status().json()["remaining_sec"]

    def work(cfg, path, delay):
        time.sleep(delay)
        spawn = lambda: subprocess.Popen([sys.executable, __file__, "_child", "--cfg", path])  # noqa: E731
        up = lambda: ask(cfg["dns_port"], "tiktok.com") == ["0.0.0.0"]  # noqa: E731
        p = spawn()
        assert h.wait_for(up, 30, 0.05)
        for _ in range(rounds):
            time.sleep(12 + 10 * RNG.random())
            r0 = left(cfg)
            p.send_signal(signal.SIGKILL)
            p.wait()
            t0 = time.monotonic()
            time.sleep(5)  # Service Recovery của Windows đặt chờ 5 giây
            p = spawn()
            assert h.wait_for(up, 30, 0.05)
            t = time.monotonic() - t0
            time.sleep(1.5)
            with lock:
                back.append(t)
                lost.append(max(0.0, left(cfg) - r0 + 1.0))  # đã chạy lại khoảng 1 giây khi đọc
        p.send_signal(signal.SIGKILL)
        p.wait()
    ts = [threading.Thread(target=work, args=(c, p, i * 1.5)) for i, (c, p) in enumerate(jobs)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    assert len(back) == workers * rounds
    report(out, "tat_agent_loc_web_chay_lai", "giay", back)
    report(out, "tat_agent_so_giay_da_dung_bi_mat", "giay", lost)
    server.stop()


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("kich_ban", choices=["lenh", "khung_gio", "dong_ho", "dns", "mat_mang", "may_chu", "tat_agent", "_child"])
    ap.add_argument("--out", type=Path, default=ROOT / "docs" / "so_lieu")
    ap.add_argument("--giay", type=int, help="rút ngắn thời gian mất mạng/tắt máy chủ (chỉ để thử script)")
    ap.add_argument("--cfg", help=argparse.SUPPRESS)
    a = ap.parse_args()
    if a.kich_ban == "_child":
        _child(a.cfg)
    elif a.giay:
        globals()[a.kich_ban](a.out, a.giay)
    else:
        globals()[a.kich_ban](a.out)
    sys.stdout.flush()
    os._exit(0)  # các luồng nền của bộ kiểm thử không cần đóng từng cái
