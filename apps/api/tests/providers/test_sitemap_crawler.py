"""Sitemap 抓取与 10 类 URL 分类的离线 fixture 测试（respx，不访问真实网络）。"""
from __future__ import annotations

import asyncio
import hashlib
from datetime import datetime

import httpx
import respx

from signallens.config import Settings
from signallens.providers.sitemap_crawler import classify_url, crawl_sitemap

SITEMAP_NS = "http://www.sitemaps.org/schemas/sitemap/0.9"


def _settings(tmp_path, **kwargs) -> Settings:
    return Settings(http_min_interval_seconds=0, data_dir=tmp_path, **kwargs)


def _urlset(*urls: str) -> str:
    """构造 URL sitemap XML（sitemaps.org 0.9 命名空间）。"""
    entries = "".join(f"<url><loc>{u}</loc></url>" for u in urls)
    return f'<urlset xmlns="{SITEMAP_NS}">{entries}</urlset>'


def _index(*locs: str) -> str:
    """构造 sitemap index XML。"""
    entries = "".join(f"<sitemap><loc>{u}</loc></sitemap>" for u in locs)
    return f'<sitemapindex xmlns="{SITEMAP_NS}">{entries}</sitemapindex>'


def test_classify_url_ten_categories_including_german():
    # 德语模式：/magazin、/impressum、/datenschutz、/dsgvo
    assert classify_url("https://example.com/blog/first") == "blog"
    assert classify_url("https://example.com/magazin/german-post") == "blog"
    assert classify_url("https://example.com/products/p1") == "product"
    assert classify_url("https://example.com/services/consulting") == "service"
    assert classify_url("https://example.com/docs/api") == "docs"
    assert classify_url("https://example.com/whitepapers/w1") == "resource"
    assert classify_url("https://example.com/about-us") == "company"
    assert classify_url("https://example.com/impressum") == "legal"
    assert classify_url("https://example.com/datenschutz") == "legal"
    assert classify_url("https://example.com/dsgvo") == "legal"
    assert classify_url("https://example.com/contact") == "contact"
    assert classify_url("https://example.com/landing/trial") == "landing"
    assert classify_url("https://example.com/misc/random") == "other"


def test_crawl_single_sitemap_categories_and_evidence(tmp_path):
    urls = [
        "https://example.com/blog/first",
        "https://example.com/magazin/german-post",
        "https://example.com/products/p1",
        "https://example.com/services/consult",
        "https://example.com/docs/api",
        "https://example.com/whitepapers/w1",
        "https://example.com/about-us",
        "https://example.com/impressum",
        "https://example.com/contact",
        "https://example.com/landing/trial",
        "https://example.com/misc/random",
    ]
    xml = _urlset(*urls)
    with respx.mock:
        respx.get("https://example.com/sitemap.xml").mock(
            return_value=httpx.Response(200, text=xml)
        )
        result = asyncio.run(
            crawl_sitemap("https://example.com/sitemap.xml", _settings(tmp_path))
        )

    assert result["total_pages"] == 11
    cats = result["categories"]
    assert set(cats) == {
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
    }
    assert cats["blog"] == [urls[0], urls[1]]
    assert cats["product"] == [urls[2]]
    assert cats["service"] == [urls[3]]
    assert cats["docs"] == [urls[4]]
    assert cats["resource"] == [urls[5]]
    assert cats["company"] == [urls[6]]
    assert cats["legal"] == [urls[7]]
    assert cats["contact"] == [urls[8]]
    assert cats["landing"] == [urls[9]]
    assert cats["other"] == [urls[10]]
    assert result["truncated"] is False

    # 证据友好：source_url / fetched_at(UTC) / content_hash / raw_excerpt
    evidence = result["evidence"]
    assert len(evidence) == 1
    rec = evidence[0]
    assert rec["source_url"] == "https://example.com/sitemap.xml"
    assert rec["content_hash"] == hashlib.sha256(xml.encode("utf-8")).hexdigest()
    assert rec["raw_excerpt"] == xml[:500]
    fetched_at = datetime.fromisoformat(rec["fetched_at"])
    assert fetched_at.utcoffset() is not None
    assert fetched_at.utcoffset().total_seconds() == 0


