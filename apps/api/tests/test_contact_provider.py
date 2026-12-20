"""ContactProvider 协议：官网公开联系方式与 capabilities 端点。"""
import asyncio

import httpx
import respx
from fastapi.testclient import TestClient

from signallens.config import Settings
from signallens.contacts import suppression_key
from signallens.db import Base, build_engine
from signallens.main import create_app
from signallens.providers.contact_provider import (
    STATUS_NO_PROVIDERS,
    STATUS_OK,
    STATUS_SERVICE_ERROR,
    WebsiteContactProvider,
    run_contact_providers,
)

HTML = (
    "<html><head><title>联系我们</title></head><body>"
    "商务合作请联系 buyer@example.com；电话 021-12345678。</body></html>"
)

ROBOTS_ALLOW = "User-agent: *\nDisallow:\n"
ROBOTS_DENY = "User-agent: *\nDisallow: /\n"


def _settings(tmp_path, **kwargs) -> Settings:
    return Settings(http_min_interval_seconds=0, data_dir=tmp_path, **kwargs)


class _UnconfiguredProvider:
    name = "unconfigured"
    requires_key = True
    key_field = "api_key"

    def is_configured(self, settings):
        return False

    async def run(self, payload, settings):
        return {"status": STATUS_OK, "contacts": []}


def test_website_contacts_returns_page_emails(tmp_path):
    with respx.mock:
        respx.get("https://example.com/robots.txt").mock(
            return_value=httpx.Response(200, text=ROBOTS_ALLOW)
        )
        respx.get("https://example.com/").mock(return_value=httpx.Response(200, text=HTML))
        outcome = asyncio.run(
            WebsiteContactProvider().run({"domain": "example.com"}, _settings(tmp_path))
        )
    assert outcome["status"] == STATUS_OK
    emails = [c["email"] for c in outcome["contacts"] if c["email"]]
    assert emails == ["buyer@example.com"]
    assert all(c["source_url"] == "https://example.com" for c in outcome["contacts"])
    assert all(c["name"] is None and c["title"] is None for c in outcome["contacts"])


def test_website_contacts_robots_blocked_service_error(tmp_path):
    with respx.mock:
        respx.get("https://example.com/robots.txt").mock(
            return_value=httpx.Response(200, text=ROBOTS_DENY)
        )
        outcome = asyncio.run(
            WebsiteContactProvider().run({"domain": "example.com"}, _settings(tmp_path))
        )
    assert outcome["status"] == STATUS_SERVICE_ERROR
    assert outcome["contacts"] == []


def test_website_contacts_suppression_filters(tmp_path):
    with respx.mock:
        respx.get("https://example.com/robots.txt").mock(
            return_value=httpx.Response(200, text=ROBOTS_ALLOW)
        )
        respx.get("https://example.com/").mock(return_value=httpx.Response(200, text=HTML))
        outcome = asyncio.run(
            WebsiteContactProvider().run(
                {
                    "domain": "example.com",
                    "suppressed_keys": [suppression_key("email", "buyer@example.com")],
                },
                _settings(tmp_path),
            )
        )
    assert outcome["status"] == STATUS_OK
    emails = [c["email"] for c in outcome["contacts"] if c["email"]]
    assert emails == []


def test_run_contact_providers_no_providers(tmp_path):
    outcome = asyncio.run(
        run_contact_providers([_UnconfiguredProvider()], {"domain": "example.com"}, _settings(tmp_path))
    )
    assert outcome["status"] == STATUS_NO_PROVIDERS
    assert outcome["contacts"] == []


def _client(tmp_path) -> TestClient:
    settings = Settings(
        database_url="sqlite:///" + (tmp_path / "app.db").as_posix(),
        data_dir=tmp_path, start_background_workers=False,
    )
    Base.metadata.create_all(build_engine(settings.database_url))
    return TestClient(create_app(settings))


def test_capabilities_endpoint_without_token(tmp_path):
    with _client(tmp_path) as client:
        resp = client.get("/api/v1/capabilities")
        assert resp.status_code == 200
        body = resp.json()
        assert body["find_people"] is False
        assert body["find_email"] is False
        assert body["find_phone"] is False
        assert body["verify_email"] is False
        assert body["website_contacts"] is True

