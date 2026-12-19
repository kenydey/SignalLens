"""实体解析：严格合并规则 + 未解决线索队列。"""
from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from signallens.evidence_store import canonical_domain
from signallens.models import Company, CompanyMerge, UnresolvedLead


def _has_external_id(company: Company, key: str, value: str) -> bool:
    return str(company.external_ids.get(key, "")) == value


def resolve_or_create_company(
    session: Session,
    name: str,
    domain: str | None = None,
    *,
    external_ids: dict[str, str] | None = None,
) -> tuple[Company, bool]:
    """严格解析：域名或外部 ID 命中才复用；仅同名不合并。返回 (company, created)。"""
    external_ids = external_ids or {}
    domain_norm = canonical_domain(domain) if domain else None

    if domain_norm:
        existing = session.scalar(select(Company).where(Company.canonical_domain == domain_norm))
        if existing is not None:
            if name and name != existing.name and name not in existing.aliases:
                existing.aliases = [*existing.aliases, name]
            return existing, False

    for key, value in external_ids.items():
        candidates = session.scalars(
            select(Company).where(Company.external_ids.is_not(None))
        ).all()
        for candidate in candidates:
            if _has_external_id(candidate, key, value):
                return candidate, False

    company = Company(
        name=name,
        domain=domain_norm,
        canonical_domain=domain_norm,
        country=external_ids.get("country"),
        external_ids=external_ids,
        aliases=[],
        resolution_status="resolved" if domain_norm else "unresolved",
    )
    session.add(company)
    session.flush()
    return company, True


def record_unresolved_lead(
    session: Session,
    run_id: int,
    *,
    source_url: str,
    title: str,
    reason: str,
    payload: dict[str, Any] | None = None,
) -> UnresolvedLead:
    lead = UnresolvedLead(
        run_id=run_id,
        source_url=source_url,
        title=title,
        reason=reason,
        raw_payload=payload or {},
        status="unresolved",
    )
    session.add(lead)
    session.flush()
    return lead


def merge_companies(
    session: Session,
    from_company_id: int,
    to_company_id: int,
    *,
    rule: str,
    note: str = "",
) -> CompanyMerge:
    """记录合并日志；合并只发生在已命中的域名/外部 ID 场景。"""
    merge = CompanyMerge(
        from_company_id=from_company_id, to_company_id=to_company_id, rule=rule, note=note,
    )
    session.add(merge)
    session.flush()
    return merge
