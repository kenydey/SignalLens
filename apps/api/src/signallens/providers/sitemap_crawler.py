# Ported from opengtm (MIT License, Copyright (c) 2026 Federico De Ponte), adapted for SignalLens
"""Sitemap 抓取与 10 类 URL 分类（移植自 opengtm sitemap.py）。

安全加固（原实现没有，SignalLens 必须）：
  1. 每个 URL（根 sitemap、子 sitemap、抽取出的页面 URL）都经
     signallens.providers.http_client.validate_url 校验：仅 http(s)，且拒绝私网/环回主机。
  2. XML 防 DTD：优先 import defusedxml.ElementTree（若已安装）；本项目当前未依赖 defusedxml，
     因此走标准库回退——解析前剔除 "<!DOCTYPE ...>" 声明（含内部子集）再交给
     xml.etree.ElementTree.fromstring，实体引用随 DTD 一并失效、解析失败即整体失败（fail-closed）。
     该选择（defusedxml 优先、标准库剔除 DOCTYPE 回退）记录于此模块注释。
  3. 子 sitemap 并发上限 semaphore(8)；总 URL 上限 max_urls（默认 500，同原实现 MAX_SITEMAP_URLS）。

证据友好：返回结果的 evidence 列表为每个成功抓取并解析的 sitemap XML 文档生成一条记录，
包含 source_url / fetched_at（UTC ISO-8601 字符串）/ content_hash（响应文本 sha256）/
raw_excerpt（响应文本截取前 500 字符）。
"""

from __future__ import annotations

import asyncio
import hashlib
import logging
import re
from datetime import UTC, datetime
from typing import Any
from urllib.parse import urlparse

from signallens.providers.base import ProviderError
from signallens.providers.http_client import HttpFetcher, validate_url

logger = logging.getLogger(__name__)

MAX_SITEMAP_URLS = 500
SUB_SITEMAP_CONCURRENCY = 8
EXCERPT_CHARS = 500

SITEMAP_NS = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}

CATEGORIES: tuple[str, ...] = (
    "blog",
    "product",
    "service",
    "docs",
    "resource",
    "company",
    "legal",
    "contact",
    "landing",
    "other",
)

# 10 类 URL 分类正则表：移植自 opengtm sitemap.py L44-134（含德语 /magazin /impressum /datenschutz /dsgvo 等）
URL_PATTERNS: dict[str, list[str]] = {
    "blog": [
        r"/blog/?",
        r"/magazine/?",
        r"/magazin/?",
        r"/news/?",
        r"/articles?/?",
        r"/posts?/?",
        r"/insights?/?",
        r"/stories/?",
        r"/updates?/?",
        r"/press/?",
    ],
    "product": [
        r"/products?/?",
        r"/solutions?/?",
        r"/pricing/?",
        r"/features?/?",
        r"/plans?/?",
        r"/offerings?/?",
        r"/store/?",
        r"/shop/?",
        r"/catalog/?",
    ],
    "service": [
        r"/services?/?",
        r"/consulting/?",
        r"/agency/?",
        r"/professional-services/?",
    ],
    "docs": [
        r"/docs?/?",
        r"/documentation/?",
        r"/guides?/?",
        r"/tutorials?/?",
        r"/help/?",
        r"/kb/?",
        r"/knowledge-base/?",
        r"/faq/?",
    ],
    "resource": [
        r"/whitepapers?/?",
        r"/case-studies?/?",
        r"/case_studies?/?",
        r"/templates?/?",
        r"/tools?/?",
        r"/calculators?/?",
        r"/webinars?/?",
        r"/videos?/?",
        r"/ebooks?/?",
        r"/reports?/?",
        r"/resources?/?",
    ],
    "company": [
        r"/about/?",
        r"/about-us/?",
        r"/team/?",
        r"/careers?/?",
        r"/jobs?/?",
        r"/culture/?",
        r"/company/?",
        r"/who-we-are/?",
    ],
    "legal": [
        r"/imprint/?",
        r"/impressum/?",
        r"/privacy/?",
        r"/privacy-policy/?",
        r"/datenschutz/?",
        r"/terms/?",
        r"/agb/?",
        r"/legal/?",
        r"/disclaimer/?",
        r"/cookies?/?",
        r"/gdpr/?",
        r"/dsgvo/?",
    ],
    "contact": [
        r"/contact/?",
        r"/contact-us/?",
        r"/get-in-touch/?",
        r"/support/?",
    ],
    "landing": [
        r"/campaigns?/?",
        r"/lp/?",
        r"/landing/?",
        r"/offers?/?",
        r"/promotions?/?",
    ],
}

