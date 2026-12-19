"""信号检测与招聘帖双路解析测试。"""
from datetime import UTC, datetime

from signallens.providers.base import FetchedDocument
from signallens.signals import JobSignalExtractor, detect_keyword_signals

NOW = datetime(2026, 12, 19, tzinfo=UTC)


def _doc(title: str, text: str, technologies=None, evidence_id=7) -> FetchedDocument:
    return FetchedDocument(
        provider="demo", source_url="https://example.com/jd", canonical_url="https://example.com/jd",
        title=title, published_at=NOW, raw_excerpt=text, author_publisher="示例公司",
        metadata={"technologies": technologies or [], "evidence_id": evidence_id},
    )


def test_job_dual_signal_shares_evidence():
    doc = _doc("招聘高级机械工程师（上海）", "我们正在招聘工程师，需要熟悉数控机床。", ["react", "next.js"])
    drafts = JobSignalExtractor().extract(doc)
    types = {d.signal_type for d in drafts}
    assert types == {"hiring", "technology"}
    assert all(d.evidence_id == 7 for d in drafts)
    hiring = next(d for d in drafts if d.signal_type == "hiring")
    assert hiring.attributes["title"] == "招聘高级机械工程师（上海）"


def test_expansion_and_funding_keywords():
    doc = _doc("某企业扩建新工厂", "公司宣布投资建设新生产基地，同时完成 B 轮融资。")
    drafts = detect_keyword_signals(doc, ["expansion", "funding"])
    types = {d.signal_type for d in drafts}
    assert types == {"expansion", "funding"}
    assert all(d.quote for d in drafts)


def test_disabled_type_not_detected():
    doc = _doc("某企业扩建新工厂", "公司宣布投资建设新生产基地。")
    drafts = detect_keyword_signals(doc, ["funding"])
    assert drafts == []
