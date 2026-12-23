"""run 管线：provider → 文档 → 实体/证据 → 信号 → 门禁/评分 → 商机。"""
from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from signallens.contacts import extract_contact_points, filter_suppressed_points
from signallens.db import build_engine, build_session_factory
from signallens.entities import record_unresolved_lead, resolve_or_create_company
from signallens.events import EVENT_COMPLETED, EVENT_FAILED, EVENT_STAGE_CHANGED, append_event
from signallens.evidence_store import EvidenceStore, canonical_domain
from signallens.icp import evaluate_hard_gates
from signallens.llm import rule_explanation
from signallens.models import (
    CompanyIndustry,
    Contact,
    ContactPoint,
    ICPProfile,
    Opportunity,
    OpportunityEvidence,
    RunEvidence,
    SearchRun,
    Signal,
    SignalEvidence,
    Suppression,
    UnresolvedLead,
)
from signallens.providers.base import FetchedDocument, RunContext
from signallens.providers.fixture_provider import FixtureProvider
from signallens.providers.http_client import HttpFetcher
from signallens.providers.queryplan import build_query_plan
from signallens.providers.registry import ProviderBudget, run_search
from signallens.providers.robots import check_robots_allowed
from signallens.scoring import buying_stage, compute_scores
from signallens.scoring.icp_dimensions import score_dimensions
from signallens.signals import (
    TYPE_PATTERNS,
    JobSignalExtractor,
    SignalDraft,
    detect_keyword_signals,
)


def _deadline_exceeded(started_at: datetime, timeout_seconds: int) -> bool:
    return datetime.now(UTC) - started_at > timedelta(seconds=timeout_seconds)


def _icp_dict(profile: ICPProfile) -> dict[str, Any]:
    return {
        "name": profile.name,
        "keywords": profile.keywords or [],
        "signal_types": profile.signal_types or [],
        "time_window_days": profile.time_window_days,
        "industry_filter": profile.industry_filter or {},
        "exclusions": profile.exclusions or {},
        "seed_domains": profile.seed_domains or [],
        "enrichment": profile.enrichment or {},
    }


def _signals_for_doc(doc: FetchedDocument, enabled_types: list[str]) -> list[SignalDraft]:
    drafts = list(detect_keyword_signals(doc, enabled_types))
    drafts.extend(JobSignalExtractor().extract(doc))
    return drafts


