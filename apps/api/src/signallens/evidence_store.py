"""Evidence 存储：URL 规范化、内容哈希、去重与跨 run 复用。"""
from __future__ import annotations

import hashlib
from datetime import UTC, datetime
from urllib.parse import urlparse

import tldextract
from sqlalchemy import select
from sqlalchemy.orm import Session

from signallens.models import Evidence, RunEvidence
from signallens.providers.base import FetchedDocument

_extract = tldextract.TLDExtract(suffix_list_urls=())


def content_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def normalize_url(url: str) -> str:
    """规范化：小写 scheme/host、去 www、默认端口、去 fragment、根路径尾斜杠。"""
    parsed = urlparse(url)
    scheme = parsed.scheme.lower()
    host = parsed.hostname or ""
    try:
        host = host.encode("idna").decode("ascii")
    except UnicodeError:
        pass
    host = host.lower()
    host = host.removeprefix("www.")
    if parsed.port is not None and not (
        (scheme == "http" and parsed.port == 80) or (scheme == "https" and parsed.port == 443)
    ):
        host = f"{host}:{parsed.port}"
    path = parsed.path or "/"
    if path != "/" and path.endswith("/"):
        path = path.rstrip("/")
    query = f"?{parsed.query}" if parsed.query else ""
    return f"{scheme}://{host}{path}{query}"


def canonical_domain(url: str) -> str | None:
    """用 public suffix 规则取注册域；取不到返回 None（不进入商机）。"""
    parsed = urlparse(url)
    if not parsed.scheme:
        parsed = urlparse("https://" + url)
    host = parsed.hostname or ""
    try:
        ascii_host = host.encode("idna").decode("ascii")
    except UnicodeError:
        return None
    try:
        ext = _extract(f"{parsed.scheme}://{ascii_host}/")
    except (ValueError, TypeError):
        return None
    if not (ext.domain and ext.suffix):
        return None
    return f"{ext.domain}.{ext.suffix}".lower()


class EvidenceStore:
    """公司级 Evidence 的去重写入与 RunEvidence 引用。"""

    def __init__(self, session: Session, run_id: int):
        self.session = session
        self.run_id = run_id

    def store(self, doc: FetchedDocument, company_id: int | None) -> tuple[Evidence, bool]:
        """返回 (evidence, was_reused)；同 URL+哈希 跨 run 复用。"""
        digest = doc.content_hash or content_hash(doc.raw_excerpt)
        canonical = normalize_url(doc.canonical_url or doc.source_url)
        existing = self.session.scalar(
            select(Evidence).where(
                Evidence.canonical_url == canonical, Evidence.content_hash == digest
            )
        )
        if existing is not None:
            already_linked = self.session.scalar(
                select(RunEvidence).where(
                    RunEvidence.run_id == self.run_id, RunEvidence.evidence_id == existing.id
                )
            )
            if already_linked is None:
                self.session.add(RunEvidence(run_id=self.run_id, evidence_id=existing.id, was_reused=True))
            return existing, True
        evidence = Evidence(
            company_id=company_id,
            provider=doc.provider,
            source_url=doc.source_url,
            canonical_url=canonical,
            fetched_at=doc.fetched_at or datetime.now(UTC),
            published_at=doc.published_at,
            content_hash=digest,
            raw_excerpt=doc.raw_excerpt,
            provenance="fixture" if doc.provider == "fixture" else "scraped",
            verification=doc.metadata.get("verification", "unverified"),
            metadata_json=doc.metadata,
            publisher_role=doc.metadata.get("publisher_role"),
            document_type=doc.metadata.get("document_type"),
            external_id=doc.metadata.get("external_id"),
        )
        self.session.add(evidence)
        self.session.flush()
        self.session.add(RunEvidence(run_id=self.run_id, evidence_id=evidence.id, was_reused=False))
        return evidence, False