"""话术草稿引擎：zh/en 生成、变体确定性、正面发现兜底、suppression 与 finding 复核。"""
from datetime import UTC, datetime

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from signallens.config import Settings
from signallens.contacts import suppression_key
from signallens.contacts.outreach_drafts import DraftSet, draft_for_contact
from signallens.db import Base
from signallens.models import (
    Company,
    CompanyIndustry,
    Contact,
    ContactPoint,
    Evidence,
    IndustryCode,
    Suppression,
)

NOW = datetime(2026, 12, 19, tzinfo=UTC)


def make_session():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine)()


def _settings(tmp_path):
    return Settings(data_dir=tmp_path)


def _company(session, domain="example.com", country="CN"):
    company = Company(name="示例科技", domain=domain, canonical_domain=domain, country=country)
    session.add(company)
    session.flush()
    return company


def _contact(session, company, name="张伟", title="采购总监"):
    contact = Contact(
        company_id=company.id,
        name=name,
        title=title,
        source_url=f"https://{company.domain}/contact",
        fetched_at=NOW,
        evidence_id=1,
    )
    session.add(contact)
    session.flush()
    return contact


def _evidence(session, excerpt, company_id=None):
    evidence = Evidence(
        company_id=company_id,
        provider="website_health",
        source_url="https://example.com/",
        canonical_url="https://example.com/",
        fetched_at=NOW,
        content_hash="h",
        raw_excerpt=excerpt,
    )
    session.add(evidence)
    session.flush()
    return evidence


def _finding(ftype, evidence_id, *, detail="", severity="warning", evidence=None):
    return {
        "type": ftype,
        "severity": severity,
        "detail": detail,
        "evidence": evidence if evidence is not None else "<title>示例科技</title>",
        "evidence_id": evidence_id,
    }


def test_generates_zh(tmp_path):
    session = make_session()
    company = _company(session)
    contact = _contact(session, company)
    evidence = _evidence(
        session, '<meta name="description" content=""> 示例科技', company_id=company.id
    )
    draft = draft_for_contact(
        session,
        _settings(tmp_path),
        contact=contact,
        findings=[
            _finding(
                "meta_description",
                evidence.id,
                detail="Missing meta description",
                severity="error",
                evidence='meta name="description"',
            )
        ],
        language="zh",
    )
    assert isinstance(draft, DraftSet)
    assert draft.pattern == "A"
    assert draft.connection_note
    assert draft.first_dm
    assert draft.followup_1 and draft.followup_2 and draft.followup_3
    assert draft.pattern_reason
    assert "meta" in draft.first_dm.lower()


def test_generates_en(tmp_path):
    session = make_session()
    company = _company(session, domain="acme-corp.com", country="US")
    contact = _contact(session, company, name="Wei Zhang", title="Procurement Director")
    evidence = _evidence(
        session, '<meta name="description" content=""> Acme Corp', company_id=company.id
    )
    draft = draft_for_contact(
        session,
        _settings(tmp_path),
        contact=contact,
        findings=[
            _finding(
                "meta_description",
                evidence.id,
                detail="Missing meta description",
                severity="error",
                evidence='meta name="description"',
            )
        ],
        language="en",
    )
    assert draft is not None
    assert draft.pattern == "A"
    assert "meta description" in draft.first_dm.lower()


def test_variant_deterministic(tmp_path):
    session = make_session()
    company = _company(session)
    contact = _contact(session, company)
    evidence = _evidence(session, "<title>示例科技</title>", company_id=company.id)
    findings = [
        _finding(
            "title_tag",
            evidence.id,
            detail="Title too long (72 chars)",
            evidence="<title>示例科技</title>",
        )
    ]
    first = draft_for_contact(
        session, _settings(tmp_path), contact=contact, findings=findings, language="zh"
    )
    second = draft_for_contact(
        session, _settings(tmp_path), contact=contact, findings=findings, language="zh"
    )
    assert first == second
    assert first is not None
    assert first.pattern == "A"


def test_all_positive_findings_pattern_e(tmp_path):
    session = make_session()
    company = _company(session)
    contact = _contact(session, company)
    evidence = _evidence(session, "<title>示例科技</title>", company_id=company.id)
    draft = draft_for_contact(
        session,
        _settings(tmp_path),
        contact=contact,
        findings=[
            _finding(
                "title_tag",
                evidence.id,
                detail="Title is optimal, present and well-optimized",
                severity="low",
                evidence="<title>示例科技</title>",
            )
        ],
        language="zh",
    )
    assert draft is not None
    assert draft.pattern == "E"
    assert "positive" in draft.pattern_reason.lower()