def process_document(
    session: Session, doc: FetchedDocument, run: SearchRun, icp: dict[str, Any], settings: Any,
) -> None:
    """实体解析 → 证据落库 → 信号 → 门禁/评分 → 商机（无证据不产出）。"""
    domain = doc.metadata.get("domain") or canonical_domain(doc.source_url)
    company, _created = resolve_or_create_company(session, doc.author_publisher or doc.title or "未知公司", domain)
    store = EvidenceStore(session, run.id)
    evidence, _reused = store.store(doc, company_id=company.id)
    doc.metadata["evidence_id"] = evidence.id
    drafts = _signals_for_doc(doc, icp["signal_types"] or list(TYPE_PATTERNS.keys()))
    # 行业归属来自文档元数据（有来源才写，不猜）
    industry_meta = doc.metadata.get("industry_code")
    industries: list[tuple[str, str]] = []
    if industry_meta and industry_meta.get("scheme") and industry_meta.get("code"):
        existing_ci = session.scalar(
            select(CompanyIndustry).where(
                CompanyIndustry.company_id == company.id,
                CompanyIndustry.scheme == industry_meta["scheme"],
                CompanyIndustry.code == industry_meta["code"],
            )
        )
        if existing_ci is None:
            session.add(
                CompanyIndustry(
                    company_id=company.id, scheme=industry_meta["scheme"], code=industry_meta["code"],
                    source=doc.source_url, is_primary=True,
                )
            )
        industries.append((industry_meta["scheme"], industry_meta["code"]))
    suppressed = bool(
        session.query(Suppression)
        .filter(Suppression.type == "domain", Suppression.value == company.canonical_domain)
        .first()
    )
    gate = evaluate_hard_gates(session, company, industries, drafts, icp, now=datetime.now(UTC), suppressed=suppressed)
    if not gate.passed:
        record_unresolved_lead(
            session, run.id, source_url=doc.source_url, title=doc.title,
            reason=gate.reason_text[:120], payload={"signal_types": sorted({d.signal_type for d in drafts})},
        )
        return
    signal_rows: list[Signal] = []
    for draft in drafts:
        row = Signal(
            company_id=company.id, run_id=run.id, signal_type=draft.signal_type,
            published_at=draft.published_at, attributes=draft.attributes, strength=draft.strength,
        )
        session.add(row)
        session.flush()
        session.add(SignalEvidence(signal_id=row.id, evidence_id=evidence.id, quote=draft.quote[:500]))
        signal_rows.append(row)
    fit_conditions = {"industry": "match" if industries else "unknown"}
    mask = {st: (st in {d.signal_type for d in drafts}) for st in (icp["signal_types"] or [])}
    score = compute_scores(
        signals=drafts, icp=icp, fit_conditions=fit_conditions,
        source_quality=0.7, corroboration=0.5, now=datetime.now(UTC), requested_mask=mask or None,
    )
    stage = buying_stage(drafts, now=datetime.now(UTC))
    explanation = _explain(settings, company.name, drafts, stage, evidence)
    opportunity = Opportunity(
        company_id=company.id, run_id=run.id,
        total_score=score.total, fit_score=score.fit, trigger_score=score.trigger,
        confidence=score.confidence, score_version=score.score_version,
        partial_score=score.partial_score, buying_stage=stage,
        rationale=explanation["rationale"], generated_by=explanation.get("generated_by", "rules"),
        recommended_next_action=explanation["recommended_next_action"],
    )
    session.add(opportunity)
    session.flush()
    session.add(OpportunityEvidence(opportunity_id=opportunity.id, evidence_id=evidence.id))
    from signallens.webhook import deliver_webhook

    deliver_webhook(session, settings, opportunity)
    points = extract_contact_points(doc)
    suppressed_keys = {s.value for s in session.query(Suppression).all() if s.type in ("email", "phone")}
    points = filter_suppressed_points(points, suppressed_keys)
    contact_id = None
    contact_name = doc.metadata.get("contact_name")
    if points and contact_name:
        contact = Contact(
            company_id=company.id, name=contact_name, title=doc.metadata.get("contact_title"),
            source_url=doc.source_url, fetched_at=doc.fetched_at, evidence_id=evidence.id,
            verification="fixture" if run.mode == "fixture" else "unverified",
        )
        session.add(contact)
        session.flush()
        contact_id = contact.id
    for point in points:
        session.add(
            ContactPoint(
                contact_id=contact_id, company_id=company.id, kind=point.kind, value=point.value,
                normalized=point.normalized, scope="contact", source_url=point.source_url,
                fetched_at=point.fetched_at, evidence_id=evidence.id,
            )
        )
    # 可选官网富化：website_health / sitemap（仅对官网文档，且 run 显式开启）
    enrichment = icp.get("enrichment") or {}
    if doc.provider == "company_site":
        import asyncio as _asyncio
        import json as _json

        if enrichment.get("website_health"):
            from signallens.providers.website_health import run_health_check

            try:
                health = _asyncio.run(run_health_check(doc.source_url, settings))
                grade = health.get("grade", "F")
                summary = {"score": health.get("score", 0), "grade": grade, "issues": (health.get("issues") or [])[:10]}
                store.store(
                    FetchedDocument(
                        provider="website_health",
                        source_url=doc.source_url,
                        canonical_url=doc.source_url,
                        title="官网健康检查 " + grade,
                        published_at=None,
                        raw_excerpt=_json.dumps(summary, ensure_ascii=False)[:2000],
                        author_publisher=doc.author_publisher,
                        metadata={"kind": "website_health", "score": health.get("score", 0), "grade": grade},
                    ),
                    company_id=company.id,
                )
            except Exception as exc:  # noqa: BLE001 - 富化失败不阻塞管线
                run.warnings = [*run.warnings, "website_health: " + str(exc)[:200]]
        if enrichment.get("sitemap"):
            from signallens.providers.sitemap_crawler import crawl_sitemap

            try:
                sitemap_url = doc.source_url.rstrip("/") + "/sitemap.xml"
                result = _asyncio.run(crawl_sitemap(sitemap_url, settings))
                if result.get("total_pages", 0) > 0:
                    summary = {key: len(values) for key, values in result.get("categories", {}).items()}
                    store.store(
                        FetchedDocument(
                            provider="sitemap_crawler",
                            source_url=sitemap_url,
                            canonical_url=sitemap_url,
                            title="sitemap 结构",
                            published_at=None,
                            raw_excerpt=_json.dumps(summary, ensure_ascii=False)[:2000],
                            author_publisher=doc.author_publisher,
                            metadata={"kind": "sitemap", "total_pages": result["total_pages"]},
                        ),
                        company_id=company.id,
                    )
            except Exception as exc:  # noqa: BLE001 - 富化失败不阻塞管线
                run.warnings = [*run.warnings, "sitemap_crawler: " + str(exc)[:200]]
    session.flush()
    contact_rows = session.query(ContactPoint).filter(ContactPoint.company_id == company.id).all()
    evidence_count = session.query(RunEvidence).filter(RunEvidence.run_id == run.id).count()
    opportunity.dimension_scores = {
        name: {"score": dim["score"], "max": dim["max"], "reasons": dim["reasons"], "available": dim["available"]}
        for name, dim in score_dimensions(
            session, company=company, industries=industries, icp=icp,
            signals=drafts, contacts=contact_rows, evidence_count=evidence_count,
        ).items()
    }


