"""中国政府采购网（Tier-1 可降级）：条款未审时默认禁用；授权后可抓公开列表页。"""
from __future__ import annotations

from typing import Any

from bs4 import BeautifulSoup

from signallens.providers.base import Provider, ProviderWarning, RunContext, SearchHit
from signallens.providers.http_client import HttpFetcher


def parse_notice_rows(html: str) -> list[dict[str, str]]:
    """解析公开列表页（录制 fixture 结构）；找不到则返回空。"""
    soup = BeautifulSoup(html, "html.parser")
    rows: list[dict[str, str]] = []
    for item in soup.select("ul.vT-srch-result-list-bid li"):
        link = item.find("a")
        if link is None:
            continue
        text = item.get_text(" ", strip=True)
        rows.append({"title": link.get_text(strip=True), "url": link.get("href", ""), "raw": text})
    return rows


class CcgpProvider(Provider):
    name = "ccgp"
    tier = "tier1"
    terms_status = "unreviewed"
    terms_url = "http://www.ccgp.gov.cn/"

    SEARCH_URL = "http://search.ccgp.gov.cn/bxsearch"

    async def search(self, query: str, ctx: RunContext, settings: Any) -> list[SearchHit]:
        """条款已审核且获授权时，抓公开列表页并解析；否则降级。"""
        if self.terms_status != "approved" and not settings.allow_unreviewed_tier1:
            raise ProviderWarning(self.name, "来源条款未审核或未获接口授权，默认降级不启用")
        fetcher = HttpFetcher(
            self.name,
            cache_dir=settings.data_dir / "cache" / self.name,
            cache_ttl=settings.http_cache_ttl_seconds,
            min_interval=settings.http_min_interval_seconds,
            robots_policy=settings.robots_unknown_policy,
        )
        params = {
            "searchtype": "1",
            "page_index": "1",
            "bidSort": "0",
            "buyerName": "",
            "projectId": "",
            "pinMu": "0",
            "bidType": "0",
            "dbselect": "bidx",
            "kw": query,
            "start_time": "2026:01:01",
            "end_time": "2026:12:19",
            "timeType": "6",
        }
        try:
            html = await fetcher.request_text("GET", self.SEARCH_URL, params=params)
        finally:
            await fetcher.aclose()
        hits: list[SearchHit] = []
        for rank, row in enumerate(parse_notice_rows(html), start=1):
            hits.append(
                SearchHit(
                    provider=self.name, query=query, rank=rank,
                    title=row["title"], url=row["url"], snippet=row["raw"], locale="zh-CN",
                )
            )
        return hits

    def search_with_page(self, html: str, query: str) -> list[SearchHit]:
        """测试入口：用已抓取页面解析，不触网。"""
        return [
            SearchHit(
                provider=self.name, query=query, rank=rank,
                title=row["title"], url=row["url"], snippet=row["raw"], locale="zh-CN",
            )
            for rank, row in enumerate(parse_notice_rows(html), start=1)
        ]
