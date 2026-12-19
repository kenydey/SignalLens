"""签名 webhook 投递与日志测试。"""
from __future__ import annotations

import httpx
import respx
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from signallens.config import Settings
from signallens.db import Base
from signallens.models import WebhookDelivery
from signallens.webhook import deliver_webhook, sign_body


def _session():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine)()


class _Opp:
    id = 1
    company_id = 2
    buying_stage = "trigger"


def test_webhook_delivery_records_signature(tmp_path):
    settings = Settings(
        webhook_url="https://hooks.example.com/x", webhook_secret="s3cret",
        webhook_timeout_seconds=5, webhook_max_attempts=2, data_dir=tmp_path,
    )
    session = _session()
    with respx.mock:
        route = respx.post("https://hooks.example.com/x").mock(return_value=httpx.Response(200))
        ok = deliver_webhook(session, settings, _Opp())
    assert ok is True
    assert route.call_count == 1
    request = route.calls[0].request
    expected = sign_body("s3cret", request.content.decode("utf-8"))
    assert request.headers["X-SignalLens-Signature"] == expected
    delivery = session.scalar(select(WebhookDelivery))
    assert delivery.status == "ok"
    assert delivery.response_code == 200


def test_webhook_skipped_without_url(tmp_path):
    settings = Settings(webhook_url="", data_dir=tmp_path)
    session = _session()
    assert deliver_webhook(session, settings, _Opp()) is False
    assert session.scalar(select(WebhookDelivery)) is None
