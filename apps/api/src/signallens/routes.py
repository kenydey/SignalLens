"""API 路由：runs / schedules / opportunities / feedback / suppression / 导出。"""
from __future__ import annotations

import asyncio
import csv
import io
import json
import zipfile
from datetime import UTC, datetime
from typing import Any

from croniter import croniter
from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from signallens.config import Settings
from signallens.contacts import normalize_phone, suppression_key
from signallens.events import append_event
from signallens.models import (
    Company,
    Contact,
    ContactPoint,
    Evidence,
    Feedback,
    ICPProfile,
    Opportunity,
    OpportunityEvidence,
    RunEvent,
    SearchRun,
    SearchSchedule,
    Signal,
    Suppression,
)
from signallens.schemas_api import (
    FeedbackCreate,
    RunCreate,
    ScheduleCreate,
    SchedulePatch,
    SuppressionCreate,
)

router = APIRouter()


def _state(request: Request):
    return request.app.state


def _session(request: Request) -> Session:
    return _state(request).session_factory()


def _require_write(request: Request) -> None:
    _state(request).auth.verify(request, write=True)


def _run_public(run: SearchRun) -> dict[str, Any]:
    return {
        "id": run.id,
        "mode": run.mode,
        "run_kind": run.run_kind,
        "status": run.status,
        "stage": run.stage,
        "progress": run.progress,
        "counts": run.counts,
        "warnings": run.warnings,
        "provider_status": run.provider_status,
        "error_code": run.error_code,
        "created_at": run.created_at.isoformat() if run.created_at else None,
        "started_at": run.started_at.isoformat() if run.started_at else None,
        "finished_at": run.finished_at.isoformat() if run.finished_at else None,
    }


@router.get("/bootstrap")
async def bootstrap(request: Request):
    return {"token": _state(request).auth.token}


@router.get("/capabilities")
async def capabilities():
    """能力声明：猜测/验证类能力明确禁用，仅公开业务联系方式（无需 token）。"""
    return {
        "find_people": False,
        "find_email": False,
        "find_phone": False,
        "verify_email": False,
        "website_contacts": True,
    }


@router.post("/runs", status_code=202)
async def create_run(payload: RunCreate, request: Request):
    _require_write(request)
    session = _session(request)
    try:
        profile = ICPProfile(
            name=payload.name,
            offer=payload.offer,
            keywords=payload.keywords,
            countries=payload.countries,
            industry_filter=payload.industry_filter.model_dump() if payload.industry_filter else {},
            signal_types=payload.signal_types,
            time_window_days=payload.time_window_days,
            exclusions=payload.exclusions.model_dump(),
            seed_domains=payload.seed_domains,
            enrichment=payload.enrichment,
        )
        session.add(profile)
        session.flush()
        run = SearchRun(
            icp_profile_id=profile.id,
            mode=payload.mode,
            run_kind="enrichment" if payload.seed_domains else "discovery",
            status="queued",
            stage="created",
        )
        session.add(run)
        session.flush()
        append_event(session, run.id, "stage_changed", {"stage": "created"}, flush=False)
        session.commit()
        return {"id": run.id, "status": "queued"}
    finally:
        session.close()


@router.get("/runs/recent")
async def recent_runs(request: Request):
    session = _session(request)
    try:
        rows = session.scalars(
            select(SearchRun).order_by(SearchRun.id.desc()).limit(20)
        ).all()
        return {"runs": [_run_public(run) for run in rows]}
    finally:
        session.close()


@router.get("/runs/{run_id}")
async def get_run(run_id: int, request: Request):
    session = _session(request)
    try:
        run = session.get(SearchRun, run_id)
        if run is None:
            raise HTTPException(status_code=404, detail="run 不存在")
        return _run_public(run)
    finally:
        session.close()


