"""可选商业搜索 Provider（默认关闭、BYOK）。"""
from __future__ import annotations

from typing import Any

from signallens.providers.base import Provider, RunContext, SearchHit
from signallens.providers.http_client import HttpFetcher


class TavilyProvider(Provider):
    name = "tavily"
    tier = "optional"
    requires_key = True
    terms_status = "approved"
    terms_url = "https://tavily.com"

    SEARCH_URL = "https://api.tavily.com/search"

    def available(self, settings: Any) -> bool:
        return bool(settings.tavily_api_key)

    async def search(self, query: str, ctx: RunContext, settings: Any) -> list[SearchHit]:
        fetcher = HttpFetcher(
            self.name,
            cache_dir=settings.data_dir / "cache" / self.name,
            cache_ttl=settings.http_cache_ttl_seconds,
                        min_interval=settings.http_min_interval_seconds,
        )
        headers = {"Authorization": f"Bearer {settings.tavily_api_key}"}
        body = {"query": query, "max_results": 8, "search_depth": "basic"}
        try:
            payload = await fetcher.request_json("POST", self.SEARCH_URL, json_body=body, headers=headers)
        finally:
            await fetcher.aclose()
        results = payload.get("results") or []
        return [
            SearchHit(
                provider=self.name, query=query, rank=i + 1,
                title=item.get("title", ""), url=item.get("url", ""),
                snippet=item.get("content", ""), published_at=None, raw=item,
            )
            for i, item in enumerate(results)
        ]


class BraveProvider(Provider):
    name = "brave"
    tier = "optional"
    requires_key = True
    terms_status = "approved"
    terms_url = "https://brave.com/search/api/"

    SEARCH_URL = "https://api.search.brave.com/res/v1/web/search"

    def available(self, settings: Any) -> bool:
        return bool(settings.brave_search_api_key)

    async def search(self, query: str, ctx: RunContext, settings: Any) -> list[SearchHit]:
        fetcher = HttpFetcher(self.name, cache_dir=settings.data_dir / "cache" / self.name)
        headers = {
            "X-Subscription-Token": settings.brave_search_api_key,
            "Accept": "application/json",
        }
        try:
            payload = await fetcher.request_json(
                "GET", self.SEARCH_URL, params={"q": query, "count": 8}, headers=headers
            )
        finally:
            await fetcher.aclose()
        results = (payload.get("web") or {}).get("results") or []
        return [
            SearchHit(
                provider=self.name, query=query, rank=i + 1,
                title=item.get("title", ""), url=item.get("url", ""),
                snippet=item.get("description", ""), published_at=None, raw=item,
            )
            for i, item in enumerate(results)
        ]


class ExaProvider(Provider):
    name = "exa"
    tier = "optional"
    requires_key = True
    terms_status = "approved"
    terms_url = "https://exa.ai"

    SEARCH_URL = "https://api.exa.ai/search"

    def available(self, settings: Any) -> bool:
        return bool(settings.exa_api_key)

    async def search(self, query: str, ctx: RunContext, settings: Any) -> list[SearchHit]:
        fetcher = HttpFetcher(self.name, cache_dir=settings.data_dir / "cache" / self.name)
        headers = {"x-api-key": settings.exa_api_key}
        body = {"query": query, "numResults": 8, "type": "neural"}
        try:
            payload = await fetcher.request_json("POST", self.SEARCH_URL, json_body=body, headers=headers)
        finally:
            await fetcher.aclose()
        results = payload.get("results") or []
        return [
            SearchHit(
                provider=self.name, query=query, rank=i + 1,
                title=item.get("title") or "", url=item.get("url", ""),
                snippet=item.get("text") or "", published_at=None, raw=item,
            )
            for i, item in enumerate(results)
        ]