def test_sitemap_index_gathers_children(tmp_path):
    index = _index(
        "https://example.com/sitemap-a.xml", "https://example.com/sitemap-b.xml"
    )
    with respx.mock:
        respx.get("https://example.com/sitemap.xml").mock(
            return_value=httpx.Response(200, text=index)
        )
        respx.get("https://example.com/sitemap-a.xml").mock(
            return_value=httpx.Response(
                200, text=_urlset("https://example.com/blog/a1", "https://example.com/blog/a2")
            )
        )
        respx.get("https://example.com/sitemap-b.xml").mock(
            return_value=httpx.Response(
                200, text=_urlset("https://example.com/product/b1")
            )
        )
        result = asyncio.run(
            crawl_sitemap("https://example.com/sitemap.xml", _settings(tmp_path))
        )

    assert result["total_pages"] == 3
    assert result["categories"]["blog"] == [
        "https://example.com/blog/a1",
        "https://example.com/blog/a2",
    ]
    assert result["categories"]["product"] == ["https://example.com/product/b1"]
    assert result["truncated"] is False
    assert len(result["evidence"]) == 3  # 根 index + 2 个子 sitemap


def test_sitemap_index_semaphore_caps_concurrency(tmp_path):
    children = [f"https://example.com/sub-{i}.xml" for i in range(20)]
    index = _index(*children)
    state = {"active": 0, "peak": 0}

    async def slow(request):
        state["active"] += 1
        state["peak"] = max(state["peak"], state["active"])
        try:
            await asyncio.sleep(0.05)
        finally:
            state["active"] -= 1
        return httpx.Response(
            200, text=_urlset(f"https://example.com/page-{request.url.path}")
        )

    with respx.mock:
        respx.get("https://example.com/sitemap.xml").mock(
            return_value=httpx.Response(200, text=index)
        )
        respx.get(url__regex=r"https://example.com/sub-\d+\.xml").mock(side_effect=slow)
        result = asyncio.run(
            crawl_sitemap("https://example.com/sitemap.xml", _settings(tmp_path))
        )

    assert state["peak"] <= 8  # 子 sitemap 并发上限 semaphore(8)
    assert result["total_pages"] == 20


def test_index_children_capped_by_max_urls(tmp_path):
    children = [f"https://example.com/sub-{i}.xml" for i in range(6)]
    index = _index(*children)

    def child_xml(request):
        return httpx.Response(
            200, text=_urlset(f"https://example.com/blog{request.url.path}")
        )

    with respx.mock:
        respx.get("https://example.com/sitemap.xml").mock(
            return_value=httpx.Response(200, text=index)
        )
        child_route = respx.get(
            url__regex=r"https://example.com/sub-\d+\.xml"
        ).mock(side_effect=child_xml)
        result = asyncio.run(
            crawl_sitemap("https://example.com/sitemap.xml", _settings(tmp_path), max_urls=2)
        )

    assert child_route.call_count == 2  # 子 sitemap 数量也受 max_urls 约束
    assert result["total_pages"] == 2
    assert result["truncated"] is True
    assert result["categories"]["blog"] == [
        "https://example.com/blog/sub-0.xml",
        "https://example.com/blog/sub-1.xml",
    ]


def test_max_urls_truncates(tmp_path):
    xml = _urlset(*[f"https://example.com/blog/p{i}" for i in range(5)])
    with respx.mock:
        respx.get("https://example.com/sitemap.xml").mock(
            return_value=httpx.Response(200, text=xml)
        )
        result = asyncio.run(
            crawl_sitemap("https://example.com/sitemap.xml", _settings(tmp_path), max_urls=2)
        )

    assert result["total_pages"] == 2
    assert result["truncated"] is True
    assert result["categories"]["blog"] == [
        "https://example.com/blog/p0",
        "https://example.com/blog/p1",
    ]


def test_parse_failure_returns_error_shape(tmp_path):
    with respx.mock:
        respx.get("https://example.com/sitemap.xml").mock(
            return_value=httpx.Response(200, text="this is not xml at all <")
        )
        result = asyncio.run(
            crawl_sitemap("https://example.com/sitemap.xml", _settings(tmp_path))
        )

    assert result["total_pages"] == 0
    assert result["truncated"] is False
    assert isinstance(result.get("error"), str)
    assert all(cats == [] for cats in result["categories"].values())
    assert set(result["categories"]) == {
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
    }


def test_http_error_returns_error_shape(tmp_path):
    with respx.mock:
        respx.get("https://example.com/sitemap.xml").mock(return_value=httpx.Response(404))
        result = asyncio.run(
            crawl_sitemap("https://example.com/sitemap.xml", _settings(tmp_path))
        )

    assert result["total_pages"] == 0
    assert "404" in result["error"]
    assert result["truncated"] is False