def test_content_indexing_pattern_c(tmp_path):
    session = make_session()
    company = _company(session)
    contact = _contact(session, company)
    evidence = _evidence(session, "blog 内容 未收录", company_id=company.id)
    draft = draft_for_contact(
        session,
        _settings(tmp_path),
        contact=contact,
        findings=[
            _finding(
                "content_indexing",
                evidence.id,
                detail="Blog content not being indexed",
                evidence="blog 内容",
            )
        ],
        language="zh",
    )
    assert draft is not None
    assert draft.pattern == "C"
    assert "收录" in draft.first_dm


def test_suppression_domain_returns_none(tmp_path):
    session = make_session()
    company = _company(session)
    contact = _contact(session, company)
    evidence = _evidence(session, "<title>示例科技</title>", company_id=company.id)
    session.add(Suppression(type="domain", value="example.com", reason="opt-out"))
    session.flush()
    assert (
        draft_for_contact(
            session,
            _settings(tmp_path),
            contact=contact,
            findings=[_finding("title_tag", evidence.id, evidence="<title>示例科技</title>")],
        )
        is None
    )


def test_suppression_contact_point_returns_none(tmp_path):
    session = make_session()
    company = _company(session)
    contact = _contact(session, company)
    evidence = _evidence(session, "<title>示例科技</title>", company_id=company.id)
    session.add(
        ContactPoint(
            contact_id=contact.id,
            company_id=company.id,
            kind="email",
            value="buyer@example.com",
            normalized="buyer@example.com",
            scope="contact",
            source_url="https://example.com/contact",
            fetched_at=NOW,
            evidence_id=1,
        )
    )
    key = suppression_key("email", "buyer@example.com")
    session.add(Suppression(type="email", value=key, reason="opt-out"))
    session.flush()
    assert (
        draft_for_contact(
            session,
            _settings(tmp_path),
            contact=contact,
            findings=[_finding("title_tag", evidence.id, evidence="<title>示例科技</title>")],
        )
        is None
    )


def test_no_valid_finding_returns_none(tmp_path):
    session = make_session()
    company = _company(session)
    contact = _contact(session, company)
    settings = _settings(tmp_path)
    # 空 finding 列表
    assert draft_for_contact(session, settings, contact=contact, findings=[]) is None
    # evidence_id 不存在（非真实 finding）
    assert (
        draft_for_contact(
            session,
            settings,
            contact=contact,
            findings=[_finding("title_tag", 999, evidence="<title>示例科技</title>")],
        )
        is None
    )
    # evidence 文本不在 raw_excerpt（引文复核失败）
    evidence = _evidence(session, "<title>示例科技</title>", company_id=company.id)
    assert (
        draft_for_contact(
            session,
            settings,
            contact=contact,
            findings=[_finding("title_tag", evidence.id, evidence="这段文字不在摘录里")],
        )
        is None
    )


def test_formal_industry_salutation_zh(tmp_path):
    session = make_session()
    company = _company(session)
    contact = _contact(session, company, name="张伟", title="采购总监")
    session.add(
        IndustryCode(
            scheme="GBT_4754_2017_XG1",
            version="2017-XG1",
            code="L",
            level="section",
            name_zh="法律服务",
        )
    )
    session.flush()
    session.add(
        CompanyIndustry(
            company_id=company.id,
            scheme="GBT_4754_2017_XG1",
            code="L",
            is_primary=True,
            source="test",
        )
    )
    session.flush()
    evidence = _evidence(session, "<title>示例科技</title>", company_id=company.id)
    draft = draft_for_contact(
        session,
        _settings(tmp_path),
        contact=contact,
        findings=[_finding("title_tag", evidence.id, evidence="<title>示例科技</title>")],
        language="zh",
    )
    assert draft is not None
    assert draft.first_dm.startswith("张总，")
    # 女性显式标记 → 姓+女士（保守策略）
    female = _contact(session, company, name="李丽", title="法务总监（女士）")
    draft2 = draft_for_contact(
        session,
        _settings(tmp_path),
        contact=female,
        findings=[_finding("title_tag", evidence.id, evidence="<title>示例科技</title>")],
        language="zh",
    )
    assert draft2 is not None
    assert draft2.first_dm.startswith("李女士，")
