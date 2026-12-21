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

def test_list_server_side_filters_sort_and_pagination(tmp_path):
    with _client(tmp_path) as client:
        _token, run_id = _run_fixture(client)
        params = {"run_id": run_id, "limit": 100}
        everything = client.get("/api/v1/opportunities", params=params).json()
        assert everything["total"] == len(everything["items"]) >= 2

        facets = client.get("/api/v1/opportunities/facets", params={"run_id": run_id}).json()
        for stage_name, count in facets["by_stage"].items():
            part = client.get("/api/v1/opportunities", params={**params, "stage": stage_name}).json()
            assert part["total"] == count
            assert all(item["buying_stage"] == stage_name for item in part["items"])
        combined = client.get("/api/v1/opportunities", params={**params, "stage": "trigger,research"}).json()
        assert combined["total"] == len(everything["items"])

        assert client.get("/api/v1/opportunities", params={**params, "min_score": 999}).json()["total"] == 0
        assert client.get("/api/v1/opportunities", params={**params, "min_score": 0}).json()["total"] == everything["total"]

        first_signal = next(iter(facets["by_signal"]))
        sig_part = client.get("/api/v1/opportunities", params={**params, "signals": first_signal}).json()
        assert sig_part["total"] == facets["by_signal"][first_signal]
        assert all(first_signal in item["signal_types"] for item in sig_part["items"])

        assert client.get("/api/v1/opportunities", params={**params, "q": "不存在的公司"}).json()["total"] == 0
        assert client.get("/api/v1/opportunities", params={**params, "q": "华东"}).json()["total"] >= 1

        asc = client.get("/api/v1/opportunities", params={**params, "sort": "total_score", "order": "asc"}).json()["items"]
        desc = client.get("/api/v1/opportunities", params={**params, "sort": "total_score", "order": "desc"}).json()["items"]
        asc_scores = [item["total_score"] for item in asc]
        desc_scores = [item["total_score"] for item in desc]
        assert asc_scores == sorted(asc_scores)
        assert desc_scores == sorted(desc_scores, reverse=True)

        p1 = client.get("/api/v1/opportunities", params={"run_id": run_id, "limit": 1, "offset": 0}).json()
        p2 = client.get("/api/v1/opportunities", params={"run_id": run_id, "limit": 1, "offset": 1}).json()
        assert len(p1["items"]) == 1 and p1["total"] == everything["total"]
        assert p1["next_offset"] == 1
        if everything["total"] >= 2:
            assert p1["items"][0]["id"] != p2["items"][0]["id"]
        assert p2["next_offset"] is None if everything["total"] <= 2 else p2["next_offset"] == 2

        assert client.get("/api/v1/opportunities", params={**params, "sort": "drop table"}).status_code == 200