def _explain(settings: Any, company_name: str, drafts: list[Any], stage: str, evidence: Any) -> dict[str, Any]:
    """LLM 解释（受约束：引用必须逐字命中 Evidence 原文）→ 任何失败回退规则模板。"""
    from signallens.llm import EXPLANATION_SYSTEM_PROMPT, LlmRouter, explain_or_fallback

    fallback = rule_explanation(company_name, drafts, stage)
    if str(getattr(settings, "llm_enabled", "off")).lower() not in ("auto", "on", "true", "1"):
        return fallback
    try:
        router = LlmRouter(settings)
        if not router.available():
            return fallback
        evidence_by_id = {evidence.id: evidence}
        user_payload = {
            "company": company_name,
            "stage": stage,
            "signals": [
                {"signal_type": draft.signal_type, "quote": (draft.quote or "")[:500]} for draft in drafts
            ],
            "evidence": [
                {"evidence_id": evidence.id, "excerpt": (evidence.raw_excerpt or "")[:2000]}
            ],
        }
        result = asyncio.run(
            explain_or_fallback(
                router, EXPLANATION_SYSTEM_PROMPT, user_payload, evidence_by_id,
                company_name, drafts, stage,
            )
        )
    except Exception:  # noqa: BLE001 - LLM 任何异常都不影响规则产出
        return fallback
    if not isinstance(result, dict) or result.get("generated_by") != "llm":
        return fallback
    rationale = result.get("rationale")
    next_action = result.get("recommended_next_action")
    citations = result.get("citations")
    if not (
        isinstance(rationale, str) and rationale.strip()
        and isinstance(next_action, str) and next_action.strip()
        and isinstance(citations, list) and len(citations) > 0
    ):
        return fallback
    return result


async def _run_providers(settings: Any, icp: dict[str, Any], ctx: RunContext, budget: ProviderBudget):
    from signallens.providers.registry import REGISTRY
    from signallens.providers.source_policy import SourcePolicyRegistry

    policies = SourcePolicyRegistry()
    configured: list[str] = []
    for raw in str(getattr(settings, "search_source_order", "") or "").split(","):
        name = raw.strip()
        if not name or name in configured:
            continue
        configured.append(name)
    ordered = [name for name in configured if name in REGISTRY and name != "company_site"]
    usable = [name for name in ordered if policies.allowed(name, settings)]
    if not usable:
        ctx.warn("search", "没有可用的搜索来源：请检查设置中心的来源顺序 / 总开关 / API Key")
    plan = build_query_plan(
        icp["keywords"] or ["扩产"], run_kind="discovery",
        provider_order=usable,
        max_queries=settings.search_max_queries_per_run,
    )
    hits = []
    for step in plan.steps:
        hits.extend(await run_search(step.provider, step.query, ctx, settings, budget=budget))
    return hits


async def _fetch_hit(hit, settings: Any, ctx: RunContext) -> FetchedDocument | None:
    fetcher = HttpFetcher(
        hit.provider,
        cache_dir=settings.data_dir / "cache" / hit.provider,
        cache_ttl=settings.http_cache_ttl_seconds,
        min_interval=settings.http_min_interval_seconds,
        robots_policy=settings.robots_unknown_policy,
    )
    try:
        allowed = await check_robots_allowed(hit.url, fetcher, unknown_policy=settings.robots_unknown_policy)
        if not allowed:
            ctx.warn(hit.provider, f"robots 不允许抓取: {hit.url}")
            return None
        text = await fetcher.request_text("GET", hit.url)
    finally:
        await fetcher.aclose()
    return FetchedDocument(
        provider=hit.provider,
        source_url=hit.url,
        canonical_url=hit.url,
        title=hit.title,
        published_at=hit.published_at,
        raw_excerpt=(text or "")[:4000],
        author_publisher=hit.title,
        signal_hints=[],
        metadata={
            "domain": canonical_domain(hit.url),
            "verification": "unverified",
            "publisher_role": None,
        },
    )


