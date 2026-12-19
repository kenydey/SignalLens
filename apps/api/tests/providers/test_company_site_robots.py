"""公司主页抓取的 robots 门禁测试。"""
import asyncio

import httpx
import pytest
import respx

from signallens.config import Settings
from signallens.providers.base import ProviderError, RunContext
from signallens.providers.company_site import CompanySiteProvider

HTML = "<html><head><title>示例公司</title></head><body><script src=\"/_next/static/app.js\"></script></body></html>"


def _settings(tmp_path, **kwargs) -> Settings:
    return Settings(http_min_interval_seconds=0, data_dir=tmp_path, **kwargs)


def test_robots_disallow_blocks(tmp_path):
    with respx.mock:
        respx.get("https://example.com/robots.txt").mock(
            return_value=httpx.Response(200, text="User-agent: *\nDisallow: /\n")
        )
        with pytest.raises(ProviderError) as exc:
            asyncio.run(
                CompanySiteProvider().fetch_document(
                    "https://example.com/", RunContext(), _settings(tmp_path)
                )
            )
    assert exc.value.code == "robots_blocked"


def test_robots_allow_fetches(tmp_path):
    with respx.mock:
        respx.get("https://example.com/robots.txt").mock(
            return_value=httpx.Response(200, text="User-agent: *\nDisallow:\n")
        )
        respx.get("https://example.com/").mock(return_value=httpx.Response(200, text=HTML))
        doc = asyncio.run(
            CompanySiteProvider().fetch_document(
                "https://example.com/", RunContext(), _settings(tmp_path)
            )
        )
    assert "next.js" in doc.metadata["technologies"]


def test_robots_unavailable_conservative_deny(tmp_path):
    with respx.mock:
        respx.get("https://example.com/robots.txt").mock(return_value=httpx.Response(404))
        with pytest.raises(ProviderError):
            asyncio.run(
                CompanySiteProvider().fetch_document(
                    "https://example.com/", RunContext(), _settings(tmp_path, robots_unknown_policy="deny")
                )
            )


def test_robots_unavailable_allow_policy(tmp_path):
    with respx.mock:
        respx.get("https://example.com/robots.txt").mock(return_value=httpx.Response(404))
        respx.get("https://example.com/").mock(return_value=httpx.Response(200, text=HTML))
        doc = asyncio.run(
            CompanySiteProvider().fetch_document(
                "https://example.com/", RunContext(), _settings(tmp_path, robots_unknown_policy="allow")
            )
        )
    assert doc.content_hash