@router.get("/runs/{run_id}/events")
async def stream_events(run_id: int, request: Request):
    session = _session(request)

    async def generator():
        last = 0
        raw = request.headers.get("last-event-id", "0")
        try:
            last = int(raw)
        except ValueError:
            last = 0
        last_beat = 0.0
        terminal_seen = False
        import time as _time

        while True:
            rows = session.execute(
                select(RunEvent).where(RunEvent.run_id == run_id, RunEvent.seq > last).order_by(RunEvent.seq)
            ).scalars().all()
            for row in rows:
                data = json.dumps({"type": row.event_type, "payload": row.payload}, ensure_ascii=False)
                yield f"id: {row.seq}\nevent: {row.event_type}\ndata: {data}\n\n"
                last = row.seq
                if row.event_type in ("completed", "failed"):
                    terminal_seen = True
            run = session.get(SearchRun, run_id)
            if run is None or terminal_seen and last >= max((e.seq for e in rows), default=last):
                break
            now = _time.monotonic()
            if now - last_beat > 15:
                yield ": heartbeat\n\n"
                last_beat = now
            await asyncio.sleep(0.3)

    return StreamingResponse(generator(), media_type="text/event-stream", headers={"Cache-Control": "no-cache"})


@router.get("/website-health")
async def website_health_endpoint(url: str, request: Request):
    _require_write(request)
    from signallens.providers.website_health import run_health_check

    settings: Settings = _state(request).settings
    return await run_health_check(url, settings)


@router.get("/sitemap")
async def sitemap_endpoint(url: str, request: Request):
    _require_write(request)
    from signallens.providers.sitemap_crawler import crawl_sitemap

    settings: Settings = _state(request).settings
    return await crawl_sitemap(url, settings)


@router.get("/industry-codes")
async def list_industry_codes(
    request: Request, scheme: str | None = None, level: str | None = None,
):
    from signallens.models import IndustryCode

    session = _session(request)
    try:
        stmt = select(IndustryCode).order_by(IndustryCode.code)
        if scheme:
            stmt = stmt.where(IndustryCode.scheme == scheme)
        if level:
            stmt = stmt.where(IndustryCode.level == level)
        rows = session.scalars(stmt.limit(500)).all()
        return [
            {
                "scheme": r.scheme,
                "version": r.version,
                "code": r.code,
                "level": r.level,
                "parent_code": r.parent_code,
                "name_zh": r.name_zh,
                "name_en": r.name_en,
            }
            for r in rows
        ]
    finally:
        session.close()


@router.get("/schedules")
async def list_schedules(request: Request):
    session = _session(request)
    try:
        rows = session.scalars(select(SearchSchedule).order_by(SearchSchedule.id)).all()
        return [
            {
                "id": s.id,
                "name": s.name,
                "cron": s.cron,
                "interval_seconds": s.interval_seconds,
                "timezone": s.timezone,
                "mode": s.mode,
                "enabled": s.enabled,
                "next_run_at": s.next_run_at.isoformat() if s.next_run_at else None,
                "last_run_id": s.last_run_id,
            }
            for s in rows
        ]
    finally:
        session.close()


@router.post("/schedules", status_code=201)
async def create_schedule(payload: ScheduleCreate, request: Request):
    _require_write(request)
    session = _session(request)
    try:
        profile = ICPProfile(
            name=payload.icp.name,
            offer=payload.icp.offer,
            keywords=payload.icp.keywords,
            countries=payload.icp.countries,
            industry_filter=payload.icp.industry_filter.model_dump() if payload.icp.industry_filter else {},
            signal_types=payload.icp.signal_types,
            time_window_days=payload.icp.time_window_days,
            exclusions=payload.icp.exclusions.model_dump(),
            seed_domains=payload.icp.seed_domains,
            enrichment=payload.icp.enrichment,
        )
        session.add(profile)
        session.flush()
        now = datetime.now(UTC)
        from zoneinfo import ZoneInfo

        local_now = now.astimezone(ZoneInfo(payload.timezone))
        next_run_at = None
        if payload.cron:
            next_run_at = croniter(payload.cron, local_now).get_next(datetime).astimezone(UTC)
        schedule = SearchSchedule(
            icp_profile_id=profile.id,
            name=payload.name,
            cron=payload.cron,
            interval_seconds=payload.interval_seconds,
            timezone=payload.timezone,
            mode=payload.mode,
            enabled=True,
            next_run_at=next_run_at,
            overlap_policy=payload.overlap_policy,
            misfire_policy=payload.misfire_policy,
        )
        session.add(schedule)
        session.commit()
        return {"id": schedule.id, "next_run_at": next_run_at.isoformat() if next_run_at else None}
    finally:
        session.close()


