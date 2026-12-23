"""可选商业搜索 Provider（默认关闭、BYOK）+ DDG HTML 降级源。"""
from __future__ import annotations

from typing import Any
from urllib.parse import parse_qs, urlparse

from bs4 import BeautifulSoup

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


class SerperProvider(Provider):
    name = "serper"
    tier = "optional"
    requires_key = True
    terms_status = "approved"
    terms_url = "https://serper.dev"

    SEARCH_URL = "https://google.serper.dev/search"

    def available(self, settings: Any) -> bool:
        return bool(settings.serper_api_key)

    async def search(self, query: str, ctx: RunContext, settings: Any) -> list[SearchHit]:
        fetcher = HttpFetcher(
            self.name,
            cache_dir=settings.data_dir / "cache" / self.name,
            cache_ttl=settings.http_cache_ttl_seconds,
            min_interval=settings.http_min_interval_seconds,
        )
        headers = {"X-API-KEY": settings.serper_api_key, "Content-Type": "application/json"}
        body = {"q": query, "num": 8}
        try:
            payload = await fetcher.request_json("POST", self.SEARCH_URL, json_body=body, headers=headers)
        finally:
            await fetcher.aclose()
        organic = payload.get("organic") or []
        return [
            SearchHit(
                provider=self.name, query=query, rank=i + 1,
                title=item.get("title", ""), url=item.get("link", ""),
                snippet=item.get("snippet", ""), published_at=None, raw=item,
            )
            for i, item in enumerate(organic)
        ]


class SerpApiProvider(Provider):
    name = "serpapi"
    tier = "optional"
    requires_key = True
    terms_status = "approved"
    terms_url = "https://serpapi.com"

    SEARCH_URL = "https://serpapi.com/search.json"

    def available(self, settings: Any) -> bool:
        return bool(settings.serpapi_api_key)

    async def search(self, query: str, ctx: RunContext, settings: Any) -> list[SearchHit]:
        fetcher = HttpFetcher(
            self.name,
            cache_dir=settings.data_dir / "cache" / self.name,
            cache_ttl=settings.http_cache_ttl_seconds,
            min_interval=settings.http_min_interval_seconds,
        )
        params = {"engine": "google", "q": query, "num": 8, "api_key": settings.serpapi_api_key}
        try:
            payload = await fetcher.request_json("GET", self.SEARCH_URL, params=params)
        finally:
            await fetcher.aclose()
        results = payload.get("organic_results") or []
        return [
            SearchHit(
                provider=self.name, query=query, rank=i + 1,
                title=item.get("title", ""), url=item.get("link", ""),
                snippet=item.get("snippet", ""), published_at=None, raw=item,
            )
            for i, item in enumerate(results)
        ]


class DuckDuckGoHtmlProvider(Provider):
    """DDG HTML 结果页解析（选择器源自 intent-engine scraper.py，MIT）。

    Tier-1 且 terms_status=unreviewed：默认由 source_policy 禁用，仅供显式开启。
    """

    name = "duckduckgo_html"
    tier = "tier1"
    terms_status = "unreviewed"
    terms_url = "https://html.duckduckgo.com/html/"

    SEARCH_URL = "https://html.duckduckgo.com/html/"

    @staticmethod
    def _unpack_uddg(href: str) -> str:
        """解 DDG 重定向包装 uddg= 参数。"""
        if "duckduckgo.com" in href:
            query = parse_qs(urlparse(href).query)
            target = query.get("uddg", [""])[0]
            if target:
                return target
        return href

    async def search(self, query: str, ctx: RunContext, settings: Any) -> list[SearchHit]:
        from signallens.providers.http_client import HttpFetcher

        fetcher = HttpFetcher(
            self.name,
            cache_dir=settings.data_dir / "cache" / self.name,
            cache_ttl=settings.http_cache_ttl_seconds,
            min_interval=settings.http_min_interval_seconds,
            robots_policy=settings.robots_unknown_policy,
        )
        try:
            html = await fetcher.request_text("GET", self.SEARCH_URL, params={"q": query})
        finally:
            await fetcher.aclose()
        soup = BeautifulSoup(html, "html.parser")
        hits: list[SearchHit] = []
        for rank, result in enumerate(soup.select(".result"), start=1):
            link = result.select_one(".result__a")
            if link is None:
                continue
            snippet_node = result.select_one(".result__snippet")
            hits.append(
                SearchHit(
                    provider=self.name,
                    query=query,
                    rank=rank,
                    title=link.get_text(strip=True),
                    url=self._unpack_uddg(link.get("href", "")),
                    snippet=snippet_node.get_text(strip=True) if snippet_node else "",
                    locale="",
                    published_at=None,
                )
            )
        return hits
