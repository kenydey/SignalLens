"""Provider 注册表：内置实现 + entry point 自定义适配器 + 运行预算。"""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from signallens.providers.base import (
    Provider,
    ProviderError,
    ProviderWarning,
    RunContext,
    SearchHit,
)
from signallens.providers.ccgp import CcgpProvider
from signallens.providers.china_media import ChinaMediaProvider
from signallens.providers.cninfo import CninfoProvider
from signallens.providers.company_site import CompanySiteProvider
from signallens.providers.google_news import GoogleNewsProvider
from signallens.providers.search_providers import (
    BraveProvider,
    DuckDuckGoHtmlProvider,
    ExaProvider,
    SerpApiProvider,
    SerperProvider,
    TavilyProvider,
)
from signallens.providers.sec_edgar import SecEdgarProvider
from signallens.providers.source_policy import SourcePolicyRegistry


@dataclass
class ProviderBudget:
    """单次 run 的调用预算：查询数与结果数上限，防止超支。"""

    max_queries: int = 8
    max_results: int = 64
    used_queries: int = 0
    used_results: int = 0
    _hits_cut: int = 0

    def can_query(self) -> bool:
        return self.used_queries < self.max_queries and self.used_results < self.max_results

    def record_query(self) -> None:
        self.used_queries += 1

    def cap_results(self, hits: list) -> list:
        remaining = self.max_results - self.used_results
        kept = hits[:remaining]
        self._hits_cut = len(hits) - len(kept)
        self.used_results += len(kept)
        return kept

    def summary(self) -> dict:
        return {
            "used_queries": self.used_queries,
            "used_results": self.used_results,
            "max_queries": self.max_queries,
            "max_results": self.max_results,
            "hits_cut": self._hits_cut,
        }


REGISTRY: dict[str, Provider] = {
    "cninfo": CninfoProvider(),
    "google_news": GoogleNewsProvider(),
    "sec_edgar": SecEdgarProvider(),
    "ccgp": CcgpProvider(),
    "china_media": ChinaMediaProvider(),
    "company_site": CompanySiteProvider(),
    "tavily": TavilyProvider(),
    "brave": BraveProvider(),
    "exa": ExaProvider(),
    "duckduckgo_html": DuckDuckGoHtmlProvider(),
    "serper": SerperProvider(),
    "serpapi": SerpApiProvider(),
}


def register_provider(provider: Provider) -> None:
    """注册自定义 provider（entry point 或测试注入）。"""
    if provider.name in REGISTRY:
        raise ValueError(f"provider 已存在: {provider.name}")
    REGISTRY[provider.name] = provider


def load_entry_point_providers(group: str = "signallens.search_providers") -> int:
    """从 Python entry point 加载自定义 Provider；返回加载数量。"""
    try:
        from importlib.metadata import entry_points

        loaded = 0
        for ep in entry_points(group=group):
            factory: Callable[[], Provider] = ep.load()
            register_provider(factory())
            loaded += 1
        return loaded
    except Exception as exc:  # 自定义适配器错误不能拖垮内置来源
        raise ProviderError("registry", f"entry point 加载失败: {exc}", code="entrypoint_error") from exc


async def run_search(
    name: str, query: str, ctx: RunContext, settings: Any,
    policies: SourcePolicyRegistry | None = None,
    budget: ProviderBudget | None = None,
) -> list[SearchHit]:
    """按来源策略门禁执行搜索；Tier-1 降级不抛出，Tier-0 失败向上抛。"""
    policies = policies or SourcePolicyRegistry()
    provider = REGISTRY[name]
    if budget is not None and not budget.can_query():
        ctx.warn(name, "预算耗尽：本轮不再发起查询")
        return []
    if not policies.allowed(name, settings):
        reason = policies.deny_reason(name, settings)
        if provider.tier == "tier1":
            ctx.warn(name, f"降级：{reason}")
            return []
        raise ProviderError(name, reason, code="provider_disabled")
    if budget is not None:
        budget.record_query()
    try:
        hits = await provider.search(query, ctx, settings)
    except (ProviderWarning, ProviderError) as exc:
        if provider.tier == "tier1":
            reason = exc.reason if isinstance(exc, ProviderWarning) else str(exc)
            ctx.warn(name, f"降级：{reason}")
            return []
        raise
    if budget is not None:
        return budget.cap_results(hits)
    return hits