"""fixture 录制与脱敏：剔除 Cookie/Authorization/密钥/个人邮箱手机号。"""
from __future__ import annotations

import json
import re
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

REDACT_PATTERNS: list[tuple[str, str]] = [
    (r"(?i)(authorization\s*[:=]\s*)(bearer\s+)?[A-Za-z0-9._-]{8,}", r"\1<REDACTED_AUTH>"),
    (r"(?i)(cookie\s*[:=]\s*)[^\r\n,;]+", r"\1<REDACTED_COOKIE>"),
    (r"\b(sk-[A-Za-z0-9]{16,}|AIza[0-9A-Za-z_-]{20,}|AKIA[0-9A-Z]{16})\b", "<REDACTED_KEY>"),
    (r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b", "<REDACTED_EMAIL>"),
    (r"(?<![0-9A-Za-z])(\+?\d{1,3}[\s-])?\d{7,13}(?![0-9A-Za-z])", "<REDACTED_PHONE>"),
]


def redact_text(text: str) -> str:
    for pattern, replacement in REDACT_PATTERNS:
        text = re.sub(pattern, replacement, text)
    return text


def redact_payload(payload: Any) -> Any:
    if isinstance(payload, str):
        return redact_text(payload)
    if isinstance(payload, list):
        return [redact_payload(item) for item in payload]
    if isinstance(payload, dict):
        return {key: redact_payload(value) for key, value in payload.items()}
    return payload


def save_fixture(
    path: Path,
    payload: Any,
    *,
    provider: str,
    operation: str,
    terms_status: str,
    captured_at: datetime | None = None,
) -> Path:
    captured_at = captured_at or datetime.now(UTC)
    fixture = {
        "provider": provider,
        "operation": operation,
        "terms_status": terms_status,
        "captured_at": captured_at.isoformat(),
        "payload": redact_payload(payload),
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(fixture, ensure_ascii=False, indent=2), encoding="utf-8")
    return path