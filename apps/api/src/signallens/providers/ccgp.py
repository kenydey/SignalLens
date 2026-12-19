"""中国政府采购网（Tier-1 可降级）：条款未审时默认禁用；解析器用录制 HTML fixture 测试。"""
from __future__ import annotations

from typing import Any

from bs4 import BeautifulSoup

from signallens.providers.base import Provider, ProviderWarning, RunContext, SearchHit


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
        raise ProviderWarning(self.name, "来源条款未审核或未获接口授权，默认降级不启用")

    def search_with_page(self, html: str, query: str) -> list[SearchHit]:
        """测试入口：用已抓取页面解析，不触网。"""
        hits: list[SearchHit] = []
        for rank, row in enumerate(parse_notice_rows(html), start=1):
            hits.append(
                SearchHit(
                    provider=self.name, query=query, rank=rank,
                    title=row["title"], url=row["url"], snippet=row["raw"], locale="zh-CN",
                )
            )
        return hits