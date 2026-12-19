"""Provider 注册表：内置实现 + entry point 自定义适配器。"""
from __future__ import annotations

from collections.abc import Callable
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
from signallens.providers.search_providers import BraveProvider, ExaProvider, TavilyProvider
from signallens.providers.sec_edgar import SecEdgarProvider
from signallens.providers.source_policy import SourcePolicyRegistry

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
) -> list[SearchHit]:
    """按来源策略门禁执行搜索；Tier-1 降级不抛出，Tier-0 失败向上抛。"""
    policies = policies or SourcePolicyRegistry()
    provider = REGISTRY[name]
    if not policies.allowed(name, settings):
        reason = policies.deny_reason(name, settings)
        if provider.tier == "tier1":
            ctx.warn(name, f"降级：{reason}")
            return []
        raise ProviderError(name, reason, code="provider_disabled")
    try:
        return await provider.search(query, ctx, settings)
    except ProviderWarning as warning:
        if provider.tier == "tier1":
            ctx.warn(name, f"降级：{warning.reason}")
            return []
        raise
