"""补接线：健康探针、公司时间线、跨运行导出。"""
from __future__ import annotations

import time

from fastapi.testclient import TestClient

from signallens.config import Settings
from signallens.main import create_app


def _client(tmp_path) -> TestClient:
    settings = Settings(
        database_url="sqlite:///" + (tmp_path / "unwired.db").as_posix(),
        data_dir=tmp_path, start_background_workers=True,
    )
    from signallens.db import Base, build_engine

    Base.metadata.create_all(build_engine(settings.database_url))
    return TestClient(create_app(settings))


def _run_fixture(client: TestClient) -> tuple[str, int]:
    token = client.get("/api/v1/bootstrap").json()["token"]
    payload = {
        "name": "补接线", "offer": "降低能耗", "keywords": ["新工厂", "扩产"],
        "signal_types": ["expansion", "hiring"], "time_window_days": 30,
        "industry_filter": {"scheme": "GBT_4754_2017_XG1", "version": "GBT_4754_2017_XG1", "include": ["C"], "include_descendants": True},
        "mode": "fixture",
    }
    resp = client.post("/api/v1/runs", json=payload, headers={"X-SignalLens-Token": token})
    assert resp.status_code == 202, resp.text
    run_id = resp.json()["id"]
    deadline = time.time() + 25
    while time.time() < deadline:
        if client.get(f"/api/v1/runs/{run_id}").json()["status"] in ("completed", "failed"):
            break
        time.sleep(0.2)
    return token, run_id


def test_health_and_ready_probes(tmp_path):
    with _client(tmp_path) as client:
        assert client.get("/healthz").json() == {"status": "ok"}
        ready = client.get("/readyz").json()
        assert ready["status"] == "ok"
        assert ready["database"] == "ok"
        assert ready["worker"] == "ready"
        assert ready["scheduler"] == "ready"


def test_company_timeline_endpoint(tmp_path):
    with _client(tmp_path) as client:
        _token, run_id = _run_fixture(client)
        opp = client.get("/api/v1/opportunities", params={"run_id": run_id}).json()["items"][0]
        detail = client.get("/api/v1/opportunities/detail", params={"id": opp["id"]}).json()
        company_id = detail["company"]["id"]
        timeline = client.get(f"/api/v1/companies/{company_id}/timeline").json()
        assert timeline["signals"] and timeline["evidences"]
        assert {"id", "signal_type", "published_at", "attributes"} <= set(timeline["signals"][0])
        assert {"id", "source_url", "fetched_at", "verification"} <= set(timeline["evidences"][0])


def test_export_all_runs_without_run_id(tmp_path, monkeypatch):
    with _client(tmp_path) as client:
        token, _run_id = _run_fixture(client)
        headers = {"X-SignalLens-Token": token}
        csv_resp = client.get("/api/v1/opportunities.csv", headers=headers)
        assert csv_resp.status_code == 200, csv_resp.text
        assert "华东智造" in csv_resp.text
        xlsx_resp = client.get("/api/v1/opportunities.xlsx", headers=headers)
        assert xlsx_resp.status_code == 200
        assert xlsx_resp.content[:2] == b"PK"
