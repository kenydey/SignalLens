"""fixture 录制脱敏与 CCGP 解析测试。"""
import json
from pathlib import Path

from signallens.providers.ccgp import CcgpProvider, parse_notice_rows
from signallens.providers.recorder import redact_text, save_fixture

ROOT = Path(__file__).resolve().parents[4]


def test_redaction_rules():
    text = "Authorization: Bearer sk-abcdefgh1234567890; Cookie: session=abc; email zhangsan@example.com phone +86 13800138000 key AIzaSyA1234567890abcdefgh"
    cleaned = redact_text(text)
    assert "sk-abcdefgh" not in cleaned
    assert "zhangsan@example.com" not in cleaned
    assert "13800138000" not in cleaned
    assert "<REDACTED_EMAIL>" in cleaned
    assert "<REDACTED_PHONE>" in cleaned


def test_ccgp_parses_list_page():
    payload = json.loads((ROOT / "fixtures" / "ccgp_sample.json").read_text(encoding="utf-8"))["payload"]
    rows = parse_notice_rows(payload)
    assert len(rows) == 2
    assert "中标公告" in rows[0]["title"]
    hits = CcgpProvider().search_with_page(payload, "采购")
    assert hits[0].url.startswith("http://www.ccgp.gov.cn/")


def test_saved_fixture_carries_metadata(tmp_path):
    path = save_fixture(
        tmp_path / "sample.json",
        {"Authorization": "Bearer sk-secret1234567890abcdef", "email": "a@b.com"},
        provider="demo", operation="search", terms_status="approved",
    )
    raw = path.read_text(encoding="utf-8")
    assert "captured_at" in raw
    assert "terms_status" in raw
    assert "sk-secret" not in raw
    assert "a@b.com" not in raw