DANGEROUS_PROTOCOLS: tuple[str, ...] = (
    "javascript:",
    "file:",
    "data:",
    "vbscript:",
    "about:",
    "chrome:",
    "chrome-extension:",
)

_XML_DECL_RE = re.compile(r"<\?xml[^>]*\?>", re.IGNORECASE)
_DOCTYPE_START_RE = re.compile(r"<!doctype", re.IGNORECASE)


def classify_url(url: str) -> str:
    """基于路径模式把 URL 归入 10 类之一（模式表同 opengtm sitemap.py）。"""
    path = urlparse(url).path.lower()
    for label, patterns in URL_PATTERNS.items():
        if any(re.search(pattern, path) for pattern in patterns):
            return label
    return "other"


def _safe_url(url: str) -> str | None:
    """先挡危险协议，再走 validate_url（http(s) + 非私网/环回）；不合法返回 None。"""
    stripped = url.strip()
    lowered = stripped.lower()
    if any(lowered.startswith(proto) for proto in DANGEROUS_PROTOCOLS):
        logger.debug("sitemap 丢弃危险协议 URL: %s", stripped)
        return None
    try:
        return validate_url(stripped)
    except ProviderError as exc:
        logger.debug("sitemap 丢弃非法 URL %s: %s", stripped, exc)
        return None


def _strip_doctype(text: str) -> str:
    """剔除 "<!DOCTYPE ...>" 声明（含内部子集）；未闭合则抛 ValueError 使解析失败关闭。"""
    result = text
    while True:
        match = _DOCTYPE_START_RE.search(result)
        if match is None:
            return result
        depth = 0
        quote: str | None = None
        i = match.end()
        end: int | None = None
        while i < len(result):
            ch = result[i]
            if quote is not None:
                if ch == quote:
                    quote = None
            elif ch in ("'", '"'):
                quote = ch
            elif ch == "[":
                depth += 1
            elif ch == "]":
                depth -= 1
            elif ch == ">" and depth <= 0:
                end = i
                break
            i += 1
        if end is None:
            raise ValueError("未闭合的 <!DOCTYPE> 声明")
        result = result[: match.start()] + result[end + 1 :]


def _parse_xml(text: str):
    """防 DTD 的 XML 解析；返回根元素，失败返回 None（由调用方决定降级为 error 结果）。"""
    text = _XML_DECL_RE.sub("", text, count=1)
    try:
        from defusedxml import ElementTree
    except ImportError:
        from xml.etree import ElementTree

        try:
            text = _strip_doctype(text)
        except ValueError as exc:
            logger.warning("sitemap XML 解析失败: %s", exc)
            return None
    try:
        return ElementTree.fromstring(text)
    except (ElementTree.ParseError, ValueError) as exc:
        logger.warning("sitemap XML 解析失败: %s", exc)
        return None


def _extract_child_locs(root) -> list[str]:
    """从 sitemap index 提取子 sitemap 的 <loc> 列表。"""
    locs: list[str] = []
    for elem in root.findall(".//sm:sitemap/sm:loc", SITEMAP_NS):
        if elem.text and elem.text.strip():
            locs.append(elem.text.strip())
    return locs


def _extract_urls(root) -> list[str]:
    """从 URL sitemap 提取 <url><loc>；每个 URL 都过 _safe_url 校验。"""
    urls: list[str] = []
    for url_elem in root.findall(".//sm:url", SITEMAP_NS):
        loc_elem = url_elem.find("sm:loc", SITEMAP_NS)
        if loc_elem is None or not loc_elem.text or not loc_elem.text.strip():
            continue
        safe = _safe_url(loc_elem.text)
        if safe is not None:
            urls.append(safe)
    return urls


def _evidence_record(source_url: str, text: str, fetched_at: str, digest: str) -> dict:
    """一条 sitemap 文档证据：来源 URL、抓取时间（UTC）、内容哈希、响应片段。"""
    return {
        "source_url": source_url,
        "fetched_at": fetched_at,
        "content_hash": digest,
        "raw_excerpt": text[:EXCERPT_CHARS],
    }


async def _fetch_xml(fetcher: HttpFetcher, url: str) -> tuple[str, str, str]:
    """抓取一个 sitemap XML 文档；返回 (文本, fetched_at ISO, sha256)。失败抛异常。"""
    text = await fetcher.request_text("GET", url)
    fetched_at = datetime.now(UTC).isoformat()
    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
    return text, fetched_at, digest


