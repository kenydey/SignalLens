"""官网健康检查与 sitemap 端点集成测试（离线；provider 层打桩）。"""
from __future__ import annotations

from fastapi.testclient import TestClient

from signallens.config import Settings
from signallens.db import Base, build_engine
from signallens.main import create_app


def _client(tmp_path) -> TestClient:
    settings = Settings(
        database_url="sqlite:///" + (tmp_path / "a.db").as_posix(),
        data_dir=tmp_path, start_background_workers=False, robots_unknown_policy="allow",
    )
    Base.metadata.create_all(build_engine(settings.database_url))
    return TestClient(create_app(settings))


def test_website_health_endpoint(tmp_path, monkeypatch):
    async def fake_health(url: str, _settings) -> dict:
        return {
            "url": url, "score": 80.0, "max_score": 100.0, "grade": "A",
            "checks_passed": 20, "checks_failed": 9, "issues": [{"check": "title_tag"}],
            "tier_details": {}, "fetch_time_ms": 1,
            "evidence": [{"check": "title_tag", "severity": "notice", "source_url": url} for _ in range(29)],
        }

    monkeypatch.setattr("signallens.providers.website_health.run_health_check", fake_health)
    with _client(tmp_path) as client:
        token = client.get("/api/v1/bootstrap").json()["token"]
        resp = client.get("/api/v1/website-health", params={"url": "https://example.com/"}, headers={"X-SignalLens-Token": token})
    assert resp.status_code == 200
    body = resp.json()
    assert body["grade"] == "A" and len(body["evidence"]) == 29


def test_website_health_requires_token(tmp_path):
    with _client(tmp_path) as client:
        resp = client.get("/api/v1/website-health", params={"url": "https://example.com/"})
        assert resp.status_code == 403


def test_sitemap_endpoint(tmp_path, monkeypatch):
    async def fake_sitemap(url: str, _settings) -> dict:
        return {
            "total_pages": 3,
            "categories": {
                "blog": ["https://example.com/blog/1"],
                "legal": ["https://example.com/impressum"],
                "product": ["https://example.com/products/a"],
            },
            "truncated": False,
            "evidence": [],
            "url": url,
        }

    monkeypatch.setattr("signallens.providers.sitemap_crawler.crawl_sitemap", fake_sitemap)
    with _client(tmp_path) as client:
        token = client.get("/api/v1/bootstrap").json()["token"]
        resp = client.get("/api/v1/sitemap", params={"url": "https://example.com/sitemap.xml"}, headers={"X-SignalLens-Token": token})
    assert resp.status_code == 200
    body = resp.json()
    assert body["categories"]["blog"] == ["https://example.com/blog/1"]
    assert body["categories"]["legal"] == ["https://example.com/impressum"]
    assert body["categories"]["product"] == ["https://example.com/products/a"]
