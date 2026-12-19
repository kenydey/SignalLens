"""ICP 三态匹配、硬门槛与评分测试。"""
from datetime import UTC, datetime, timedelta

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from signallens.classification import seed_industry_codes
from signallens.db import Base
from signallens.icp import evaluate_hard_gates, industry_match
from signallens.models import Company
from signallens.scoring import buying_stage, compute_scores
from signallens.signals import SignalDraft

NOW = datetime(2026, 12, 19, tzinfo=UTC)


def make_session():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    session = sessionmaker(bind=engine)()
    seed_industry_codes(session)
    return session


def _signal(signal_type, days_ago=5, evidence_id=1, title="") -> SignalDraft:
    return SignalDraft(
        signal_type=signal_type, company_name="示例公司", company_domain="example.com",
        evidence_id=evidence_id, published_at=NOW - timedelta(days=days_ago),
        attributes={"title": title} if title else {},
    )


def test_industry_tri_state():
    session = make_session()
    filter_xg1 = {"scheme": "GBT_4754_2017_XG1", "version": "GBT_4754_2017_XG1", "include": ["C"], "include_descendants": True}
    assert industry_match(session, [("GBT_4754_2017_XG1", "342")], filter_xg1) == "match"
    assert industry_match(session, [("GBT_4754_2017_XG1", "J")], filter_xg1) == "mismatch"
    assert industry_match(session, [], filter_xg1) == "unknown"
    assert industry_match(session, [("GBT_4754_2017", "C")], filter_xg1) == "unknown"


def test_hard_gates_block_missing_evidence_and_expired():
    session = make_session()
    company = Company(name="示例公司", canonical_domain="example.com", resolution_status="resolved")
    session.add(company)
    session.flush()
    icp = {
        "time_window_days": 30,
        "signal_types": ["expansion"],
        "exclusions": {"domains": []},
        "industry_filter": {"scheme": "GBT_4754_2017_XG1", "version": "GBT_4754_2017_XG1", "include": ["C"], "include_descendants": True},
    }
    no_evidence = SignalDraft(signal_type="expansion", company_name="x", company_domain=None, evidence_id=None, published_at=NOW)
    gate = evaluate_hard_gates(session, company, [("GBT_4754_2017_XG1", "342")], [no_evidence], icp, now=NOW)
    assert gate.passed is False
    expired = _signal("expansion", days_ago=60, evidence_id=1)
    gate2 = evaluate_hard_gates(session, company, [("GBT_4754_2017_XG1", "342")], [expired], icp, now=NOW)
    assert gate2.passed is False
    assert "时间窗" in gate2.reason_text


def test_hard_gates_pass_and_domain_exclusion():
    session = make_session()
    company = Company(name="示例公司", canonical_domain="example.com", resolution_status="resolved")
    session.add(company)
    session.flush()
    icp = {
        "time_window_days": 30,
        "signal_types": ["expansion"],
        "exclusions": {"domains": []},
        "industry_filter": {"scheme": "GBT_4754_2017_XG1", "version": "GBT_4754_2017_XG1", "include": ["C"], "include_descendants": True},
    }
    gate = evaluate_hard_gates(session, company, [("GBT_4754_2017_XG1", "342")], [_signal("expansion", 5, 1)], icp, now=NOW)
    assert gate.passed is True, gate.reason_text
    icp_excl = dict(icp)
    icp_excl["exclusions"] = {"domains": ["example.com"]}
    gate2 = evaluate_hard_gates(session, company, [("GBT_4754_2017_XG1", "342")], [_signal("expansion", 5, 1)], icp_excl, now=NOW)
    assert gate2.passed is False


def test_scoring_mask_and_determinism():
    signals = [_signal("expansion", 5, 1), _signal("hiring", 10, 2)]
    score = compute_scores(
        signals=signals, icp={"time_window_days": 30},
        fit_conditions={"industry": "match", "geo": "unknown"},
        source_quality=0.8, corroboration=0.5, now=NOW,
        requested_mask={"expansion": True, "hiring": True},
    )
    assert score.partial_score is False
    assert score.total > 0
    score2 = compute_scores(
        signals=signals, icp={"time_window_days": 30},
        fit_conditions={"industry": "match", "geo": "unknown"},
        source_quality=0.8, corroboration=0.5, now=NOW,
        requested_mask={"expansion": True, "hiring": True},
    )
    assert score.to_dict() == score2.to_dict()
    partial = compute_scores(
        signals=signals, icp={"time_window_days": 30},
        fit_conditions={"industry": "match"},
        source_quality=0.8, corroboration=0.5, now=NOW,
        requested_mask={"expansion": True, "hiring": False},
    )
    assert partial.partial_score is True
    assert partial.available_mask["hiring"] is False


def test_buying_stage_rules():
    assert buying_stage([_signal("funding", 10, 1)], now=NOW) == "trigger"
    assert buying_stage([_signal("hiring", 20, 1), _signal("product_launch", 25, 2)], now=NOW) == "research"
    assert buying_stage([_signal("hiring", 20, 1, "采购总监"), _signal("hiring", 25, 2, "生产负责人")], now=NOW) == "decision"
    assert buying_stage([_signal("hiring", 120, 1)], now=NOW) == "unknown"