@router.patch("/schedules/{schedule_id}")
async def update_schedule(schedule_id: int, payload: SchedulePatch, request: Request):
    _require_write(request)
    session = _session(request)
    try:
        schedule = session.get(SearchSchedule, schedule_id)
        if schedule is None:
            raise HTTPException(status_code=404, detail="schedule 不存在")
        if payload.enabled is not None:
            schedule.enabled = payload.enabled
        if payload.cron is not None:
            schedule.cron = payload.cron
        if payload.next_run_at is not None:
            schedule.next_run_at = datetime.fromisoformat(payload.next_run_at)
        session.commit()
        return {"id": schedule.id, "enabled": schedule.enabled, "next_run_at": schedule.next_run_at.isoformat() if schedule.next_run_at else None}
    finally:
        session.close()


@router.post("/schedules/{schedule_id}/run-now", status_code=202)
async def schedule_run_now(schedule_id: int, request: Request):
    _require_write(request)
    session = _session(request)
    try:
        schedule = session.get(SearchSchedule, schedule_id)
        if schedule is None:
            raise HTTPException(status_code=404, detail="schedule 不存在")
        profile = session.get(ICPProfile, schedule.icp_profile_id)
        if profile is None:
            raise HTTPException(status_code=404, detail="ICP 不存在")
        run = SearchRun(
            icp_profile_id=profile.id,
            mode=schedule.mode,
            run_kind="enrichment" if profile.seed_domains else "discovery",
            status="queued",
            stage="created",
        )
        session.add(run)
        session.flush()
        append_event(session, run.id, "stage_changed", {"stage": "created"}, flush=False)
        session.commit()
        return {"id": run.id, "status": "queued"}
    finally:
        session.close()


@router.delete("/schedules/{schedule_id}", status_code=204)
async def delete_schedule(schedule_id: int, request: Request):
    _require_write(request)
    session = _session(request)
    try:
        schedule = session.get(SearchSchedule, schedule_id)
        if schedule is not None:
            schedule.enabled = False
            session.commit()
    finally:
        session.close()


def _suppression_keys(session: Session) -> tuple[set[str], set[str]]:
    rows = session.scalars(select(Suppression)).all()
    domains = {row.value for row in rows if row.type == "domain"}
    points = {row.value for row in rows if row.type in ("email", "phone")}
    return domains, points


def _main_contact(session: Session, company_id: int) -> dict[str, Any] | None:
    contact = session.scalar(
        select(Contact).where(Contact.company_id == company_id).order_by(Contact.id).limit(1)
    )
    if contact is not None:
        points = session.scalars(
            select(ContactPoint).where(ContactPoint.contact_id == contact.id)
        ).all()
        name, title = contact.name, contact.title
    else:
        points = session.scalars(
            select(ContactPoint).where(
                ContactPoint.company_id == company_id, ContactPoint.contact_id.is_(None)
            )
        ).all()
        name, title = None, None
    email = next((p.value for p in points if p.kind == "email"), None)
    phone = next((p.value for p in points if p.kind == "phone"), None)
    if name is None and email is None and phone is None:
        return None
    return {"name": name, "title": title, "email": email, "phone": phone}


