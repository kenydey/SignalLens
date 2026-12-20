# SPDX-License-Identifier: Apache-2.0
"""ContactProvider 协议：只允许公开业务联系方式型 provider，禁止猜测类能力。

能力边界（SignalLens 不变量）：
- 只采公开页面已存在的邮箱/电话/姓名（禁止 find-email / find-phone 模式猜测）；
- 缺失是常态，不补全；结果可过 suppression 哈希键过滤。
"""
from __future__ import annotations

from typing import Any, Protocol

from signallens.contacts import extract_contact_points, filter_suppressed_points
from signallens.providers.base import ProviderError, RunContext
from signallens.providers.company_site import CompanySiteProvider

STATUS_OK = "ok"
STATUS_NO_PROVIDERS = "no_providers"
STATUS_SERVICE_ERROR = "service_error"

# ContactOutcome: {status: ok|no_providers|service_error, contacts: list[dict]}
# 每个 contact: {name, title, email, phone, source_url}，全部来自公开页面。
ContactOutcome = dict[str, Any]


class ContactProvider(Protocol):
    """公开联系方式 provider 协议（P2 可新增经授权的数据源实现）。"""

    name: str
    requires_key: bool
    key_field: str | None

    def is_configured(self, settings: Any) -> bool: ...

    async def run(self, payload: dict[str, Any], settings: Any) -> ContactOutcome: ...


class WebsiteContactProvider:
    """官网公开联系方式（Tier-0，无 key）：company_site 抓官网 + 页面已有值。"""

    name = "website_contacts"
    requires_key = False
    key_field = None

    def is_configured(self, settings: Any) -> bool:
        return True  # 未配置视为已配置（无 key）

    async def run(self, payload: dict[str, Any], settings: Any) -> ContactOutcome:
        domain = str(payload.get("domain") or "").strip()
        url = str(payload.get("url") or "").strip()
        if not url and domain:
            url = "https://" + domain.lstrip("/")
        if not url:
            return {"status": STATUS_SERVICE_ERROR, "contacts": []}
        provider = CompanySiteProvider()
        try:
            doc = await provider.fetch_document(url, RunContext(), settings)
        except ProviderError:
            return {"status": STATUS_SERVICE_ERROR, "contacts": []}
        points = extract_contact_points(doc)
        suppressed_keys = payload.get("suppressed_keys")
        if suppressed_keys:
            points = filter_suppressed_points(points, set(suppressed_keys))
        contacts = [
            {
                "name": None,
                "title": None,
                "email": point.value if point.kind == "email" else None,
                "phone": point.value if point.kind == "phone" else None,
                "source_url": point.source_url or doc.source_url,
            }
            for point in points
        ]
        return {"status": STATUS_OK, "contacts": contacts}


async def run_contact_providers(
    providers: list[ContactProvider], payload: dict[str, Any], settings: Any,
) -> ContactOutcome:
    """按配置状态分派；全部失败 service_error，无可用 provider 则 no_providers。"""
    configured = [provider for provider in providers if provider.is_configured(settings)]
    if not configured:
        return {"status": STATUS_NO_PROVIDERS, "contacts": []}
    contacts: list[dict[str, Any]] = []
    failures: list[str] = []
    ok = False
    for provider in configured:
        outcome: ContactOutcome | None
        try:
            outcome = await provider.run(payload, settings)
        except Exception as exc:  # noqa: BLE001 - 单 provider 失败继续下一个，不抛穿端点
            failures.append(f"{provider.name}: {type(exc).__name__}")
            outcome = None
        if outcome is None:
            continue
        if outcome.get("status") == STATUS_OK:
            ok = True
            contacts.extend(outcome.get("contacts") or [])
    if not ok:
        return {"status": STATUS_SERVICE_ERROR, "contacts": []}
    return {"status": STATUS_OK, "contacts": contacts}

