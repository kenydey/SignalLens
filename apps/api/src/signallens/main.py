"""FastAPI 应用入口：本地 worker / scheduler / 契约路由 / 本地安全。"""
from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI

from signallens.config import Settings, get_settings
from signallens.db import build_engine, build_session_factory, check_database
from signallens.routes import router as api_router
from signallens.scheduler import LocalScheduler
from signallens.security import LocalAuth
from signallens.worker import LocalWorker


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    engine = build_engine(settings.database_url)
    session_factory = build_session_factory(engine)
    auth = LocalAuth.generate()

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

    app.state.settings = settings
    app.state.engine = engine
    app.state.session_factory = session_factory
    app.state.auth = auth
    return app


app = create_app()
