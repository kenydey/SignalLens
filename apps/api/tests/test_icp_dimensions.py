"""六维 ICP 评分维度：标准行业码三态、Evidence 消费、掩码与确定性。"""
from datetime import UTC, datetime, timedelta

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from signallens.classification import seed_industry_codes
from signallens.db import Base
from signallens.models import Company, ContactPoint
from signallens.scoring.icp_dimensions import mask, score_dimensions
from signallens.signals import SignalDraft

NOW = datetime(2026, 12, 19, tzinfo=UTC)
SCHEME = "GBT_4754_2017_XG1"


def make_session():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    session = sessionmaker(bind=engine)()
    seed_industry_codes(session)
    return session


def _company(**kwargs) -> Company:
    return Company(name="示例公司", canonical_domain="example.com", **kwargs)


def _signal(signal_type: str, evidence_id: int, days_ago: int = 5) -> SignalDraft:
    return SignalDraft(
        signal_type=signal_type, company_name="示例公司", company_domain="example.com",
        evidence_id=evidence_id, published_at=NOW - timedelta(days=days_ago),
    )


def _icp(**kwargs):
    base = {
        "time_window_days": 30,
        "signal_types": ["expansion", "hiring"],
        "industry_filter": {
            "scheme": SCHEME, "version": SCHEME,
            "include": ["C"], "exclude": [], "include_descendants": True,
        },
    }
    base.update(kwargs)
    return base


def _dims(session, *, company=None, industries=None, icp=None, signals=None, contacts=None,
          evidence_count: int = 0):
    return score_dimensions(
        session,
        company=company or _company(),
        industries=industries or [],
        icp=icp or _icp(),
        signals=signals or [],
        contacts=contacts or [],
        evidence_count=evidence_count,
        now=NOW,
    )


def test_industry_match_mismatch_unknown():
    session = make_session()
    match = _dims(session, industries=[(SCHEME, "342")])["industry_fit"]
    assert match["available"] is True
    assert match["score"] == 25.0
    assert any("342" in reason for reason in match["reasons"])

    mismatch = _dims(session, industries=[(SCHEME, "J")])["industry_fit"]
    assert mismatch["available"] is True
    assert mismatch["score"] == 0.0
    assert mismatch["reasons"]

    unknown = _dims(session, industries=[])["industry_fit"]
    assert unknown["available"] is False
    assert unknown["score"] == 0.0

    wrong_scheme = _dims(session, industries=[("GBT_4754_2017", "C")])["industry_fit"]
    assert wrong_scheme["available"] is False

    missing_code = _dims(
        session, industries=[(SCHEME, "342")],
        icp=_icp(industry_filter={
            "scheme": SCHEME, "version": SCHEME,
            "include": ["NO_SUCH_CODE"], "exclude": [], "include_descendants": True,
        }),
    )["industry_fit"]
    assert missing_code["available"] is False


def test_contact_quality_missing_available_false():
    session = make_session()
    dim = _dims(session, contacts=[])["contact_quality"]
    assert dim["available"] is False
    assert dim["score"] == 0.0
    assert dim["reasons"] == ["未找到"]


def test_contact_quality_counts_public_points():
    session = make_session()
    contacts = [
        ContactPoint(kind="email", value="buyer@example.com", scope="contact",
                     source_url="https://example.com/contact", fetched_at=NOW, evidence_id=1),
        ContactPoint(kind="phone", value="+862112345678", scope="contact",
                     source_url="https://example.com/contact", fetched_at=NOW, evidence_id=1),
    ]
    dim = _dims(session, contacts=contacts)["contact_quality"]
    assert dim["available"] is True
    assert dim["score"] == 10.0
    assert any("邮箱" in reason for reason in dim["reasons"])
    assert any("电话" in reason for reason in dim["reasons"])


def test_reasons_carry_evidence_id():
    session = make_session()
    dims = _dims(
        session,
        signals=[_signal("expansion", 1), _signal("procurement", 2)],
    )
    assert dims["pain_signals"]["available"] is True
    assert any("evidence 1" in reason for reason in dims["pain_signals"]["reasons"])
    assert dims["revenue_signals"]["available"] is True
    assert any("evidence 2" in reason for reason in dims["revenue_signals"]["reasons"])
    assert dims["pain_signals"]["score"] == 6.0
    assert dims["revenue_signals"]["score"] == 6.0


def test_signals_without_evidence_ignored():
    session = make_session()
    draft = SignalDraft(
        signal_type="expansion", company_name="x", company_domain=None,
        evidence_id=None, published_at=NOW,
    )
    dims = _dims(session, signals=[draft])
    assert dims["pain_signals"]["available"] is False


def test_company_size_only_with_source():
    session = make_session()
    missing = _dims(session)["company_size"]
    assert missing["available"] is False
    assert missing["score"] == 0.0

    sourced = _dims(
        session,
        company=_company(aliases=["华东智造"], external_ids={"credit_code": "91310000"}),
        evidence_count=3,
    )["company_size"]
    assert sourced["available"] is True
    assert sourced["score"] > 0
    assert any("别名" in reason for reason in sourced["reasons"])
    assert any("外部 ID" in reason for reason in sourced["reasons"])
    assert any("3 条证据" in reason for reason in sourced["reasons"])


def test_window_excludes_stale_signals():
    session = make_session()
    dims = _dims(session, signals=[_signal("expansion", 1, days_ago=60)])
    assert dims["pain_signals"]["available"] is False


def test_determinism():
    session = make_session()
    kwargs = {
        "company": _company(aliases=["华东智造"]),
        "industries": [(SCHEME, "342")],
        "signals": [_signal("expansion", 1), _signal("hiring", 2)],
        "contacts": [ContactPoint(kind="email", value="a@example.com", scope="contact",
                                  source_url="https://example.com/", fetched_at=NOW, evidence_id=1)],
        "evidence_count": 2,
    }
    first = _dims(session, **kwargs)
    second = _dims(session, **kwargs)
    assert first == second
    for dim in first.values():
        assert set(dim) == {"score", "max", "reasons", "available"}
        assert 0.0 <= dim["score"] <= dim["max"]


def test_mask_feeds_scoring_requested_mask():
    session = make_session()
    dims = _dims(session, signals=[_signal("expansion", 1)])
    masked = mask(dims)
    assert set(masked) == {"signal_types"}
    types = masked["signal_types"]
    assert types["expansion"] is True
    assert types["procurement"] is False
    assert types["technology"] is False

