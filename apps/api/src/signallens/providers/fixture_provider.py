"""显式 fixture 来源：仅 mode=fixture 使用，产出合成证据。"""
from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from signallens.providers.base import (
    FetchedDocument,
    Provider,
    ProviderError,
    RunContext,
    SearchHit,
)


class FixtureProvider(Provider):
    name = "fixture"
    tier = "tier0"
    terms_status = "approved"

    def documents(self, now: datetime | None = None) -> list[FetchedDocument]:
        now = now or datetime.now(UTC)
        return [
            FetchedDocument(
                provider="fixture",
                source_url="https://fixture.example/company-a/expansion",
                canonical_url="https://fixture.example/company-a/expansion",
                title="示例装备制造公司宣布新建华东生产基地",
                published_at=now,
                raw_excerpt=(
                    "示例装备制造公司（华东智造）宣布投资建设新生产基地，扩建产能以应对新订单；"
                    "采购部联系邮箱 buyer@example.com，电话 021-12345678。"
                ),
                author_publisher="华东智造有限公司",
                signal_hints=["expansion"],
                metadata={
                    "domain": "huadong-zhizao.example.com",
                    "technologies": [],
                    "verification": "fixture",
                    "publisher_role": "first_party",
                    "contact_name": "采购联系人",
                    "industry_code": {"scheme": "GBT_4754_2017_XG1", "code": "342"},
                },
            ),
            FetchedDocument(
                provider="fixture",
                source_url="https://fixture.example/company-a/jd",
                canonical_url="https://fixture.example/company-a/jd",
                title="招聘高级机械工程师（上海）",
                published_at=now,
                raw_excerpt=("华东智造有限公司招聘高级机械工程师，熟悉数控机床与自动化产线。"),
                author_publisher="华东智造有限公司",
                signal_hints=["hiring"],
                metadata={
                    "domain": "huadong-zhizao.example.com",
                    "technologies": ["react"],
                    "verification": "fixture",
                    "industry_code": {"scheme": "GBT_4754_2017_XG1", "code": "342"},
                },
            ),
        ]

    async def search(self, query: str, ctx: RunContext, settings: Any) -> list[SearchHit]:
        raise ProviderError(self.name, "fixture 来源不提供搜索，只提供合成文档", code="not_implemented")