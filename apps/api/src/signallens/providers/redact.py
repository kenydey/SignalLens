# SPDX-License-Identifier: AGPL-3.0-only
# Ported verbatim (TypeScript → Python) from BraaMohammed/bricks,
# api/bricks-api/lib/redact.ts. bricks is AGPL-3.0-only.
# 用户已确认接受 AGPL 义务；完整条款见 LICENSES/AGPL-3.0.txt。
"""把已配置的密钥值（原文与 URL 编码）从日志/错误文本中剔除。"""
from __future__ import annotations

from urllib.parse import quote


def redact_secrets(text: str, secrets: list[str]) -> str:
    """对应 bricks redactSecrets(text, secrets)。"""
    result = text
    for secret in secrets:
        trimmed = (secret or "").strip()
        if not trimmed:
            continue
        result = result.replace(trimmed, "[redacted]")
        encoded = quote(trimmed, safe="")
        if encoded != trimmed:
            result = result.replace(encoded, "[redacted]")
    return result
