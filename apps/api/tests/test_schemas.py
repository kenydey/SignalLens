"""联系人输入契约：必须绑定证据、角色受限。"""
from datetime import UTC, datetime

import pytest
from pydantic import ValidationError

from signallens.schemas import ContactCreate, ContactPointCreate

NOW = datetime(2026, 12, 19, 0, 0, tzinfo=UTC)


def test_contact_requires_evidence():
    with pytest.raises(ValidationError):
        ContactCreate(
            company_id=1, name="张三", source_url="https://example.com/team",
            fetched_at=NOW, evidence_id=0,
        )


def test_contact_point_requires_evidence_and_scope():
    with pytest.raises(ValidationError):
        ContactPointCreate(
            kind="email", value="a@example.com", scope="personal",
            source_url="https://example.com", fetched_at=NOW, evidence_id=0,
        )


def test_email_value_validated():
    with pytest.raises(ValidationError):
        ContactPointCreate(
            kind="email", value="not-an-email", scope="contact",
            source_url="https://example.com", fetched_at=NOW, evidence_id=1,
        )


def test_valid_contact_accepted():
    contact = ContactCreate(
        company_id=1, name="李四", title="采购总监", source_url="https://example.com/team",
        fetched_at=NOW, evidence_id=1,
        points=[
            ContactPointCreate(
                kind="email", value="buyer@example.com", scope="contact",
                source_url="https://example.com/team", fetched_at=NOW, evidence_id=1,
            )
        ],
    )
    assert contact.points[0].scope.value == "contact"