"""实体解析严格规则测试。"""
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import sessionmaker

from signallens.db import Base
from signallens.entities import merge_companies, record_unresolved_lead, resolve_or_create_company
from signallens.models import CompanyMerge, UnresolvedLead


def make_session():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine)()


def test_same_domain_merges_aliases():
    session = make_session()
    first, created = resolve_or_create_company(session, "示例股份", "https://www.example.com/")
    assert created is True
    session.commit()
    second, created2 = resolve_or_create_company(session, "示例股份（新名）", "https://example.com/")
    assert created2 is False
    assert second.id == first.id
    assert "示例股份（新名）" in second.aliases


def test_name_only_never_merges():
    session = make_session()
    first, _ = resolve_or_create_company(session, "同名公司", None)
    session.commit()
    second, created = resolve_or_create_company(session, "同名公司", None)
    assert created is True
    assert second.id != first.id
    assert first.resolution_status == "unresolved"


def test_external_id_matches():
    session = make_session()
    first, _ = resolve_or_create_company(session, "某公司", None, external_ids={"cik": "0001"})
    session.commit()
    second, created = resolve_or_create_company(session, "某公司（英文名）", None, external_ids={"cik": "0001"})
    assert created is False
    assert second.id == first.id


def test_unresolved_lead_and_merge_log():
    session = make_session()
    lead = record_unresolved_lead(
        session, 1, source_url="https://x.example/a", title="候选", reason="无域名且无外部ID",
    )
    session.commit()
    assert lead.status == "unresolved"
    left, _ = resolve_or_create_company(session, "A", "https://a.example")
    right, _ = resolve_or_create_company(session, "B", "https://b.example")
    merge_companies(session, left.id, right.id, rule="domain_alias", note="测试")
    session.commit()
    assert session.scalar(select(func.count()).select_from(UnresolvedLead)) == 1
    assert session.scalar(select(func.count()).select_from(CompanyMerge)) == 1