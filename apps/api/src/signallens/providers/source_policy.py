"""来源策略注册表：条款未审或禁止自动化的来源默认不启用。"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class SourcePolicy:
    name: str
    tier: str  # tier0 | tier1 | optional
    requires_key: bool = False
    terms_status: str = "unreviewed"  # unreviewed | approved | denied
    terms_url: str = ""
    key_field: str = ""


DEFAULT_POLICIES: dict[str, SourcePolicy] = {
    "cninfo": SourcePolicy("cninfo", "tier0", terms_status="approved",
                           terms_url="http://www.cninfo.com.cn/"),
    "google_news": SourcePolicy("google_news", "tier0", terms_status="approved",
                                terms_url="https://news.google.com/rss"),
    "public_ats": SourcePolicy("public_ats", "tier0", terms_status="approved",
                               terms_url="https://www.greenhouse.io/"),
    "company_site": SourcePolicy("company_site", "tier0", terms_status="approved"),
    "ccgp": SourcePolicy("ccgp", "tier1", terms_status="unreviewed",
                         terms_url="http://www.ccgp.gov.cn/"),
    "sec_edgar": SourcePolicy("sec_edgar", "tier1", terms_status="approved",
                              terms_url="https://www.sec.gov/edgar"),
    "china_media": SourcePolicy("china_media", "tier1", terms_status="unreviewed"),
    "duckduckgo_html": SourcePolicy(
        "duckduckgo_html", "tier1", terms_status="unreviewed",
        terms_url="https://html.duckduckgo.com/html/",
    ),
    "tavily": SourcePolicy("tavily", "optional", requires_key=True, key_field="tavily_api_key",
                           terms_url="https://tavily.com"),
    "brave": SourcePolicy("brave", "optional", requires_key=True, key_field="brave_search_api_key",
                          terms_url="https://brave.com/search/api/"),
    "exa": SourcePolicy("exa", "optional", requires_key=True, key_field="exa_api_key",
                        terms_url="https://exa.ai")
}


class SourcePolicyRegistry:
    def __init__(self, policies: dict[str, SourcePolicy] | None = None):
        self.policies = policies or dict(DEFAULT_POLICIES)

    def policy(self, name: str) -> SourcePolicy:
        return self.policies[name]

    def allowed(self, name: str, settings: Any) -> bool:
        policy = self.policies[name]
        if policy.terms_status == "denied":
            return False
        if policy.requires_key and not getattr(settings, policy.key_field, ""):
            return False
        if policy.tier == "tier1" and policy.terms_status == "unreviewed":
            return bool(getattr(settings, "allow_unreviewed_tier1", False))
        return True

    def deny_reason(self, name: str, settings: Any) -> str:
        policy = self.policies[name]
        if policy.terms_status == "denied":
            return "条款禁止自动化，来源禁用"
        if policy.requires_key and not getattr(settings, policy.key_field, ""):
            return "未配置 API key"
        if policy.tier == "tier1" and policy.terms_status == "unreviewed":
            return "来源条款未审核，默认禁用；审核通过后再启用"
        return "unknown"