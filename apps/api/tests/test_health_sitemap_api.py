"""官网健康检查与 sitemap 端点集成测试（离线 respx）。"""
from __future__ import annotations

from fastapi.testclient import TestClient

from signallens.config import Settings
from signallens.db import Base, build_engine
from signallens.main import create_app
from signallens.providers.http_client import HttpFetcher


def _client(tmp_path) -> TestClient:
    settings = Settings(
        database_url="sqlite:///" + (tmp_path / "a.db").as_posix(),
        data_dir=tmp_path, start_background_workers=False, robots_unknown_policy="allow",
    )
    Base.metadata.create_all(build_engine(settings.database_url))
    return TestClient(create_app(settings))


HTML = '<html><head><title>示例公司官网</title><meta name="description" content="这是示例公司的官方网站，提供工业设备与解决方案。"><link rel="canonical" href="https://example.com/"></head><body><h1>示例公司</h1><img src="logo.png" alt="logo"><p>正文内容</p><script type="application/ld+json">{"@context":"https://schema.org","@type":"Organization","name":"示例公司","url":"https://example.com/"}</script></body></html>'


def test_website_health_endpoint(tmp_path, monkeypatch):
    with _client(tmp_path) as client:
        token = client.get("/api/v1/bootstrap").json()["token"]
        async def fake_request_text(self, _method, url, **kwargs):
            if url.endswith("/robots.txt"):
                return "User-agent: *\nDisallow:\n"
            if url == "https://example.com/":
                return HTML
            return ""

        monkeypatch.setattr(HttpFetcher, "request_text", fake_request_text)
        resp = client.get("/api/v1/website-health", params={"url": "https://example.com/"}, headers={"X-SignalLens-Token": token})
        assert resp.status_code == 200
        body = resp.json()
        assert "score" in body and "grade" in body and "evidence" in body
        assert len(body["evidence"]) == 29


def test_website_health_requires_token(tmp_path):
    with _client(tmp_path) as client:
        resp = client.get("/api/v1/website-health", params={"url": "https://example.com/"})
        assert resp.status_code == 403


def test_sitemap_endpoint(tmp_path, monkeypatch):
    sitemap = '<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"><url><loc>https://example.com/blog/1</loc></url><url><loc>https://example.com/impressum</loc></url><url><loc>https://example.com/products/a</loc></url></urlset>'
    with _client(tmp_path) as client:
        token = client.get("/api/v1/bootstrap").json()["token"]
        async def fake_request_text(self, _method, url, **kwargs):
            if url.endswith("sitemap.xml"):
                return sitemap
            return ""

        monkeypatch.setattr(HttpFetcher, "request_text", fake_request_text)
        resp = client.get("/api/v1/sitemap", params={"url": "https://example.com/sitemap.xml"}, headers={"X-SignalLens-Token": token})
        assert resp.status_code == 200
        body = resp.json()
        assert body["categories"]["blog"] == ["https://example.com/blog/1"]
        assert body["categories"]["legal"] == ["https://example.com/impressum"]
        assert body["categories"]["product"] == ["https://example.com/products/a"]