@router.get("/opportunities")
async def list_opportunities(
    request: Request,
    run_id: int | None = None,
    q: str | None = None,
    cursor: int = 0,
    limit: int = 20,
):
    session = _session(request)
    try:
        limit = max(1, min(limit, 100))
        stmt = select(Opportunity).order_by(Opportunity.id)
        if run_id is not None:
            stmt = stmt.where(Opportunity.run_id == run_id)
        if cursor:
            stmt = stmt.where(Opportunity.id > cursor)
        stmt = stmt.limit(limit + 1)
        rows = session.scalars(stmt).all()
        domains, point_keys = _suppression_keys(session)
        has_more = len(rows) > limit
        rows = rows[:limit]
        items = []
        for opp in rows:
            company = session.get(Company, opp.company_id)
            if company and company.canonical_domain in domains:
                continue
            contact = _main_contact(session, opp.company_id)
            if contact:
                for kind in ("email", "phone"):
                    value = contact.get(kind)
                    if value and suppression_key(kind, value) in point_keys:
                        contact[kind] = None
            items.append({
                "id": opp.id,
                "company_id": opp.company_id,
                "company_name": company.name if company else "",
                "domain": company.canonical_domain if company else None,
                "total_score": opp.total_score,
                "fit_score": opp.fit_score,
                "trigger_score": opp.trigger_score,
                "confidence": opp.confidence,
                "buying_stage": opp.buying_stage,
                "partial_score": opp.partial_score,
                "generated_by": opp.generated_by,
                "main_contact": contact,
            })
        if q:
            items = [item for item in items if q.lower() in item["company_name"].lower()]
        return {"items": items, "next_cursor": rows[-1].id if has_more else None}
    finally:
        session.close()


@router.get("/opportunities/detail")
async def opportunity_detail(id: int, request: Request):
    session = _session(request)
    try:
        opp = session.get(Opportunity, id)
        if opp is None:
            raise HTTPException(status_code=404, detail="商机不存在")
        company = session.get(Company, opp.company_id)
        evidences = session.scalars(
            select(Evidence)
            .join(OpportunityEvidence, OpportunityEvidence.evidence_id == Evidence.id)
            .where(OpportunityEvidence.opportunity_id == opp.id)
        ).all()
        signals = session.scalars(
            select(Signal).where(Signal.company_id == opp.company_id, Signal.run_id == opp.run_id)
        ).all()
        contacts = session.scalars(select(Contact).where(Contact.company_id == opp.company_id)).all()
        contact_rows = []
        for contact in contacts:
            points = session.scalars(
                select(ContactPoint).where(ContactPoint.contact_id == contact.id)
            ).all()
            contact_rows.append({
                "name": contact.name,
                "title": contact.title,
                "verification": contact.verification,
                "is_stale": contact.is_stale,
                "source_url": contact.source_url,
                "points": [
                    {"kind": p.kind, "value": p.value, "scope": p.scope, "source_url": p.source_url, "fetched_at": p.fetched_at.isoformat() if p.fetched_at else None}
                    for p in points
                ],
            })
        return {
            "id": opp.id,
            "run_id": opp.run_id,
            "company": {"id": opp.company_id, "name": company.name if company else "", "domain": company.canonical_domain if company else None},
            "scores": {
                "total": opp.total_score, "fit": opp.fit_score, "trigger": opp.trigger_score,
                "confidence": opp.confidence, "partial_score": opp.partial_score, "score_version": opp.score_version,
            },
            "buying_stage": opp.buying_stage,
            "dimension_scores": opp.dimension_scores or {},
            "rationale": opp.rationale,
            "generated_by": opp.generated_by,
            "recommended_next_action": opp.recommended_next_action,
            "evidences": [
                {
                    "id": e.id, "source_url": e.source_url, "fetched_at": e.fetched_at.isoformat() if e.fetched_at else None,
                    "content_hash": e.content_hash, "raw_excerpt": e.raw_excerpt, "verification": e.verification,
                    "provenance": e.provenance,
                }
                for e in evidences
            ],
            "signals": [
                {"id": s.id, "signal_type": s.signal_type, "published_at": s.published_at.isoformat() if s.published_at else None, "attributes": s.attributes}
                for s in signals
            ],
            "contacts": contact_rows,
        }
    finally:
        session.close()


