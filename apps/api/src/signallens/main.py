"""FastAPI 应用入口。"""
from fastapi import FastAPI

from signallens.config import Settings, get_settings
from signallens.db import build_engine, check_database
from signallens.routes import router as api_router


def create_app(settings: Settings | None = None) -> FastAPI:
    """创建应用；测试可注入自定义 Settings。"""
    settings = settings or get_settings()
    engine = build_engine(settings.database_url)

    app = FastAPI(title="SignalLens API", version="0.1.0")
    app.include_router(api_router, prefix="/api/v1")

    @app.get("/healthz")
    async def healthz():
        return {"status": "ok"}

    @app.get("/readyz")
    async def readyz():
        database_ok = check_database(engine)
        # worker / scheduler 在阶段 6 接入；此阶段如实上报 unavailable
        return {
            "status": "degraded" if not database_ok else "ok",
            "database": "ok" if database_ok else "error",
            "worker": "unavailable",
            "scheduler": "unavailable",
        }

    app.state.settings = settings
    app.state.engine = engine
    return app


app = create_app()