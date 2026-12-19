"""签名 webhook outbox：HMAC-SHA256 + 幂等投递日志。"""
from __future__ import annotations

import hashlib
import hmac
import json
import time
from datetime import UTC, datetime
from typing import Any

import httpx
from sqlalchemy.orm import Session

from signallens.models import WebhookDelivery


def sign_body(secret: str, body: str) -> str:
    return hmac.new(secret.encode("utf-8"), body.encode("utf-8"), hashlib.sha256).hexdigest()


def deliver_webhook(
    session: Session,
    settings: Any,
    opportunity: Any,
    *,
    event_type: str = "opportunity_created",
) -> bool:
    """投递并记录 WebhookDelivery；未配置 URL 则跳过。"""
    if not settings.webhook_url:
        return False
    payload = {
        "event": event_type,
        "opportunity_id": opportunity.id,
        "company": {"id": opportunity.company_id},
        "buying_stage": opportunity.buying_stage,
    }
    body = json.dumps(payload, ensure_ascii=False)
    signature = sign_body(settings.webhook_secret, body)
    headers = {"Content-Type": "application/json", "X-SignalLens-Signature": signature}
    attempt = 1
    while attempt <= settings.webhook_max_attempts:
        delivery = WebhookDelivery(
            opportunity_id=opportunity.id, event_type=event_type, attempt=attempt, status="pending",
        )
        session.add(delivery)
        session.flush()
        try:
            response = httpx.post(
                settings.webhook_url, content=body, headers=headers,
                timeout=settings.webhook_timeout_seconds,
            )
            ok = response.status_code < 400
            delivery.status = "ok" if ok else "error"
            delivery.response_code = response.status_code
            delivery.error = "" if ok else f"HTTP {response.status_code}"
            delivery.sent_at = datetime.now(UTC)
            session.commit()
            return ok
        except httpx.HTTPError as exc:
            delivery.status = "error"
            delivery.error = str(exc)[:200]
            session.commit()
            attempt += 1
            time.sleep(min(2 ** attempt, 30))
    return False