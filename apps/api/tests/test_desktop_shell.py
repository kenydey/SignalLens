"""静态前端托管与桌面壳 headless 启动测试（阶段 9 基础）。"""
from __future__ import annotations

import sys
from pathlib import Path

import httpx
from fastapi.testclient import TestClient

from signallens.config import Settings
from signallens.main import create_app


def test_static_dir_serves_frontend_and_keeps_api(tmp_path):
    (tmp_path / "index.html").write_text("<html><body>SignalLens UI</body></html>", encoding="utf-8")
    settings = Settings(
        static_dir=str(tmp_path), start_background_workers=False, data_dir=tmp_path,
        database_url="sqlite:///" + (tmp_path / "s.db").as_posix(),
    )
    from signallens.db import Base, build_engine

    Base.metadata.create_all(build_engine(settings.database_url))
    client = TestClient(create_app(settings))
    assert "SignalLens UI" in client.get("/").text
    assert client.get("/healthz").json() == {"status": "ok"}
    assert client.get("/api/v1/opportunities").status_code == 200


def test_desktop_headless_startup(tmp_path):
    desktop_root = Path(__file__).resolve().parents[3] / "apps" / "desktop"
    if str(desktop_root) not in sys.path:
        sys.path.insert(0, str(desktop_root))
    from signal_lens_desktop.__main__ import find_free_port, start_backend, wait_until_ready

    port = find_free_port(8010)
    settings = Settings(
        data_dir=tmp_path,
        database_url="sqlite:///" + (tmp_path / "d.db").as_posix(),
        start_background_workers=False,
        static_dir="",
    )
    from signallens.db import Base, build_engine

    Base.metadata.create_all(build_engine(settings.database_url))
    server = start_backend(settings, port)
    try:
        assert wait_until_ready(port, timeout=15.0) is True
        response = httpx.get(f"http://127.0.0.1:{port}/healthz", timeout=5.0)
        assert response.status_code == 200
    finally:
        server.should_exit = True