@router.get("/companies/{company_id}/timeline")
async def company_timeline(company_id: int, request: Request):
    session = _session(request)
    try:
        signals = session.scalars(select(Signal).where(Signal.company_id == company_id).order_by(Signal.published_at)).all()
        evidences = session.scalars(select(Evidence).where(Evidence.company_id == company_id).order_by(Evidence.fetched_at)).all()
        return {
            "signals": [
                {"id": s.id, "signal_type": s.signal_type, "published_at": s.published_at.isoformat() if s.published_at else None, "attributes": s.attributes}
                for s in signals
            ],
            "evidences": [
                {"id": e.id, "source_url": e.source_url, "fetched_at": e.fetched_at.isoformat() if e.fetched_at else None, "verification": e.verification}
                for e in evidences
            ],
        }
    finally:
        session.close()


@router.post("/feedback", status_code=201)
async def create_feedback(payload: FeedbackCreate, request: Request):
    _require_write(request)
    session = _session(request)
    try:
        session.add(Feedback(opportunity_id=payload.opportunity_id, label=payload.label, comment=payload.comment, source="ui"))
        session.commit()
        return {"ok": True}
    finally:
        session.close()


@router.get("/suppressions")
async def list_suppressions(request: Request):
    session = _session(request)
    try:
        return [{"id": s.id, "type": s.type, "value": s.value, "reason": s.reason} for s in session.scalars(select(Suppression)).all()]
    finally:
        session.close()


@router.delete("/suppressions/{suppression_id}", status_code=204)
async def delete_suppression(suppression_id: int, request: Request):
    _require_write(request)
    session = _session(request)
    try:
        row = session.get(Suppression, suppression_id)
        if row is not None:
            session.delete(row)
            session.commit()
    finally:
        session.close()


@router.post("/suppressions", status_code=201)
async def create_suppression(payload: SuppressionCreate, request: Request):
    _require_write(request)
    session = _session(request)
    try:
        if payload.type == "domain":
            from signallens.evidence_store import canonical_domain

            value = canonical_domain(payload.value) or payload.value.strip().lower()
        elif payload.type == "email":
            value = suppression_key("email", payload.value)
        else:
            normalized = normalize_phone(payload.value)
            if normalized is None:
                raise HTTPException(status_code=422, detail="电话号码无法规范化")
            value = suppression_key("phone", normalized)
        session.add(Suppression(type=payload.type, value=value, reason=payload.reason))
        session.commit()
        return {"ok": True, "type": payload.type}
    finally:
        session.close()


def _export_rows(session: Session, run_id: int | None, settings: Settings) -> list[Opportunity]:
    stmt = select(Opportunity).order_by(Opportunity.id)
    if run_id is not None:
        stmt = stmt.where(Opportunity.run_id == run_id)
    return session.scalars(stmt).all()


def _escape_formula(value: str) -> str:
    if value.startswith(("=", "+", "-", "@")):
        return chr(39) + value
    return value


def _check_export_limit(total: int, settings: Settings, truncate: bool) -> int | None:
    if total > settings.export_max_rows and not truncate:
        return None
    return min(total, settings.export_max_rows)


@router.get("/opportunities.csv")
async def export_csv(request: Request, run_id: int | None = None, truncate: bool = False):
    _require_write(request)
    settings: Settings = _state(request).settings
    session = _session(request)
    try:
        rows = _export_rows(session, run_id, settings)
        allowed = _check_export_limit(len(rows), settings, truncate)
        if allowed is None:
            raise HTTPException(
                status_code=422,
                detail={"code": "EXPORT_LIMIT_EXCEEDED", "total_matched": len(rows), "max_rows": settings.export_max_rows},
            )
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(["商机ID", "公司", "域名", "总分", "Fit", "Trigger", "置信度", "阶段", "下一步"])
        for opp in rows[:allowed]:
            company = session.get(Company, opp.company_id)
            writer.writerow([
                opp.id,
                company.name if company else "",
                company.canonical_domain if company else "",
                opp.total_score, opp.fit_score, opp.trigger_score, opp.confidence,
                opp.buying_stage, _escape_formula(opp.recommended_next_action or ""),
            ])
        content = "\ufeff" + output.getvalue()  # UTF-8 BOM for Excel
        truncated_flag = len(rows) > allowed
        headers = {
            "Content-Disposition": "attachment; filename=opportunities.csv",
            "X-Export-Truncated": str(truncated_flag),
        }
        return Response(content=content, media_type="text/csv; charset=utf-8", headers=headers)
    finally:
        session.close()