def execute_run(settings: Any, run_id: int) -> None:
    """worker 入口：推进一个 run 到终态。"""
    engine = build_engine(settings.database_url)
    factory = build_session_factory(engine)

    class _RunCancelled(Exception):
        pass

    def _cancelled() -> bool:
        with factory() as check_session:
            row = check_session.get(SearchRun, run_id)
            return bool(row is not None and row.status == "cancelled")

    with factory() as session:
        run = session.get(SearchRun, run_id)
        if run is None:
            return
        if run.status == "cancelled":
            return
        profile = session.get(ICPProfile, run.icp_profile_id)
        icp = _icp_dict(profile) if profile else {}
        run.status = "running"
        run.started_at = datetime.now(UTC)
        session.commit()
    started = datetime.now(UTC)
    try:
        with factory() as session:
            append_event(session, run_id, EVENT_STAGE_CHANGED, {"stage": "collect"}, flush=False)
            run = session.get(SearchRun, run_id)
            run.stage = "collect"
            session.commit()
        with factory() as session:
            run = session.get(SearchRun, run_id)
            ctx = RunContext()
            if run.mode == "fixture":
                docs = FixtureProvider().documents()
            else:
                max_results = max(1, min(500, int(settings.search_max_results_per_query) * int(settings.search_max_queries_per_run)))
                budget = ProviderBudget(max_queries=settings.search_max_queries_per_run, max_results=max_results)
                hits = asyncio.run(_run_providers(settings, icp, ctx, budget))
                docs = []
                for hit in hits:
                    if _cancelled():
                        raise _RunCancelled()
                    if _deadline_exceeded(started, settings.run_hard_timeout_seconds):
                        raise TimeoutError("run deadline exceeded")
                    try:
                        doc = asyncio.run(_fetch_hit(hit, settings, ctx))
                        if doc is not None:
                            docs.append(doc)
                    except Exception as exc:  # noqa: BLE001 - 单条命中失败进入未解决线索
                        from signallens.providers.base import ProviderError as _ProviderError

                        record_unresolved_lead(
                            session, run_id, source_url=hit.url, title=hit.title,
                            reason=str(exc)[:120] if isinstance(exc, _ProviderError) else "live 原文抓取失败",
                        )
            for warning in ctx.warnings:
                append_event(session, run_id, "provider_warning", warning, flush=False)
            for doc in docs:
                if _cancelled():
                    raise _RunCancelled()
                if _deadline_exceeded(started, settings.run_hard_timeout_seconds):
                    raise TimeoutError("run deadline exceeded")
                process_document(session, doc, run, icp, settings)
            if _cancelled():
                raise _RunCancelled()
            run.stage = "scored"
            run.status = "completed"
            run.finished_at = datetime.now(UTC)
            from signallens.models import RunEvidence as _RunEvidence

            run.counts = {
                "opportunities": session.query(Opportunity).filter(Opportunity.run_id == run_id).count(),
                "evidences": session.query(_RunEvidence).filter(_RunEvidence.run_id == run_id).count(),
                "unresolved_leads": session.query(UnresolvedLead).filter(UnresolvedLead.run_id == run_id).count(),
            }
            append_event(session, run_id, EVENT_COMPLETED, {"counts": run.counts}, flush=False)
            session.commit()
    except _RunCancelled:
        with factory() as session:
            run = session.get(SearchRun, run_id)
            if run is not None:
                run.status = "cancelled"
                run.finished_at = datetime.now(UTC)
                append_event(session, run_id, "cancelled", {"by": "worker"}, flush=False)
                session.commit()
    except TimeoutError:
        with factory() as session:
            run = session.get(SearchRun, run_id)
            run.status = "failed"
            run.error_code = "timeout"
            run.finished_at = datetime.now(UTC)
            append_event(session, run_id, EVENT_FAILED, {"error_code": "timeout"}, flush=False)
            session.commit()
    except Exception as exc:  # noqa: BLE001 - 管线错误如实落库，不产出半成品商机
        with factory() as session:
            run = session.get(SearchRun, run_id)
            run.status = "failed"
            run.error_code = "pipeline_error"
            run.finished_at = datetime.now(UTC)
            run.warnings = [*run.warnings, str(exc)[:300]]
            append_event(session, run_id, EVENT_FAILED, {"error": str(exc)[:300]}, flush=False)
            session.commit()
