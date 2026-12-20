"""23 字段公司画像：规则提取、引文校验丢弃、derived 兜底与 upsert 幂等。"""
import asyncio
import json
from datetime import UTC, datetime

import httpx
import respx
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from signallens.config import Settings
from signallens.db import Base
from signallens.models import Company, CompanyProfile
from signallens.providers.base import FetchedDocument
from signallens.providers.company_profile import (
    PROFILE_FIELDS,
    basic_profile_from_domain,
    extract_company_profile,
    save_company_profile,
)

NOW = datetime(2026, 12, 19, tzinfo=UTC)


def make_session():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine)()


def _doc(title: str, excerpt: str, evidence_id: int = 7, **meta) -> FetchedDocument:
    metadata = {"evidence_id": evidence_id}
    metadata.update(meta)
    return FetchedDocument(
        provider="demo",
        source_url="https://example.com/about",
        canonical_url="https://example.com/about",
        title=title,
        published_at=NOW,
        raw_excerpt=excerpt,
        author_publisher=title or "",
        metadata=metadata,
    )


def _settings(tmp_path, **kwargs) -> Settings:
    if tmp_path is not None:
        return Settings(http_min_interval_seconds=0, data_dir=tmp_path, **kwargs)
    return Settings(http_min_interval_seconds=0, **kwargs)


def test_profile_fields_are_23():
    assert len(PROFILE_FIELDS) == 23
    assert PROFILE_FIELDS["company_name"] == "str"
    assert PROFILE_FIELDS["products"] == "list"
    assert "founded_year" in PROFILE_FIELDS
    assert "employee_count" in PROFILE_FIELDS
    assert "revenue_range" in PROFILE_FIELDS


def test_rule_extraction_hit_binds_evidence():
    doc = _doc("示例装备制造公司", "示例装备制造公司宣布投资建设新生产基地。")
    entries = asyncio.run(extract_company_profile(doc, _settings(None)))
    by_field = {entry["field"]: entry for entry in entries}
    assert by_field["company_name"]["value"] == "示例装备制造公司"
    assert by_field["company_name"]["evidence_id"] == 7
    assert by_field["company_name"]["provenance"] == "extracted"
    assert by_field["description"]["value"].startswith("示例装备制造公司宣布")
    for entry in entries:
        assert entry["evidence_id"] == 7


def test_rule_extraction_miss_dropped():
    doc = _doc("不在摘录里的标题", "页面摘录内容与标题无关。")
    entries = asyncio.run(extract_company_profile(doc, _settings(None)))
    by_field = {entry["field"]: entry for entry in entries}
    assert "company_name" not in by_field


def test_all_fail_returns_empty():
    doc = _doc("无命中标题", "")
    assert asyncio.run(extract_company_profile(doc, _settings(None))) == []


def test_missing_evidence_id_returns_empty():
    doc = FetchedDocument(
        provider="demo", source_url="https://example.com/", canonical_url="https://example.com/",
        title="示例公司", published_at=NOW, raw_excerpt="示例公司介绍。",
        metadata={},
    )
    assert asyncio.run(extract_company_profile(doc, _settings(None))) == []


def test_llm_structured_extraction_citation_gate(tmp_path):
    settings = _settings(
        tmp_path,
        deepseek_api_key="test-key",
        deepseek_base_url="https://api.deepseek.test",
    )
    doc = _doc(
        "", "我们提供数控机床与自动化产线，公司成立于1999年。", evidence_id=11,
    )
    content = json.dumps(
        {
            "company_name": "示例数控",
            "products": ["数控机床", "自动化产线"],
            "founded_year": "1999",
            "pain_points": ["成本上升"],
        },
        ensure_ascii=False,
    )
    with respx.mock:
        respx.post("https://api.deepseek.test/chat/completions").mock(
            return_value=httpx.Response(
                200, json={"choices": [{"message": {"content": content}}]},
            )
        )
        entries = asyncio.run(extract_company_profile(doc, settings))
    by_field = {entry["field"]: entry for entry in entries}
    assert by_field["founded_year"]["value"] == "1999"
    assert by_field["founded_year"]["evidence_id"] == 11
    assert json.loads(by_field["products"]["value"]) == ["数控机床", "自动化产线"]
    assert "pain_points" not in by_field  # 引文不命中 → 丢弃
    assert "company_name" not in by_field  # LLM 值不在摘录 → 丢弃


def test_basic_profile_from_domain_derived():
    entries = basic_profile_from_domain("https://www.acme-corp.com/")
    assert entries == [
        {"field": "company_name", "value": "Acme Corp", "evidence_id": None, "provenance": "derived"},
    ]
    assert basic_profile_from_domain("") == []
    assert basic_profile_from_domain("plain-label.io")[0]["value"] == "Plain Label"


def test_save_company_profile_upsert_idempotent():
    session = make_session()
    company = Company(name="示例公司", canonical_domain="example.com")
    session.add(company)
    session.flush()
    entries = [
        {"field": "company_name", "value": "示例公司", "evidence_id": 1, "provenance": "extracted"},
        {"field": "industry", "value": "制造业", "evidence_id": None, "provenance": "derived"},
    ]
    assert save_company_profile(session, company.id, entries) == 2
    assert save_company_profile(session, company.id, entries) == 2  # 幂等：不新增行
    rows = session.scalars(
        select(CompanyProfile).where(CompanyProfile.company_id == company.id)
    ).all()
    assert len(rows) == 2
    assert save_company_profile(
        session, company.id, [{"field": "company_name", "value": "新名称", "evidence_id": 1}],
    ) == 1
    row = session.scalar(
        select(CompanyProfile).where(
            CompanyProfile.company_id == company.id, CompanyProfile.field == "company_name",
        )
    )
    assert row.value == "新名称"

