"""SEC EDGAR 全文检索（Tier-1）：按目标主体启用，遵守 fair access。"""
from __future__ import annotations

from typing import Any

from signallens.providers.base import Provider, RunContext, SearchHit
from signallens.providers.http_client import HttpFetcher


class SecEdgarProvider(Provider):
    name = "sec_edgar"
    tier = "tier1"
    terms_status = "approved"
    terms_url = "https://www.sec.gov/edgar"

    SEARCH_URL = "https://efts.sec.gov/LATEST/search-index"

    async def search(self, query: str, ctx: RunContext, settings: Any) -> list[SearchHit]:
        fetcher = HttpFetcher(
            self.name,
            cache_dir=settings.data_dir / "cache" / self.name,
            cache_ttl=settings.http_cache_ttl_seconds,
                        min_interval=settings.http_min_interval_seconds,
        )
        headers = {"User-Agent": settings.sec_user_agent}
        quoted = chr(34) + query + chr(34)
        params = {"q": quoted, "dateRange": "custom", "startdt": "", "enddt": "", "forms": "8-K,1-U,D"}
        try:
            payload = await fetcher.request_json("GET", self.SEARCH_URL, params=params, headers=headers)
        finally:
            await fetcher.aclose()
        hits: list[SearchHit] = []
        for rank, item in enumerate((payload.get("hits") or {}).get("hits") or [], start=1):
            source = item.get("_source") or {}
            names = source.get("display_names") or []
            accession = source.get("adsh") or ""
            hits.append(
                SearchHit(
                    provider=self.name,
                    query=query,
                    rank=rank,
                    title=", ".join(names),
                    url=f"https://www.sec.gov/Archives/edgar/data/{accession}.txt" if accession else "",
                    snippet="",
                    locale="en-US",
                    published_at=None,
                    raw=source,
                )
            )
        return hits