def test_dangerous_protocol_and_private_urls_dropped(tmp_path):
    xml = _urlset(
        "javascript:alert(1)",
        "ftp://example.com/file",
        "http://10.0.0.5/internal",
        "https://example.com/blog/ok",
    )
    with respx.mock:
        respx.get("https://example.com/sitemap.xml").mock(
            return_value=httpx.Response(200, text=xml)
        )
        result = asyncio.run(
            crawl_sitemap("https://example.com/sitemap.xml", _settings(tmp_path))
        )

    assert result["total_pages"] == 1
    assert result["categories"]["blog"] == ["https://example.com/blog/ok"]


def test_xml_declaration_is_tolerated(tmp_path):
    xml = '<?xml version="1.0" encoding="ISO-8859-1"?>' + _urlset("https://example.com/blog/a")
    with respx.mock:
        respx.get("https://example.com/sitemap.xml").mock(
            return_value=httpx.Response(200, text=xml)
        )
        result = asyncio.run(
            crawl_sitemap("https://example.com/sitemap.xml", _settings(tmp_path))
        )

    assert result["total_pages"] == 1
    assert result["categories"]["blog"] == ["https://example.com/blog/a"]


def test_dtd_declaration_without_entities_still_parses(tmp_path):
    xml = "<!DOCTYPE urlset>" + _urlset("https://example.com/blog/a")
    with respx.mock:
        respx.get("https://example.com/sitemap.xml").mock(
            return_value=httpx.Response(200, text=xml)
        )
        result = asyncio.run(
            crawl_sitemap("https://example.com/sitemap.xml", _settings(tmp_path))
        )

    assert result["total_pages"] == 1
    assert result["categories"]["blog"] == ["https://example.com/blog/a"]


def test_dtd_entity_expansion_fails_closed(tmp_path):
    # 十亿笑攻击：DOCTYPE 内声明实体并引用——必须整体解析失败而非展开
    doctype = '<!DOCTYPE urlset [<!ENTITY lol "lol"><!ENTITY lol2 "&lol;&lol;&lol;&lol;">]>'
    xml = doctype + _urlset("&lol2;", "https://example.com/blog/a")
    with respx.mock:
        respx.get("https://example.com/sitemap.xml").mock(
            return_value=httpx.Response(200, text=xml)
        )
        result = asyncio.run(
            crawl_sitemap("https://example.com/sitemap.xml", _settings(tmp_path))
        )

    assert result["total_pages"] == 0
    assert isinstance(result.get("error"), str)


def test_index_child_private_loc_never_requested(tmp_path):
    index = _index("http://127.0.0.1/child.xml", "https://example.com/sub.xml")
    with respx.mock:
        respx.get("https://example.com/sitemap.xml").mock(
            return_value=httpx.Response(200, text=index)
        )
        private_route = respx.get("http://127.0.0.1/child.xml").mock(
            return_value=httpx.Response(200, text=_urlset("https://example.com/blog/leak")),
        )
        respx.get("https://example.com/sub.xml").mock(
            return_value=httpx.Response(200, text=_urlset("https://example.com/blog/ok")),
        )
        result = asyncio.run(
            crawl_sitemap("https://example.com/sitemap.xml", _settings(tmp_path))
        )

    assert private_route.call_count == 0  # 私网子 sitemap 必须在校验层被拒绝
    assert result["total_pages"] == 1
    assert result["categories"]["blog"] == ["https://example.com/blog/ok"]


def test_child_fetch_failure_skipped_without_error(tmp_path):
    index = _index("https://example.com/broken.xml", "https://example.com/ok.xml")
    with respx.mock:
        respx.get("https://example.com/sitemap.xml").mock(
            return_value=httpx.Response(200, text=index)
        )
        respx.get("https://example.com/broken.xml").mock(return_value=httpx.Response(404))
        respx.get("https://example.com/ok.xml").mock(
            return_value=httpx.Response(200, text=_urlset("https://example.com/blog/ok")),
        )
        result = asyncio.run(
            crawl_sitemap("https://example.com/sitemap.xml", _settings(tmp_path))
        )

    assert result["total_pages"] == 1
    assert "error" not in result  # 根 index 解析成功，子 sitemap 失败仅跳过
    assert len(result["evidence"]) == 2  # 根 + 成功的子 sitemap


def test_timeout_returns_error_shape(tmp_path):
    async def slow(request):
        await asyncio.sleep(0.5)
        return httpx.Response(200, text=_urlset("https://example.com/blog/a"))

    with respx.mock:
        respx.get("https://example.com/sitemap.xml").mock(side_effect=slow)
        result = asyncio.run(
            crawl_sitemap("https://example.com/sitemap.xml", _settings(tmp_path), timeout=0.05)
        )

    assert result["total_pages"] == 0
    assert result["truncated"] is False
    assert "超时" in result["error"]
