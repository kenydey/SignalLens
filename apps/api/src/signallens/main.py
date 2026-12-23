"""FastAPI 应用入口：本地 worker / scheduler / 契约路由 / 本地安全。"""
from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI

from signallens.config import Settings, get_settings
from signallens.db import build_engine, build_session_factory, check_database
from signallens.models import Base
from signallens.routes import router as api_router
from signallens.scheduler import LocalScheduler
from signallens.security import LocalAuth
from signallens.worker import LocalWorker


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    engine = build_engine(settings.database_url)
    # 桌面/首启兜底：无表时按模型建表（与迁移链一致）
    from sqlalchemy import inspect

    if not inspect(engine).has_table("industry_codes"):
        Base.metadata.create_all(engine)
    session_factory = build_session_factory(engine)
    auth = LocalAuth.generate()
    # 设置中心：把 DB 中保存的覆盖值就地应用到 settings（worker/scheduler 共享同一对象）
    from signallens.settings_service import apply_persisted_overrides

    settings_base = settings.model_copy(deep=True)
    apply_persisted_overrides(session_factory, settings)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        from sqlalchemy import func, select

        from signallens.classification import seed_industry_codes
        from signallens.models import IndustryCode

        with session_factory() as session:
            count = session.scalar(select(func.count()).select_from(IndustryCode))
            if not count:
                seed_industry_codes(session)
        worker = LocalWorker(settings)
        scheduler = LocalScheduler(settings)
        app.state.worker = worker
        app.state.scheduler = scheduler
        if settings.start_background_workers:
            worker.recover_expired_leases()
            worker.start()
            scheduler.start()
        yield
        if settings.start_background_workers:
            worker.stop()
            scheduler.stop()
            worker.join(timeout=5)

    app = FastAPI(title="SignalLens API", version="0.1.0", lifespan=lifespan)
    app.include_router(api_router, prefix="/api/v1")


    @app.get("/healthz")
    async def healthz():
        return {"status": "ok"}

    @app.get("/readyz")
    async def readyz():
        database_ok = check_database(engine)
        worker = getattr(app.state, "worker", None)
        scheduler = getattr(app.state, "scheduler", None)
        return {
            "status": "ok" if database_ok else "degraded",
            "database": "ok" if database_ok else "error",
            "worker": "ready" if worker is not None else "unavailable",
            "scheduler": "ready" if scheduler is not None else "unavailable",
        }


    from pathlib import Path

    static_dir = Path(settings.static_dir) if settings.static_dir else Path(__file__).resolve().parents[3] / "apps" / "web" / "out"
    if static_dir.is_dir() and (static_dir / "index.html").exists():
        from fastapi.staticfiles import StaticFiles

        app.mount("/", StaticFiles(directory=str(static_dir), html=True), name="static")

    app.state.settings = settings
    app.state.settings_base = settings_base
    app.state.engine = engine
    app.state.session_factory = session_factory
    app.state.auth = auth
    return app


app = create_app()
