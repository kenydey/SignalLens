"""SQLAlchemy 2 领域模型（阶段 2）。"""
from datetime import datetime
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from signallens.db import Base


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class ICPProfile(TimestampMixin, Base):
    __tablename__ = "icp_profiles"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    offer: Mapped[str] = mapped_column(Text, default="")
    keywords: Mapped[list[str]] = mapped_column(JSON, default=list)
    countries: Mapped[list[str]] = mapped_column(JSON, default=list)
    industry_filter: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    signal_types: Mapped[list[str]] = mapped_column(JSON, default=list)
    time_window_days: Mapped[int] = mapped_column(Integer, default=30)
    exclusions: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    seed_domains: Mapped[list[str]] = mapped_column(JSON, default=list)
    score_version: Mapped[str] = mapped_column(String(40), default="1")
    enrichment: Mapped[dict[str, Any]] = mapped_column("enrichment", JSON, default=dict)


class SearchRun(TimestampMixin, Base):
    __tablename__ = "search_runs"
    __table_args__ = (
        Index("ix_search_runs_status", "status"),
        UniqueConstraint("schedule_id", "scheduled_for", name="uq_run_schedule_scheduled"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    icp_profile_id: Mapped[int] = mapped_column(ForeignKey("icp_profiles.id"), nullable=False)
    mode: Mapped[str] = mapped_column(String(16), nullable=False)
    run_kind: Mapped[str] = mapped_column(String(16), nullable=False, default="discovery")
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="queued")
    stage: Mapped[str] = mapped_column(String(40), default="created")
    progress: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    counts: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    provider_status: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    warnings: Mapped[list[str]] = mapped_column(JSON, default=list)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    schedule_id: Mapped[int | None] = mapped_column(ForeignKey("search_schedules.id"))
    scheduled_for: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    error_code: Mapped[str | None] = mapped_column(String(40))
    attempt: Mapped[int] = mapped_column(Integer, default=0)
    lease_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    worker_heartbeat_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    icp_profile: Mapped["ICPProfile"] = relationship()


class SearchSchedule(TimestampMixin, Base):
    __tablename__ = "search_schedules"
    __table_args__ = ()

    id: Mapped[int] = mapped_column(primary_key=True)
    icp_profile_id: Mapped[int] = mapped_column(ForeignKey("icp_profiles.id"), nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    cron: Mapped[str | None] = mapped_column(String(120))
    interval_seconds: Mapped[int | None] = mapped_column(Integer)
    timezone: Mapped[str] = mapped_column(String(64), default="Asia/Shanghai")
    mode: Mapped[str] = mapped_column(String(16), nullable=False, default="live")
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    next_run_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    overlap_policy: Mapped[str] = mapped_column(String(16), default="skip")
    misfire_policy: Mapped[str] = mapped_column(String(16), default="run_once")
    last_run_id: Mapped[int | None] = mapped_column(
        ForeignKey("search_runs.id", use_alter=True, name="fk_search_schedules_last_run_id")
    )
    icp_profile: Mapped["ICPProfile"] = relationship()


class RunEvent(Base):
    __tablename__ = "run_events"
    __table_args__ = (UniqueConstraint("run_id", "seq", name="uq_run_events_run_seq"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    run_id: Mapped[int] = mapped_column(ForeignKey("search_runs.id"), nullable=False)
    seq: Mapped[int] = mapped_column(Integer, nullable=False)
    event_type: Mapped[str] = mapped_column(String(40), nullable=False)
    payload: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Company(TimestampMixin, Base):
    __tablename__ = "companies"
    __table_args__ = (Index("ix_companies_domain", "domain"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(300), nullable=False)
    domain: Mapped[str | None] = mapped_column(String(255))
    canonical_domain: Mapped[str | None] = mapped_column(String(255))
    country: Mapped[str | None] = mapped_column(String(8))
    external_ids: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    aliases: Mapped[list[str]] = mapped_column(JSON, default=list)
    resolution_status: Mapped[str] = mapped_column(String(24), default="unresolved")


class IndustryCode(Base):
    __tablename__ = "industry_codes"
    __table_args__ = (
        UniqueConstraint("scheme", "version", "code", name="uq_industry_scheme_version_code"),
        Index("ix_industry_parent", "scheme", "version", "parent_code"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    scheme: Mapped[str] = mapped_column(String(40), nullable=False)
    version: Mapped[str] = mapped_column(String(40), nullable=False)
    code: Mapped[str] = mapped_column(String(20), nullable=False)
    level: Mapped[str] = mapped_column(String(20), nullable=False)
    parent_code: Mapped[str | None] = mapped_column(String(20))
    name_zh: Mapped[str] = mapped_column(String(300), nullable=False)
    name_en: Mapped[str] = mapped_column(String(300), default="")
    source_url: Mapped[str] = mapped_column(Text, default="")
    retrieved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    is_complete: Mapped[bool] = mapped_column(Boolean, default=False)
    coverage_note: Mapped[str] = mapped_column(Text, default="")


class IndustryCodeMapping(Base):
    __tablename__ = "industry_code_mappings"
    __table_args__ = (
        UniqueConstraint(
            "from_scheme", "from_code", "to_scheme", "to_code", name="uq_industry_mapping"
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    from_scheme: Mapped[str] = mapped_column(String(40), nullable=False)
    from_code: Mapped[str] = mapped_column(String(20), nullable=False)
    to_scheme: Mapped[str] = mapped_column(String(40), nullable=False)
    to_code: Mapped[str] = mapped_column(String(20), nullable=False)
    is_partial: Mapped[bool] = mapped_column(Boolean, default=False)
    note: Mapped[str] = mapped_column(Text, default="")
    source_url: Mapped[str] = mapped_column(Text, default="")


class CompanyIndustry(TimestampMixin, Base):
    __tablename__ = "company_industries"
    __table_args__ = (
        UniqueConstraint("company_id", "scheme", "code", name="uq_company_industry"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("companies.id"), nullable=False)
    scheme: Mapped[str] = mapped_column(String(40), nullable=False)
    code: Mapped[str] = mapped_column(String(20), nullable=False)
    is_primary: Mapped[bool] = mapped_column(Boolean, default=False)
    source: Mapped[str] = mapped_column(Text, nullable=False)
    confidence: Mapped[float | None] = mapped_column(nullable=True)
    company: Mapped["Company"] = relationship()


class CompanyProfile(TimestampMixin, Base):
    """公司画像字段：逐字段绑 Evidence；derived 兜底无 evidence_id。"""

    __tablename__ = "company_profiles"
    __table_args__ = (
        UniqueConstraint("company_id", "field", name="uq_company_profile_company_field"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("companies.id"), nullable=False)
    field: Mapped[str] = mapped_column(String(64), nullable=False)
    value: Mapped[str] = mapped_column(Text, nullable=False)
    evidence_id: Mapped[int | None] = mapped_column(ForeignKey("evidences.id"))
    provenance: Mapped[str] = mapped_column(String(24), nullable=False, default="extracted")
    company: Mapped["Company"] = relationship()


class Evidence(TimestampMixin, Base):
    __tablename__ = "evidences"
    __table_args__ = (
        UniqueConstraint("canonical_url", "content_hash", name="uq_evidence_url_hash"),
        Index("ix_evidence_company", "company_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    company_id: Mapped[int | None] = mapped_column(ForeignKey("companies.id"))
    provider: Mapped[str] = mapped_column(String(80), nullable=False)
    source_url: Mapped[str] = mapped_column(Text, nullable=False)
    canonical_url: Mapped[str | None] = mapped_column(Text)
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    raw_excerpt: Mapped[str] = mapped_column(Text, default="")
    provenance: Mapped[str] = mapped_column(String(40), default="scraped")
    verification: Mapped[str] = mapped_column(String(24), default="unverified")
    metadata_json: Mapped[dict[str, Any]] = mapped_column("metadata", JSON, default=dict)
    publisher_role: Mapped[str | None] = mapped_column(String(32))
    document_type: Mapped[str | None] = mapped_column(String(64))
    external_id: Mapped[str | None] = mapped_column(String(120))
    company: Mapped["Company | None"] = relationship()


class RunEvidence(Base):
    __tablename__ = "run_evidences"
    __table_args__ = (UniqueConstraint("run_id", "evidence_id", name="uq_run_evidence"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    run_id: Mapped[int] = mapped_column(ForeignKey("search_runs.id"), nullable=False)
    evidence_id: Mapped[int] = mapped_column(ForeignKey("evidences.id"), nullable=False)
    was_reused: Mapped[bool] = mapped_column(Boolean, default=False)
    used_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Signal(TimestampMixin, Base):
    __tablename__ = "signals"
    __table_args__ = (Index("ix_signals_company_type", "company_id", "signal_type"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("companies.id"), nullable=False)
    run_id: Mapped[int] = mapped_column(ForeignKey("search_runs.id"), nullable=False)
    signal_type: Mapped[str] = mapped_column(String(40), nullable=False)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    attributes: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    strength: Mapped[str] = mapped_column(String(16), default="medium")
    company: Mapped["Company"] = relationship()


class SignalEvidence(Base):
    __tablename__ = "signal_evidences"
    __table_args__ = (UniqueConstraint("signal_id", "evidence_id", name="uq_signal_evidence"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    signal_id: Mapped[int] = mapped_column(ForeignKey("signals.id"), nullable=False)
    evidence_id: Mapped[int] = mapped_column(ForeignKey("evidences.id"), nullable=False)
    quote: Mapped[str] = mapped_column(Text, default="")


class Opportunity(TimestampMixin, Base):
    __tablename__ = "opportunities"
    __table_args__ = (Index("ix_opportunities_company", "company_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("companies.id"), nullable=False)
    run_id: Mapped[int] = mapped_column(ForeignKey("search_runs.id"), nullable=False)
    total_score: Mapped[float | None] = mapped_column(nullable=True)
    fit_score: Mapped[float | None] = mapped_column(nullable=True)
    trigger_score: Mapped[float | None] = mapped_column(nullable=True)
    confidence: Mapped[float | None] = mapped_column(nullable=True)
    score_version: Mapped[str] = mapped_column(String(40), default="1")
    partial_score: Mapped[bool] = mapped_column(Boolean, default=False)
    buying_stage: Mapped[str] = mapped_column(String(16), default="unknown")
    rationale: Mapped[str] = mapped_column(Text, default="")
    generated_by: Mapped[str] = mapped_column(String(16), default="rules")
    recommended_next_action: Mapped[str] = mapped_column(Text, default="")
    suppressed: Mapped[bool] = mapped_column(Boolean, default=False)
    dimension_scores: Mapped[dict[str, Any]] = mapped_column("dimension_scores", JSON, default=dict)
    company: Mapped["Company"] = relationship()


class OpportunityEvidence(Base):
    __tablename__ = "opportunity_evidences"
    __table_args__ = (UniqueConstraint("opportunity_id", "evidence_id", name="uq_opportunity_evidence"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    opportunity_id: Mapped[int] = mapped_column(ForeignKey("opportunities.id"), nullable=False)
    evidence_id: Mapped[int] = mapped_column(ForeignKey("evidences.id"), nullable=False)


class Contact(TimestampMixin, Base):
    __tablename__ = "contacts"

    id: Mapped[int] = mapped_column(primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("companies.id"), nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    title: Mapped[str | None] = mapped_column(String(300))
    role_match: Mapped[str | None] = mapped_column(String(200))
    source_url: Mapped[str] = mapped_column(Text, nullable=False)
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    last_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    verification: Mapped[str] = mapped_column(String(24), default="unverified")
    is_stale: Mapped[bool] = mapped_column(Boolean, default=False)
    evidence_id: Mapped[int] = mapped_column(ForeignKey("evidences.id"), nullable=False)
    company: Mapped["Company"] = relationship()


class ContactPoint(TimestampMixin, Base):
    __tablename__ = "contact_points"
    __table_args__ = (
        CheckConstraint(
            "scope IN ('company_main', 'department', 'contact')", name="ck_contact_scope"
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    contact_id: Mapped[int | None] = mapped_column(ForeignKey("contacts.id"))
    company_id: Mapped[int | None] = mapped_column(ForeignKey("companies.id"))
    kind: Mapped[str] = mapped_column(String(16), nullable=False)
    value: Mapped[str] = mapped_column(String(320), nullable=False)
    normalized: Mapped[str | None] = mapped_column(String(320))
    scope: Mapped[str] = mapped_column(String(16), nullable=False, default="contact")
    source_url: Mapped[str] = mapped_column(Text, nullable=False)
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    evidence_id: Mapped[int] = mapped_column(ForeignKey("evidences.id"), nullable=False)


class Feedback(TimestampMixin, Base):
    __tablename__ = "feedbacks"

    id: Mapped[int] = mapped_column(primary_key=True)
    opportunity_id: Mapped[int] = mapped_column(ForeignKey("opportunities.id"), nullable=False)
    label: Mapped[str] = mapped_column(String(40), nullable=False)
    comment: Mapped[str] = mapped_column(Text, default="")
    source: Mapped[str] = mapped_column(String(24), default="ui")


class Suppression(TimestampMixin, Base):
    __tablename__ = "suppressions"
    __table_args__ = (UniqueConstraint("type", "value", name="uq_suppression_type_value"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    type: Mapped[str] = mapped_column(String(16), nullable=False)
    value: Mapped[str] = mapped_column(String(320), nullable=False)
    reason: Mapped[str] = mapped_column(Text, default="")


class WebhookDelivery(Base):
    __tablename__ = "webhook_deliveries"
    __table_args__ = (
        UniqueConstraint("opportunity_id", "event_type", "attempt", name="uq_webhook_attempt"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    opportunity_id: Mapped[int] = mapped_column(ForeignKey("opportunities.id"), nullable=False)
    event_type: Mapped[str] = mapped_column(String(40), nullable=False)
    attempt: Mapped[int] = mapped_column(Integer, default=1)
    status: Mapped[str] = mapped_column(String(16), default="pending")
    response_code: Mapped[int | None] = mapped_column(Integer)
    error: Mapped[str] = mapped_column(Text, default="")
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class ProviderAttempt(TimestampMixin, Base):
    __tablename__ = "provider_attempts"
    __table_args__ = (Index("ix_provider_attempts_run", "run_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    run_id: Mapped[int | None] = mapped_column(ForeignKey("search_runs.id"))
    provider: Mapped[str] = mapped_column(String(80), nullable=False)
    operation: Mapped[str] = mapped_column(String(80), nullable=False)
    input_key: Mapped[str | None] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(16), default="ok")
    tokens: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    cost_estimate: Mapped[float | None] = mapped_column(nullable=True)
    cached: Mapped[bool] = mapped_column(Boolean, default=False)
    early_stop_reason: Mapped[str] = mapped_column(Text, default="")


class UnresolvedLead(TimestampMixin, Base):
    __tablename__ = "unresolved_leads"
    __table_args__ = (Index("ix_unresolved_leads_run", "run_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    run_id: Mapped[int] = mapped_column(ForeignKey("search_runs.id"), nullable=False)
    source_url: Mapped[str] = mapped_column(Text, default="")
    title: Mapped[str] = mapped_column(Text, default="")
    reason: Mapped[str] = mapped_column(String(120), default="")
    raw_payload: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    status: Mapped[str] = mapped_column(String(24), default="unresolved")


class CompanyMerge(TimestampMixin, Base):
    __tablename__ = "company_merges"

    id: Mapped[int] = mapped_column(primary_key=True)
    from_company_id: Mapped[int] = mapped_column(ForeignKey("companies.id"), nullable=False)
    to_company_id: Mapped[int] = mapped_column(ForeignKey("companies.id"), nullable=False)
    rule: Mapped[str] = mapped_column(String(80), nullable=False)
    note: Mapped[str] = mapped_column(Text, default="")


class AppSetting(TimestampMixin, Base):
    """设置中心持久化覆盖值（单行 id=1；只存用户在设置页保存过的字段）。"""

    __tablename__ = "app_settings"

    id: Mapped[int] = mapped_column(primary_key=True)
    values: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
