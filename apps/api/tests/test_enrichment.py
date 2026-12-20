"""官网健康检查/sitemap 富化开关测试（P1-4）。"""
from __future__ import annotations

from datetime import UTC, datetime

import pytest
from pydantic import ValidationError
from sqlalchemy.orm import Session

from signallens.classification import seed_industry_codes
from signallens.config import Settings
from signallens.db import Base, build_engine
from signallens.models import Evidence, ICPProfile, SearchRun
from signallens.pipeline import process_document
from signallens.providers.base import FetchedDocument
from signallens.schemas_api import RunCreate


def _valid_payload() -> dict:
    return {"name": "x", "keywords": ["k"], "mode": "fixture"}


def test_enrichment_validator_rejects_unknown_key():
    payload = _valid_payload()
    payload["enrichment"] = {"email_finder": True}
    with pytest.raises(ValidationError):
        RunCreate(**payload)


def test_enrichment_validator_accepts_known_keys():
    payload = _valid_payload()
    payload["enrichment"] = {"website_health": True, "sitemap": False}
    assert RunCreate(**payload).enrichment == {"website_health": True, "sitemap": False}


def test_pipeline_enrichment_creates_evidence(tmp_path, monkeypatch):
    engine = build_engine("sqlite:///" + (tmp_path / "e.db").as_posix())
    Base.metadata.create_all(engine)
    settings = Settings(
        data_dir=tmp_path, robots_unknown_policy="allow",
        http_min_interval_seconds=0, http_cache_ttl_seconds=0,
    )
    html = "<html><head><title>Enrich Co</title></head><body>新建生产基地。工业软件。联系 info@example.com</body></html>"

    async def fake_health(url: str, _settings) -> dict:
        assert url == "https://enrich.example.com"
        return {
            "score": 80.0, "max_score": 100.0, "grade": "A",
            "checks_passed": 20, "checks_failed": 9, "issues": [{"check": "title_tag"}],
            "evidence": [],
        }

    async def fake_sitemap(url: str, _settings) -> dict:
        assert url.endswith("/sitemap.xml")
        return {
            "total_pages": 1,
            "categories": {"blog": ["https://enrich.example.com/blog/1"], "legal": [], "product": []},
            "truncated": False, "evidence": [],
        }

    monkeypatch.setattr("signallens.providers.website_health.run_health_check", fake_health)
    monkeypatch.setattr("signallens.providers.sitemap_crawler.crawl_sitemap", fake_sitemap)
    with Session(engine) as session:
        seed_industry_codes(session)
        profile = ICPProfile(name="enrich", offer="工业软件", keywords=["工业软件"], signal_types=["expansion"])
        session.add(profile)
        session.flush()
        run = SearchRun(icp_profile_id=profile.id, mode="fixture", run_kind="discovery", status="running", warnings=[])
        session.add(run)
        session.flush()
        icp = {
            "offer": "工业软件",
            "keywords": ["工业软件"],
            "signal_types": [],
            "time_window_days": 30,
            "industry_filter": {"scheme": "GBT_4754_2017_XG1", "version": "GBT_4754_2017_XG1", "include": ["C"]},
            "exclusions": {"domains": [], "keywords": []},
            "seed_domains": [],
            "include_descendants": False,
            "enrichment": {"website_health": True, "sitemap": True},
        }
        doc = FetchedDocument(
            provider="company_site",
            source_url="https://enrich.example.com",
            canonical_url="https://enrich.example.com",
            title="Enrich Co",
            published_at=datetime.now(UTC),
            raw_excerpt=html,
            author_publisher="Enrich Co",
            metadata={"industry_code": {"scheme": "GBT_4754_2017_XG1", "code": "34"}},
        )
        process_document(session, doc, run, icp, settings)
        session.commit()
        providers = {
            row.provider for row in session.query(Evidence).filter(Evidence.provider.in_(["website_health", "sitemap_crawler"]))
        }
    assert providers == {"website_health", "sitemap_crawler"}
