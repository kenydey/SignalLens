"""阶段 6 API 端到端：fixture run → worker → 列表/详情/导出/合规包。"""
from __future__ import annotations

import io
import json
import time
import zipfile

from fastapi.testclient import TestClient

from signallens.config import Settings
from signallens.main import create_app


def _client(tmp_path, **kwargs) -> TestClient:
    settings = Settings(
        database_url="sqlite:///" + (tmp_path / "app.db").as_posix(),
        data_dir=tmp_path, start_background_workers=True, **kwargs,
    )
    from signallens.db import Base, build_engine

    Base.metadata.create_all(build_engine(settings.database_url))
    return TestClient(create_app(settings))


def _token(client: TestClient) -> str:
    return client.get("/api/v1/bootstrap").json()["token"]


def _create_fixture_run(client: TestClient, token: str, *, keywords=None) -> int:
    payload = {
        "name": "制造业扩产",
        "offer": "降低生产能耗的工艺方案",
        "keywords": keywords or ["新工厂", "扩产"],
        "signal_types": ["expansion", "hiring"],
        "time_window_days": 30,
        "industry_filter": {"scheme": "GBT_4754_2017_XG1", "version": "GBT_4754_2017_XG1", "include": ["C"], "include_descendants": True},
        "mode": "fixture",
    }
    resp = client.post("/api/v1/runs", json=payload, headers={"X-SignalLens-Token": token})
    assert resp.status_code == 202, resp.text
    return resp.json()["id"]


def _wait_completed(client: TestClient, run_id: int, timeout: float = 20.0) -> dict:
    deadline = time.time() + timeout
    while time.time() < deadline:
        body = client.get(f"/api/v1/runs/{run_id}").json()
        if body["status"] in ("completed", "failed"):
            return body
        time.sleep(0.2)
    raise AssertionError("run 未在超时内完成")


def test_fixture_run_end_to_end(tmp_path):
    with _client(tmp_path) as client:
        token = _token(client)
        run_id = _create_fixture_run(client, token)
        body = _wait_completed(client, run_id)
        assert body["status"] == "completed", body
        assert body["counts"]["opportunities"] >= 1
        listing = client.get("/api/v1/opportunities").json()
        assert listing["items"], "fixture 应产出商机"
        first = listing["items"][0]
        assert "华东智造" in first["company_name"]
        assert first["main_contact"]["email"] == "buyer@example.com"
        detail = client.get("/api/v1/opportunities/detail", params={"id": first["id"]}).json()
        assert detail["evidences"] and detail["signals"]
        assert detail["scores"]["score_version"] == "1"


def test_write_requires_local_token(tmp_path):
    with _client(tmp_path) as client:
        payload = {"name": "x", "keywords": ["k"], "mode": "fixture"}
        assert client.post("/api/v1/runs", json=payload).status_code == 403
        token = _token(client)
        assert client.post("/api/v1/runs", json=payload, headers={"X-SignalLens-Token": "bad"}).status_code == 403
        resp = client.post(
            "/api/v1/runs", json=payload, headers={"X-SignalLens-Token": token, "Origin": "https://evil.example"},
        )
        assert resp.status_code == 403


def test_suppression_filters_list_and_detail(tmp_path):
    with _client(tmp_path) as client:
        token = _token(client)
        run_id = _create_fixture_run(client, token)
        _wait_completed(client, run_id)
        resp = client.post(
            "/api/v1/suppressions",
            json={"type": "domain", "value": "huadong-zhizao.example.com"},
            headers={"X-SignalLens-Token": token},
        )
        assert resp.status_code == 201
        assert client.get("/api/v1/opportunities").json()["items"] == []


def test_exports_and_compliance_pack(tmp_path):
    with _client(tmp_path) as client:
        token = _token(client)
        run_id = _create_fixture_run(client, token)
        _wait_completed(client, run_id)
        csv_resp = client.get("/api/v1/opportunities.csv", headers={"X-SignalLens-Token": token})
        assert csv_resp.status_code == 200
        assert csv_resp.text.startswith("\ufeff")
        assert "华东智造" in csv_resp.text
        xlsx_resp = client.get("/api/v1/opportunities.xlsx", headers={"X-SignalLens-Token": token})
        assert xlsx_resp.status_code == 200
        assert xlsx_resp.content[:2] == b"PK"
        zip_resp = client.get(f"/api/v1/runs/{run_id}/compliance-pack", headers={"X-SignalLens-Token": token})
        assert zip_resp.status_code == 200
        archive = zipfile.ZipFile(io.BytesIO(zip_resp.content))
        manifest = json.loads(archive.read("manifest.json"))
        assert manifest["truncated"] is False
        assert manifest["total_matched"] == manifest["exported_rows"]
        assert "summary.md" in archive.namelist()


def test_export_limit_exceeded(tmp_path):
    with _client(tmp_path, export_max_rows=0) as client:
        token = _token(client)
        run_id = _create_fixture_run(client, token)
        _wait_completed(client, run_id)
        resp = client.get("/api/v1/opportunities.csv", headers={"X-SignalLens-Token": token})
        assert resp.status_code == 422
        assert resp.json()["detail"]["code"] == "EXPORT_LIMIT_EXCEEDED"
        resp_trunc = client.get(
            "/api/v1/opportunities.csv", params={"truncate": True}, headers={"X-SignalLens-Token": token},
        )
        assert resp_trunc.status_code == 200