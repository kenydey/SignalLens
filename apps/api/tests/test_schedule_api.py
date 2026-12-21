"""周期任务 API：创建、立即运行、启停、真正删除。"""
from __future__ import annotations

from fastapi.testclient import TestClient

from signallens.config import Settings
from signallens.main import create_app


def _client(tmp_path) -> TestClient:
    settings = Settings(
        database_url="sqlite:///" + (tmp_path / "sched.db").as_posix(),
        data_dir=tmp_path, start_background_workers=False,
    )
    from signallens.db import Base, build_engine

    Base.metadata.create_all(build_engine(settings.database_url))
    return TestClient(create_app(settings))


def test_schedule_crud_and_real_delete(tmp_path):
    with _client(tmp_path) as client:
        token = client.get("/api/v1/bootstrap").json()["token"]
        headers = {"X-SignalLens-Token": token}
        payload = {
            "name": "审计计划", "cron": "0 9 * * *", "timezone": "Asia/Shanghai", "mode": "fixture",
            "icp": {"name": "审计计划", "keywords": ["新工厂"], "signal_types": ["expansion", "hiring"], "time_window_days": 30},
        }
        created = client.post("/api/v1/schedules", json=payload, headers=headers)
        assert created.status_code == 201, created.text
        schedule_id = created.json()["id"]
        assert len(client.get("/api/v1/schedules").json()) == 1

        triggered = client.post(f"/api/v1/schedules/{schedule_id}/run-now", headers=headers)
        assert triggered.status_code == 202
        run_id = triggered.json()["id"]
        assert client.get(f"/api/v1/runs/{run_id}").status_code == 200

        paused = client.patch(f"/api/v1/schedules/{schedule_id}", json={"enabled": False}, headers=headers)
        assert paused.status_code == 200 and paused.json()["enabled"] is False

        deleted = client.delete(f"/api/v1/schedules/{schedule_id}", headers=headers)
        assert deleted.status_code == 204
        assert client.get("/api/v1/schedules").json() == []
        # 历史 run 保留，仅解除对已删计划的引用
        assert client.get(f"/api/v1/runs/{run_id}").status_code == 200
