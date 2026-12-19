"""URL 规范化与 Evidence 去重/复用测试。"""
from datetime import UTC, datetime

from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import sessionmaker

from signallens.db import Base
from signallens.evidence_store import EvidenceStore, canonical_domain, normalize_url
from signallens.models import Evidence, RunEvidence
from signallens.providers.base import FetchedDocument


def make_session():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine)()


def _doc(url: str, text: str = "内容A") -> FetchedDocument:
    return FetchedDocument(
        provider="demo", source_url=url, canonical_url=url, title="t",
        published_at=datetime(2026, 12, 19, tzinfo=UTC), raw_excerpt=text,
    )


def test_normalize_url_cases():
    assert normalize_url("HTTPS://WWW.Example.COM/Path/") == "https://example.com/Path"
    assert normalize_url("https://example.com:443/x") == "https://example.com/x"
    assert normalize_url("http://example.com:80/x") == "http://example.com/x"
    assert normalize_url("https://example.com/x#frag") == "https://example.com/x"
    assert normalize_url("https://example.com") == "https://example.com/"


def test_canonical_domain_public_suffix_and_idn():
    assert canonical_domain("https://www.Example.co.uk/x") == "example.co.uk"
    assert canonical_domain("https://sub.example.com/x") == "example.com"
    assert canonical_domain("https://bücher.example.com/x") == "example.com"
    assert normalize_url("https://bücher.example.com/x") == "https://xn--bcher-kva.example.com/x"
    assert canonical_domain("https://localhost/x") is None


def test_dedupe_and_reuse_across_runs():
    session = make_session()
    store1 = EvidenceStore(session, run_id=1)
    doc = _doc("https://example.com/a", "同一份内容")
    evidence, reused = store1.store(doc, company_id=None)
    assert reused is False
    session.commit()
    evidence2, reused2 = store1.store(doc, company_id=None)
    assert reused2 is True
    assert evidence2.id == evidence.id
    session.commit()
    store2 = EvidenceStore(session, run_id=2)
    _, reused3 = store2.store(doc, company_id=None)
    assert reused3 is True
    session.commit()
    assert session.scalar(select(func.count()).select_from(Evidence)) == 1
    assert session.scalar(select(func.count()).select_from(RunEvidence)) == 2
    flags = session.scalars(select(RunEvidence.was_reused).order_by(RunEvidence.id)).all()
    assert flags == [False, True]


def test_same_content_different_url_is_not_merged():
    session = make_session()
    store = EvidenceStore(session, run_id=1)
    store.store(_doc("https://example.com/a", "相同文本"), company_id=None)
    store.store(_doc("https://example.com/b", "相同文本"), company_id=None)
    session.commit()
    assert session.scalar(select(func.count()).select_from(Evidence)) == 2