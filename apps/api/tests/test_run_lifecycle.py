"""运行生命周期：取消 / 重试 / 分页 / 反馈回读。"""
from __future__ import annotations

import time

from fastapi.testclient import TestClient

from signallens.config import Settings
from signallens.main import create_app


def _client(tmp_path, workers: bool = True) -> TestClient:
    settings = Settings(
        database_url="sqlite:///" + (tmp_path / "life.db").as_posix(),
        data_dir=tmp_path, start_background_workers=workers,
    )
    from signallens.db import Base, build_engine

    Base.metadata.create_all(build_engine(settings.database_url))
    return TestClient(create_app(settings))


def _token(client: TestClient) -> str:
    return client.get("/api/v1/bootstrap").json()["token"]


def _create_run(client: TestClient, token: str) -> int:
    payload = {
        "name": "生命周期", "offer": "降低能耗", "keywords": ["新工厂", "扩产"],
        "signal_types": ["expansion", "hiring"], "time_window_days": 30,
        "industry_filter": {"scheme": "GBT_4754_2017_XG1", "version": "GBT_4754_2017_XG1", "include": ["C"], "include_descendants": True},
        "mode": "fixture",
    }
    resp = client.post("/api/v1/runs", json=payload, headers={"X-SignalLens-Token": token})
    assert resp.status_code == 202, resp.text
    return resp.json()["id"]


def _wait(client: TestClient, run_id: int, timeout: float = 25.0) -> dict:
    deadline = time.time() + timeout
    while time.time() < deadline:
        body = client.get(f"/api/v1/runs/{run_id}").json()
        if body["status"] in ("completed", "failed", "cancelled"):
            return body
        time.sleep(0.2)
    raise AssertionError("run 未在超时内结束: " + str(client.get(f"/api/v1/runs/{run_id}").json().get("status")))


def test_cancel_queued_run_then_execute_keeps_cancelled(tmp_path):
    with _client(tmp_path, workers=False) as client:
        token = _token(client)
        run_id = _create_run(client, token)
        assert client.get(f"/api/v1/runs/{run_id}").json()["status"] == "queued"
        first = client.post(f"/api/v1/runs/{run_id}/cancel", headers={"X-SignalLens-Token": token})
        assert first.status_code == 200 and first.json()["cancelled"] is True
        assert client.get(f"/api/v1/runs/{run_id}").json()["status"] == "cancelled"
        second = client.post(f"/api/v1/runs/{run_id}/cancel", headers={"X-SignalLens-Token": token})
        assert second.json()["cancelled"] is False
        settings = client.app.state.settings
        from signallens.pipeline import execute_run

        execute_run(settings, run_id)
        assert client.get(f"/api/v1/runs/{run_id}").json()["status"] == "cancelled"


def test_retry_completed_run_creates_new_run(tmp_path):
    with _client(tmp_path) as client:
        token = _token(client)
        run_id = _create_run(client, token)
        _wait(client, run_id)
        retry = client.post(f"/api/v1/runs/{run_id}/retry", headers={"X-SignalLens-Token": token})
        assert retry.status_code == 202, retry.text
        body = retry.json()
        assert body["id"] != run_id and body["retry_of"] == run_id and body["status"] == "queued"
        done = _wait(client, body["id"], timeout=30)
        assert done["status"] == "completed"
        assert done["counts"]["opportunities"] >= 1
        assert done["icp_name"] == "生命周期"


def test_retry_queued_run_conflicts(tmp_path):
    with _client(tmp_path, workers=False) as client:
        token = _token(client)
        run_id = _create_run(client, token)
        resp = client.post(f"/api/v1/runs/{run_id}/retry", headers={"X-SignalLens-Token": token})
        assert resp.status_code == 409


def test_runs_list_pagination(tmp_path):
    with _client(tmp_path, workers=False) as client:
        token = _token(client)
        ids = [_create_run(client, token) for _ in range(3)]
        page1 = client.get("/api/v1/runs", params={"limit": 2, "offset": 0}).json()
        assert page1["total"] >= 3 and len(page1["items"]) == 2
        assert page1["next_offset"] == 2
        page2 = client.get("/api/v1/runs", params={"limit": 2, "offset": 2}).json()
        assert len(page2["items"]) >= 1
        seen = {item["id"] for item in page1["items"]} | {item["id"] for item in page2["items"]}
        assert set(ids) <= seen
        assert page1["items"][0]["id"] > page1["items"][1]["id"]


def test_feedback_readback(tmp_path):
    with _client(tmp_path) as client:
        token = _token(client)
        run_id = _create_run(client, token)
        _wait(client, run_id)
        opp = client.get("/api/v1/opportunities", params={"run_id": run_id}).json()["items"][0]
        token_headers = {"X-SignalLens-Token": token}
        assert client.post("/api/v1/feedback", json={"opportunity_id": opp["id"], "label": "relevant", "comment": "审计备注"}, headers=token_headers).status_code == 201
        rows = client.get("/api/v1/feedback", params={"opportunity_id": opp["id"]}).json()
        assert rows and rows[0]["label"] == "relevant" and rows[0]["comment"] == "审计备注"
        assert rows[0]["created_at"]
        detail = client.get("/api/v1/opportunities/detail", params={"id": opp["id"]}).json()
        assert detail["feedback"] and detail["feedback"][0]["label"] == "relevant"
        assert client.get("/api/v1/feedback", params={"opportunity_id": 999999}).json() == []
