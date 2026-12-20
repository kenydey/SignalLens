"""bricks 直译代码（AGPL-3.0，用户已确认接受）测试。"""
from __future__ import annotations

from signallens.providers.antibot import BROWSER_PROFILES, is_captcha_or_challenge
from signallens.providers.redact import redact_secrets
from signallens.util.identity import (
    append_unique_records,
    left_join_enrichment_records,
    normalize_identity_part,
)


def test_redact_secrets_raw_and_encoded():
    text = "key=sk-abc123 secret sk-abc123 url https://x/?token=sk-abc123"
    cleaned = redact_secrets(text, ["sk-abc123"])
    assert "sk-abc123" not in cleaned
    assert cleaned.count("[redacted]") == 3


def test_captcha_markers():
    assert is_captcha_or_challenge("<html>__cf$cv$params</html>") is True
    assert is_captcha_or_challenge("", "Please verify you are a human") is True
    assert is_captcha_or_challenge("<html>正常页面</html>", "正常内容") is False


def test_browser_profiles():
    assert len(BROWSER_PROFILES) == 4
    assert all(profile["ua"].startswith("Mozilla/5.0") for profile in BROWSER_PROFILES)


def test_identity_normalization():
    assert normalize_identity_part("HTTPS://Example.COM/path/") == "https://example.com/path"
    assert normalize_identity_part("not a url") == "not a url"


def test_append_unique_and_left_join():
    fields = ["company", "domain", "title"]
    identity = ["domain"]
    records, accepted = append_unique_records(
        [],
        [
            {"company": "A", "domain": "https://example.com", "title": "x"},
            {"company": "B", "domain": "https://example.com/", "title": "y"},
        ],
        fields, identity,
    )
    assert len(records) == 1 and len(accepted) == 1
    enriched = left_join_enrichment_records(
        records, [{"company": "", "domain": "https://example.com", "title": "新标题"}],
        fields, identity,
    )
    assert enriched[0]["title"] == "新标题"
    assert enriched[0]["company"] == "A"