@router.get("/opportunities.xlsx")
async def export_xlsx(request: Request, run_id: int | None = None, truncate: bool = False):
    _require_write(request)
    settings: Settings = _state(request).settings
    session = _session(request)
    try:
        rows = _export_rows(session, run_id, settings)
        allowed = _check_export_limit(len(rows), settings, truncate)
        if allowed is None:
            raise HTTPException(
                status_code=422,
                detail={"code": "EXPORT_LIMIT_EXCEEDED", "total_matched": len(rows), "max_rows": settings.export_max_rows},
            )
        import xlsxwriter

        buffer = io.BytesIO()
        workbook = xlsxwriter.Workbook(buffer, {"in_memory": True})
        sheet = workbook.add_worksheet("商机")
        headers = ["商机ID", "公司", "域名", "总分", "Fit", "Trigger", "置信度", "阶段", "下一步"]
        for col, header in enumerate(headers):
            sheet.write_string(0, col, header)
        for row_idx, opp in enumerate(rows[:allowed], start=1):
            company = session.get(Company, opp.company_id)
            values = [
                opp.id,
                company.name if company else "",
                company.canonical_domain if company else "",
                opp.total_score, opp.fit_score, opp.trigger_score, opp.confidence,
                opp.buying_stage, _escape_formula(opp.recommended_next_action or ""),
            ]
            for col, value in enumerate(values):
                sheet.write_string(row_idx, col, str(value))
        workbook.close()
        buffer.seek(0)
        return Response(
            content=buffer.read(),
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": "attachment; filename=opportunities.xlsx"},
        )
    finally:
        session.close()


@router.get("/runs/{run_id}/compliance-pack")
async def compliance_pack(run_id: int, request: Request, truncate: bool = False):
    _require_write(request)
    settings: Settings = _state(request).settings
    session = _session(request)
    try:
        run = session.get(SearchRun, run_id)
        if run is None:
            raise HTTPException(status_code=404, detail="run 不存在")
        rows = _export_rows(session, run_id, settings)
        allowed = _check_export_limit(len(rows), settings, truncate)
        if allowed is None:
            raise HTTPException(
                status_code=422,
                detail={"code": "EXPORT_LIMIT_EXCEEDED", "total_matched": len(rows), "max_rows": settings.export_max_rows},
            )
        evidence_rows = []
        for opp in rows[:allowed]:
            for link in session.scalars(
                select(OpportunityEvidence).where(OpportunityEvidence.opportunity_id == opp.id)
            ).all():
                evidence = session.get(Evidence, link.evidence_id)
                if evidence:
                    evidence_rows.append({
                        "opportunity_id": opp.id,
                        "source_url": evidence.source_url,
                        "fetched_at": evidence.fetched_at.isoformat() if evidence.fetched_at else None,
                        "content_hash": evidence.content_hash,
                        "verification": evidence.verification,
                        "provenance": evidence.provenance,
                    })
        manifest = {
            "scope": {"run_id": run_id, "mode": run.mode, "generated_at": datetime.now(UTC).isoformat()},
            "total_matched": len(rows),
            "exported_rows": allowed,
            "truncated": len(rows) > allowed,
            "score_version": "1",
            "evidences": evidence_rows,
        }
        summary_lines = [
            "# 合规审计包",
            f"- run_id: {run_id}",
            f"- mode: {run.mode}",
            f"- total_matched: {len(rows)}",
            f"- exported_rows: {allowed}",
            f"- truncated: {len(rows) > allowed}",
        ]
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
            archive.writestr("manifest.json", json.dumps(manifest, ensure_ascii=False, indent=2))
            archive.writestr("summary.md", "\n".join(summary_lines))
        buffer.seek(0)
        return Response(
            content=buffer.read(),
            media_type="application/zip",
            headers={"Content-Disposition": f"attachment; filename=run-{run_id}-compliance-pack.zip"},
        )
    finally:
        session.close()
