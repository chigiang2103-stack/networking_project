import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from .clock import utcnow
from .config import Settings, load_settings
from .db import make_sessionmaker
from .errors import AuthError, Conflict, NotFound
from .jobs import retention
from .routers import admin, auth, children, device, devices, enroll, kid, reports, requests, tasks
from .security.ratelimit import TokenBucket
from .ws import hub as ws_hub


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or load_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        task = asyncio.create_task(retention.run_forever(app)) if settings.run_jobs else None
        yield
        if task:
            task.cancel()

    app = FastAPI(title="OGK Server", lifespan=lifespan)
    app.state.settings = settings
    app.state.SessionLocal = make_sessionmaker(settings.db_url)
    app.state.auth_bucket = TokenBucket(10, 60)
    app.state.used_jti = {}
    app.include_router(auth.router)
    app.include_router(admin.router)
    app.include_router(children.router)
    app.include_router(enroll.router)
    app.include_router(devices.router)
    app.include_router(device.router)
    app.include_router(requests.router)
    app.include_router(tasks.router)
    app.include_router(reports.router)
    app.include_router(kid.router)
    app.state.hub = ws_hub.Hub()
    app.include_router(ws_hub.router)

    @app.exception_handler(NotFound)
    async def _nf(_: Request, __: NotFound):
        return JSONResponse({"detail": "Không tìm thấy"}, status_code=404)

    @app.exception_handler(Conflict)
    async def _cf(_: Request, e: Conflict):
        return JSONResponse({"detail": e.detail}, status_code=409)

    @app.exception_handler(AuthError)
    async def _ae(_: Request, e: AuthError):
        if e.code == "locked":
            return JSONResponse({"detail": "Tài khoản tạm khóa"}, status_code=423)
        return JSONResponse({"detail": "Thông tin đăng nhập không đúng"}, status_code=401)

    @app.get("/api/health")
    def health():
        return {"ok": True, "server_time": utcnow().isoformat() + "Z"}

    return app
