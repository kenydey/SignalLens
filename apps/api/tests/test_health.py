"""后端 smoke：healthz / readyz。"""
from pathlib import Path

from fastapi.testclient import TestClient

from signallens.config import Settings
from signallens.main import create_app


def make_settings(tmp_path: Path) -> Settings:
    db_path = tmp_path / "test.db"
    return Settings(database_url=f"sqlite:///{db_path.as_posix()}", data_dir=tmp_path)


def test_healthz():
    client = TestClient(create_app())
    resp = client.get("/healthz")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


def test_readyz_with_sqlite(tmp_path):
    client = TestClient(create_app(make_settings(tmp_path)))
    resp = client.get("/readyz")
    assert resp.status_code == 200
    body = resp.json()
    assert body["database"] == "ok"
    assert body["worker"] == "unavailable"
    assert body["scheduler"] == "unavailable"