async def _fetch_child_sitemap(
    fetcher: HttpFetcher, sem: asyncio.Semaphore, loc: str
) -> tuple[list[str], dict | None]:
    """抓取并解析一个子 sitemap；返回 (页面 URL 列表, 证据记录或 None)。失败静默跳过。"""
    safe = _safe_url(loc)
    if safe is None:
        logger.info("sitemap 跳过非法子 sitemap: %s", loc.strip())
        return [], None
    async with sem:
        try:
            text, fetched_at, digest = await _fetch_xml(fetcher, safe)
        except (ProviderError, OSError) as exc:
            logger.warning("子 sitemap 抓取失败 %s: %s", safe, exc)
            return [], None
    root = _parse_xml(text)
    if root is None:
        logger.warning("子 sitemap 解析失败: %s", safe)
        return [], None
    return _extract_urls(root), _evidence_record(safe, text, fetched_at, digest)


def _empty_categories() -> dict[str, list[str]]:
    return {name: [] for name in CATEGORIES}


def _empty_result() -> dict:
    return {
        "total_pages": 0,
        "categories": _empty_categories(),
        "truncated": False,
    }


def _classify_urls(urls: list[str]) -> dict[str, list[str]]:
    categorized = _empty_categories()
    for url in urls:
        categorized[classify_url(url)].append(url)
    return categorized


async def _crawl(fetcher: HttpFetcher, sitemap_url: str, *, max_urls: int) -> dict:
    """抓取根 sitemap（index 则 gather + semaphore(8) 并发子 sitemap）并分类。"""
    text, fetched_at, digest = await _fetch_xml(fetcher, sitemap_url)
    evidence: list[dict] = [_evidence_record(sitemap_url, text, fetched_at, digest)]
    root = _parse_xml(text)
    if root is None:
        raise ProviderError(
            "sitemap_crawler", f"sitemap XML 解析失败: {sitemap_url}", code="parse_error"
        )

    child_locs = _extract_child_locs(root)
    truncated = False
    collected: list[str] = []
    if child_locs:
        if len(child_locs) > max_urls:
            child_locs = child_locs[:max_urls]
            truncated = True
        sem = asyncio.Semaphore(SUB_SITEMAP_CONCURRENCY)
        results = await asyncio.gather(
            *(_fetch_child_sitemap(fetcher, sem, loc) for loc in child_locs)
        )
        for child_urls, child_evidence in results:
            if child_evidence is not None:
                evidence.append(child_evidence)
            collected.extend(child_urls)
    else:
        collected = _extract_urls(root)

    deduped: list[str] = []
    seen: set[str] = set()
    for url in collected:
        if url in seen:
            continue
        seen.add(url)
        deduped.append(url)
    if len(deduped) > max_urls:
        truncated = True
        deduped = deduped[:max_urls]
    return {
        "total_pages": len(deduped),
        "categories": _classify_urls(deduped),
        "truncated": truncated,
        "evidence": evidence,
    }


async def crawl_sitemap(
    sitemap_url: str,
    settings: Any,
    *,
    max_urls: int = MAX_SITEMAP_URLS,
    timeout: float = 10.0,
) -> dict:
    """抓取 sitemap 并按 10 类 URL 分类；失败/解析失败返回 error 结果。

    Args:
        sitemap_url: sitemap XML 或 sitemap index 的完整 URL（http/https，禁止私网/环回）。
        settings: SignalLens Settings（复用 cache_dir / http_cache_ttl_seconds /
            http_min_interval_seconds 配置）。
        max_urls: 收录的页面 URL 总数上限（默认 500）；超出部分丢弃并置 truncated=True。
        timeout: 整个抓取流程的总时限（秒）；因复用 HttpFetcher 的共享客户端，
            此处按整体预算执行而非单请求读超时。

    Returns:
        {"total_pages", "categories", "truncated", "evidence"}；失败时附带 "error" 且
        total_pages=0、categories 全空、truncated=False。
    """
    fetcher = HttpFetcher(
        "sitemap_crawler",
        cache_dir=settings.data_dir / "cache" / "sitemap_crawler",
        cache_ttl=settings.http_cache_ttl_seconds,
        min_interval=settings.http_min_interval_seconds,
        robots_policy=settings.robots_unknown_policy,
    )
    try:
        return await asyncio.wait_for(
            _crawl(fetcher, sitemap_url, max_urls=max_urls), timeout=timeout
        )
    except TimeoutError:
        logger.warning("sitemap 抓取超时（%.1fs）: %s", timeout, sitemap_url)
        return {**_empty_result(), "error": f"sitemap 抓取超时（{timeout}s）: {sitemap_url}"}
    except Exception as exc:  # noqa: BLE001 -- 公开接口契约：任何异常都降级为 error 结果
        logger.warning("sitemap 抓取失败 %s: %s", sitemap_url, exc)
        return {**_empty_result(), "error": str(exc)}
    finally:
        await fetcher.aclose()
