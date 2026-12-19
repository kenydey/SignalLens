"""共享 HTTP 客户端：SSRF、重试、认证错误、缓存。"""
import asyncio

import httpx
import pytest
import respx

from signallens.providers.base import ProviderError
from signallens.providers.http_client import HttpFetcher, validate_url
from signallens.providers.robots import is_path_allowed, parse_robots_rules


def test_ssrf_blocks_private_and_non_http():
    with pytest.raises(ProviderError):
        validate_url("http://127.0.0.1/private")
    with pytest.raises(ProviderError):
        validate_url("http://192.168.1.10/x")
    with pytest.raises(ProviderError):
        validate_url("file:///etc/passwd")
    with pytest.raises(ProviderError):
        validate_url("ftp://example.com/x")


def test_retry_on_429_then_success():
    with respx.mock:
        route = respx.get("https://example.com/x").mock(
            side_effect=[
                httpx.Response(429, headers={"Retry-After": "0"}),
                httpx.Response(200, json={"ok": True}),
            ]
        )
        fetcher = HttpFetcher("test", min_interval=0, max_retries=1)
        result = asyncio.run(fetcher.request_json("GET", "https://example.com/x"))
        asyncio.run(fetcher.aclose())
    assert result == {"ok": True}
    assert route.call_count == 2


def test_401_fails_without_retry():
    with respx.mock:
        route = respx.get("https://example.com/x").mock(return_value=httpx.Response(401))
        fetcher = HttpFetcher("test", min_interval=0, max_retries=3)
        with pytest.raises(ProviderError) as exc:
            asyncio.run(fetcher.request_json("GET", "https://example.com/x"))
        asyncio.run(fetcher.aclose())
    assert exc.value.code == "auth_error"
    assert route.call_count == 1


def test_cache_avoids_second_request(tmp_path):
    with respx.mock:
        route = respx.get("https://example.com/cached").mock(
            return_value=httpx.Response(200, json={"v": 1})
        )
        fetcher = HttpFetcher("test", min_interval=0, cache_dir=tmp_path, cache_ttl=3600)
        first = asyncio.run(fetcher.request_json("GET", "https://example.com/cached"))
        second = asyncio.run(fetcher.request_json("GET", "https://example.com/cached"))
        asyncio.run(fetcher.aclose())
    assert first == second == {"v": 1}
    assert route.call_count == 1


def test_robots_longest_prefix():
    allow, disallow = parse_robots_rules("User-agent: *\nDisallow: /private\nAllow: /private/public\n")
    assert is_path_allowed("/public", allow, disallow) is True
    assert is_path_allowed("/private/x", allow, disallow) is False
    assert is_path_allowed("/private/public/x", allow, disallow) is True