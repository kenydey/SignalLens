"""联系人抽取：零猜测、stale、suppression 级联测试。"""
from datetime import UTC, datetime, timedelta

from signallens.contacts import (
    extract_contact_points,
    filter_suppressed_points,
    is_stale,
    suppression_key,
)
from signallens.providers.base import FetchedDocument

NOW = datetime(2026, 12, 19, tzinfo=UTC)


def _doc(text: str) -> FetchedDocument:
    return FetchedDocument(
        provider="demo", source_url="https://example.com/contact", canonical_url="https://example.com/contact",
        title="联系我们", published_at=NOW, raw_excerpt=text,
        metadata={"evidence_id": 1},
    )


def test_extract_present_business_contacts():
    doc = _doc("采购部：buyer@example.com 电话 021-12345678；销售：sales@example.com")
    points = extract_contact_points(doc)
    emails = [p for p in points if p.kind == "email"]
    phones = [p for p in points if p.kind == "phone"]
    assert [e.value for e in emails] == ["buyer@example.com", "sales@example.com"]
    assert len(phones) == 1
    assert phones[0].normalized.startswith("+8621")
    assert all(p.evidence_id == 1 for p in points)


def test_no_guess_when_absent():
    points = extract_contact_points(_doc("公司联系方式请电话垂询。"))
    assert points == []


def test_invalid_phone_not_output():
    doc = _doc("电话 12345")
    assert extract_contact_points(doc) == []


def test_stale_and_suppression():
    assert is_stale(NOW - timedelta(days=91), now=NOW) is True
    assert is_stale(NOW - timedelta(days=89), now=NOW) is False
    points = extract_contact_points(_doc("邮箱：a@example.com"))
    key = suppression_key("email", "a@example.com")
    assert filter_suppressed_points(points, {key}) == []
    assert filter_suppressed_points(points, set()) == points
