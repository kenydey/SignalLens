"""工作台聚合端点与列表扩展字段测试。"""
from __future__ import annotations

import time

from fastapi.testclient import TestClient

from signallens.config import Settings
from signallens.main import create_app


def _client(tmp_path, **kwargs) -> TestClient:
    settings = Settings(
        database_url="sqlite:///" + (tmp_path / "facets.db").as_posix(),
        data_dir=tmp_path, start_background_workers=True, **kwargs,
    )
    from signallens.db import Base, build_engine

    Base.metadata.create_all(build_engine(settings.database_url))
    return TestClient(create_app(settings))


def _run_fixture(client: TestClient) -> tuple[str, int]:
    token = client.get("/api/v1/bootstrap").json()["token"]
    payload = {
        "name": "制造业扩产",
        "offer": "降低生产能耗的工艺方案",
        "keywords": ["新工厂", "扩产"],
        "signal_types": ["expansion", "hiring"],
        "time_window_days": 30,
        "industry_filter": {"scheme": "GBT_4754_2017_XG1", "version": "GBT_4754_2017_XG1", "include": ["C"], "include_descendants": True},
        "mode": "fixture",
    }
    resp = client.post("/api/v1/runs", json=payload, headers={"X-SignalLens-Token": token})
    assert resp.status_code == 202, resp.text
    run_id = resp.json()["id"]
    deadline = time.time() + 25
    while time.time() < deadline:
        body = client.get(f"/api/v1/runs/{run_id}").json()
        if body["status"] in ("completed", "failed"):
            break
        time.sleep(0.2)
    return token, run_id


def test_list_items_expose_signal_types_evidence_count_industry(tmp_path):
    with _client(tmp_path) as client:
        _token, run_id = _run_fixture(client)
        listing = client.get("/api/v1/opportunities", params={"run_id": run_id}).json()
        assert listing["items"]
        first = listing["items"][0]
        assert isinstance(first["signal_types"], list) and first["signal_types"]
        assert first["evidence_count"] >= 1
        assert first["industry"]["code"].startswith("34")
        assert first["industry"]["name"]
        run = client.get(f"/api/v1/runs/{run_id}").json()
        assert run["icp_name"] == "制造业扩产"
        assert run["keywords"] == ["新工厂", "扩产"]
        assert run["enrichment"] == {}


def test_facets_shape_and_consistency(tmp_path):
    with _client(tmp_path) as client:
        _token, run_id = _run_fixture(client)
        facets = client.get("/api/v1/opportunities/facets", params={"run_id": run_id}).json()
        listing = client.get("/api/v1/opportunities", params={"run_id": run_id, "limit": 100}).json()
        assert facets["total"] == len(listing["items"])
        assert sum(facets["by_stage"].values()) == facets["total"]
        assert set(facets["by_stage"]) <= {"trigger", "research", "decision", "unknown"}
        assert facets["by_signal"], "fixture 应有信号类型计数"
        assert facets["evidence_count"] >= 1
        for name, dim in facets["dimension_available"].items():
            assert 0.0 <= dim["ratio"] <= 1.0
            assert isinstance(name, str)
        assert facets["confidence_median"] is not None


def test_facets_respects_suppression(tmp_path):
    with _client(tmp_path) as client:
        token, run_id = _run_fixture(client)
        before = client.get("/api/v1/opportunities/facets", params={"run_id": run_id}).json()["total"]
        resp = client.post(
            "/api/v1/suppressions",
            json={"type": "domain", "value": "huadong-zhizao.example.com"},
            headers={"X-SignalLens-Token": token},
        )
        assert resp.status_code == 201
        after = client.get("/api/v1/opportunities/facets", params={"run_id": run_id}).json()["total"]
        assert after < before
