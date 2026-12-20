# Ported from opengtm (MIT License, Copyright (c) 2026 Federico De Ponte), adapted for SignalLens
# 模板与决策树移植自 opengtm message.py；本模块为 Apache-2.0，仅受 opengtm MIT 声明约束。
"""话术草稿引擎：仅生成文本，绝不发送。

pattern 决策树（源自 opengtm message.py，简化到 A/C/E 并适配 SignalLens）：
  A - 具体技术发现（meta/title/broken/language/social/schema）
  C - 博客/内容未被收录（content_indexing）
  E - AI 可见性角度（无审计数据或全部正面发现时兜底）

核心安全（SignalLens 不变量）：
  - draft_for_contact 先做 suppression 全链路过滤：公司域名（Suppression 存 canonical
    domain）或联系人任一 email/phone 的 suppression_key 哈希命中 Suppression 表则拒绝生成；
  - finding 由调用方以已校验 dict 传入（type/severity/detail/evidence/evidence_id），本模块
    仍防御性复核：evidence_id 必须解析到真实 Evidence 行，evidence 文本必须仍能在其
    raw_excerpt 中找到（signallens.llm.check_citation），至少 1 条有效才生成；
  - 本模块只返回文本，不含任何发送/网络/外联通道。
"""
from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from signallens.contacts import suppression_key
from signallens.llm import check_citation
from signallens.models import (
    Company,
    CompanyIndustry,
    Contact,
    ContactPoint,
    Evidence,
    IndustryCode,
    Suppression,
)


@dataclass
class DraftSet:
    """一套话术草稿（zh/en），字段均为纯文本；调用方负责展示，本模块不发送。"""

    connection_note: str
    first_dm: str
    followup_1: str
    followup_2: str
    followup_3: str
    pattern: str
    pattern_reason: str


@dataclass
class AuditFinding:
    """审计 finding（字段名与 signallens.llm.validate_audit_findings 契约一致）。"""

    type: str
    severity: str
    detail: str
    evidence: str
    evidence_id: int


# ---------------------------------------------------------------------------
# 模板（zh / en；en 改写自 opengtm message.py，MIT）
# ---------------------------------------------------------------------------

_STRINGS: dict[str, dict[str, Any]] = {
    "zh": {
        "connection_micro": {
            "no_meta": "我注意到 {domain} 没有 meta description。",
            "meta_issue": "看了下 {domain}，meta description 有几个可以快速优化的点。",
            "content": "你们 {domain} 上的博客内容还有没被挖掘的搜索潜力。",
            "generic": "看了下 {domain}，注意到几个小问题。",
        },
        "connection_variants": {
            "micro": [
                "{micro} 正在研究 {industry_nom} 的 AI 可见性，认识一下？",
                "关注 {industry_nom} 与 AI 搜索表现。{micro} 认识一下？",
                "{micro} 方便的话我可以把发现发你。加个好友？",
            ],
            "no_micro": [
                "在研究 {industry_nom} 在 AI 搜索（ChatGPT、Perplexity）里的排名情况，手里有 {domain} 的数据。认识一下？",
                "正在对比 {industry_nom} 在 AI 搜索引擎中的表现，{company} 在我的清单里。认识一下？",
                "调研 {region} {industry_nom} 的 AI 可见性，刚跑完 {domain} 的结果。认识一下？",
            ],
        },
        "pat_e": "{addr}我测了一下 {domain} 在 ChatGPT、Perplexity 里能不能被搜到，{region} 大多数 {industry_nom} 同行都还没被 AI 搜索收录。我把 {company} 的结果整理好了，发你参考？",
        "blog_pat_c": "{addr}注意到你们 {domain} 上的博客内容搜索引擎收录得不太好。内容都在，但搜索时出不来，通常是 1-2 个技术设置的问题。在关注这块吗？",
        "meta_missing": "{addr}注意到 {domain} 没有 meta description，Google 会从页面里随便截一段当搜索结果摘要。5 分钟就能补上。{extra}",
        "meta_short": "{addr}{domain} 的 meta description 偏短{char_info}，写到 120-160 字符能明显提升搜索结果点击率。{extra}",
        "meta_long": "{addr}{domain} 的 meta description 在搜索结果里会被截断，核心信息传达不完整。{extra}",
        "title_generic": "{addr}{domain} 的 title 标签写的是「{title_preview}」，换一个更具体的标题能提升相关搜索的排名。{extra}",
        "title_long": "{addr}{domain} 的 title 标签有 {title_len} 个字符，Google 只展示前 60 个，关键信息会被截断。{extra}",
        "title_stuffed": "{addr}{domain} 的 title 标签是「{title_preview}」，现在 Google 更偏好清晰聚焦的标题，而不是关键词堆砌。{extra}",
        "broken_placeholder": "{addr}{domain} 上有占位文本还留在页面里，访客和搜索引擎都会注意到。很快能修掉。{extra}",
        "broken_links": '{addr}注意到 {domain} 上有些链接是空的（href="#"），修一下能改善用户体验。{extra}',
        "broken_generic": "{addr}{domain} 上有几处损坏的元素，访客可能已经注意到了。通常很快能修好。{extra}",
        "language_mismatch": "{addr}注意到 {domain} 部分内容语言不统一，搜索引擎没法给站点一个明确的语言标签。很快能统一。{extra}",
        "social_links": "{addr}{domain} 上没有链接指向 {company} 的社交媒体主页，访客和搜索引擎都会少一层信任信号。{extra}",
        "schema": "{addr}{domain} 还没有使用 schema 结构化数据，加上之后可以在 Google 展示富摘要（评分、价格、FAQ）。{extra}",
        "generic_findings": "{addr}我看了下 {domain}，发现 {n_str} 可以提升 AI 可见性的改进点。想发你一份明细？",
        "extra_one": "这是有意为之，还是疏忽了？",
        "extra_multi": "在关注这块吗？",
        "fu1_base": "又看了一遍 {domain}。{bestfix}。{rest}可以发你一份总览。",
        "fu2_base": "一个小数据点：{region} 20+ 家 {industry_nom} 里，约六成和 {domain} 有同样的问题，行业普遍现象。想知道你们处在什么位置吗？",
        "fu3_base": "关于 {domain} 的最后一条消息。如果现在不是合适的时机，完全没关系，结论先留在我们这边，随时可以再聊。",
        "fu1_no_findings": "做了个对比：{domain} 和 {region} 其他 {industry_nom} 在 AI 搜索里的可见性。可以把结果发你吗？",
        "fu2_no_findings": "一个小数据点：{region} 只有约两成的 {industry_nom} 会被 AI 搜索引擎推荐。我这里有 {company} 的数据，可以分享。",
        "fu1_clean": "又看了一遍 {domain}：技术层面比较干净，但在 ChatGPT 和 Perplexity 里还是不容易被找到。这种情况比想象中常见。想给你看看原因吗？",
        "fu2_clean": "一个小数据点：连 {domain} 这样技术干净的站点也常常在 AI 搜索里不可见。我整理了同行业的对比数据，可以分享。",
        "bestfix": {
            "meta_description_missing": "meta description 完全缺失，5 分钟可以补上",
            "meta_description": "优化 meta description 能直接提升 Google 点击率",
            "title_tag": "调整 title 标签是提升搜索排名最快的杠杆",
            "content_indexing": "博客内容没有被收录，通常是 1-2 个技术设置的问题",
            "social_links": "在网站上加上社交媒体链接能建立信任信号",
            "broken_element": "首页的坏元素很快就能修好",
            "schema": "缺少 schema 结构化数据，富摘要能让你们在搜索结果里更突出",
            "language_mismatch": "语言不统一会干扰搜索引擎，很快能统一",
            "default": "有一个马上能落地的快赢项",
        },
    },
    "en": {
        "connection_micro": {
            "no_meta": "I noticed {domain} does not have a meta description.",
            "meta_issue": "I checked {domain} and noticed some quick wins on the meta description.",
            "content": "Your blog on {domain} has untapped search potential.",
            "generic": "I had a look at {domain} and noticed a few things.",
        },
        "connection_variants": {
            "micro": [
                "{micro} Exploring {industry_nom} in {region}. Connect?",
                "Exploring {industry_nom} and AI visibility. {micro} Connect?",
                "{micro} Happy to share. Connect?",
            ],
            "no_micro": [
                "Looking at how {industry_nom} rank in AI search (ChatGPT, Perplexity). Have data on {domain}. Connect?",
                "Comparing {industry_nom} in AI search engines. {company} is on my list. Connect?",
                "Researching AI visibility of {industry_nom} in {region}. Have results for {domain}. Connect?",
            ],
        },
        "pat_e": "{addr}I tested whether {domain} shows up in ChatGPT and Perplexity. Most {industry_nom} in {region} do not yet. I have the results for {company}. Relevant?",
        "blog_pat_c": "{addr}I noticed your blog on {domain} is not being picked up well by search engines. The content is there, but it is not surfacing in searches. Usually 1-2 technical fixes. On your radar?",
        "meta_missing": "{addr}I noticed {domain} has no meta description. Google shows random text snippets in search results instead. Quick win, 5 minutes of work. {extra}",
        "meta_short": "{addr}the meta description on {domain} is quite short{char_info}. With 120-160 characters you would get significantly more clicks from search results. {extra}",
        "meta_long": "{addr}the meta description on {domain} gets cut off in search results. Your core message does not come through fully. {extra}",
        "title_generic": '{addr}the title tag on {domain} says "{title_preview}". A more specific title would improve rankings for relevant searches. {extra}',
        "title_long": "{addr}the title tag on {domain} is {title_len} characters, but Google only shows 60. Your main message gets cut off. {extra}",
        "title_stuffed": '{addr}the title tag on {domain} says "{title_preview}". Google prefers clear, focused titles over keyword lists today. {extra}',
        "broken_placeholder": "{addr}there is placeholder text visible on {domain} that probably should not be there. Search engines and visitors notice this. Quick fix. {extra}",
        "broken_links": '{addr}I noticed some links on {domain} go nowhere (href="#"). Quick fix that improves user experience. {extra}',
        "broken_generic": "{addr}there are a few broken elements on {domain} that visitors might notice. Usually quick fixes. {extra}",
        "language_mismatch": "{addr}I noticed parts of {domain} are in one language while the rest is in another. Search engines cannot assign a clear language to the site. Quick fix. {extra}",
        "social_links": "{addr}there are no links to the social media profiles of {company} on {domain}. Visitors and search engines miss trust signals. {extra}",
        "schema": "{addr}{domain} does not use schema markup yet. With it you could stand out in Google with rich snippets (ratings, prices, FAQ). {extra}",
        "generic_findings": "{addr}I had a look at {domain} and found {n_str} that could improve your visibility. Can I send you the details?",
        "extra_one": "Intentional, or an oversight?",
        "extra_multi": "On your radar?",
        "fu1_base": "Had another look at {domain}. {bestfix}. {rest} Happy to share the overview.",
        "fu2_base": "Quick data point: of 20+ {industry_nom} in {region}, about 60% have the same issues as {domain}. Seems industry-typical. Want to know where you stand?",
        "fu3_base": "Last message on {domain}. If this is not the right time, no problem. The findings stay with us if that changes.",
        "fu1_no_findings": "Made a comparison: AI visibility of {domain} vs other {industry_nom} in {region}. Can I send you the results?",
        "fu2_no_findings": "Quick stat: only about 20% of {industry_nom} in {region} get recommended by AI search engines. I have the data for {company}, happy to share.",
        "fu1_clean": "Had another look at {domain}: technically clean, but not visible in ChatGPT and Perplexity. More common than you might think. Can I show you why?",
        "fu2_clean": "Quick stat: even technically clean sites like {domain} are often invisible to AI search engines. I have the comparison with other {industry_nom} in {region}, happy to share.",
        "bestfix": {
            "meta_description_missing": "meta description is missing entirely, can be added in 5 minutes",
            "meta_description": "optimizing the meta description directly improves click-through from Google",
            "title_tag": "adjusting the title tag is the fastest lever for better search rankings",
            "content_indexing": "blog content is not being indexed, usually 1-2 technical settings",
            "social_links": "adding social media links builds trust signals on the website",
            "broken_element": "a broken element on the homepage can be fixed quickly",
            "schema": "schema markup is missing, rich snippets would help you stand out in search",
            "language_mismatch": "language inconsistency confuses search engines, quick to unify",
            "default": "a quick win can be implemented right away",
        },
    },
}


# 正式行业（Finance/Accounting/Legal/Consulting/Medical/Real Estate）：姓氏称呼
FORMAL_INDUSTRY_KEYWORDS = (
    "金融", "财务", "银行", "保险", "证券", "基金", "投资", "会计", "审计",
    "法律", "律师", "律所", "咨询", "顾问", "医疗", "医院", "诊所", "健康",
    "房地产", "不动产", "房产",
    "finance", "financial", "banking", "insurance", "securities", "investment",
    "accounting", "audit", "legal", "law", "attorney", "consulting", "advisory",
    "medical", "clinic", "hospital", "healthcare", "real estate", "property",
)

FEMALE_MARKERS = (
    "女士", "小姐", "夫人", "ms.", "mrs.", "miss",
    "woman", "women", "female", "lady",
)

# 好消息过滤（不用作钩子）：opengtm positive_words + 中文保守扩展（负向排除“不/太”）
POSITIVE_WORDS = (
    "present", "optimally", "well within", "well-optimized", "well optimized",
    "active and", "actively provided", "no immediately visible",
    "strong foundational", "clear call-to-action", "gut aufgestellt",
    "已优化", "设置正确", "表现良好", "无可见问题", "已提供", "符合最佳实践",
)

_ZH_POSITIVE_RES = [
    re.compile(r"(?<!不)(?<!太)正常"),
    re.compile(r"(?<!不)(?<!太)良好"),
    re.compile(r"(?<!不)(?<!太)完善"),
    re.compile(r"(?<!不)(?<!太)达标"),
    re.compile(r"(?<!不)(?<!太)优秀"),
]

SEVERITY_ORDER = {
    "critical": 0, "error": 0, "high": 0,
    "warning": 1, "medium": 1,
    "notice": 2, "low": 2,
    "pass": 3,
}

_COUNTRY_ZH = {
    "CN": "国内", "US": "美国", "DE": "德国", "GB": "英国",
    "FR": "法国", "JP": "日本", "SG": "新加坡", "KR": "韩国",
}


def _hash_variant(key: str, domain: str, n: int) -> int:
    """确定性变体选择：md5(domain) 相同则永远得到相同变体（源自 opengtm）。"""
    return int(hashlib.md5((key + domain).encode()).hexdigest(), 16) % n


def _surname(name: str, language: str) -> str:
    """姓氏提取：中文取姓名首字（保守），拉丁名取最后一个词。"""
    name = " ".join(name.strip().split())
    if not name:
        return ""
    if language == "zh" and any("\u4e00" <= ch <= "\u9fff" for ch in name):
        first = re.split(r"[\s·]+", name)[0]
        return first[0] if first else ""
    parts = name.split()
    return parts[-1] if parts else ""


def _is_female(contact_name: str, contact_title: str) -> bool:
    text = f"{contact_title or ''} {contact_name or ''}".lower()
    return any(marker in text for marker in FEMALE_MARKERS)


def _address(contact_name: str, contact_title: str, *, formal: bool, language: str) -> str:
    """称呼：正式行业→姓氏称呼（zh：姓+总/女士 保守策略；en：Mr./Ms.+姓）。"""
    name = " ".join((contact_name or "").strip().split())
    if not name:
        return ""
    surname = _surname(name, language)
    female = _is_female(name, contact_title or "")
    if language == "zh":
        if formal:
            return f"{surname}女士，" if female else f"{surname}总，"
        return f"{surname}女士，" if female else f"{surname}先生，"
    if formal:
        return f"Ms. {surname}, " if female else f"Mr. {surname}, "
    first = name.split()[0]
    return f"Hi {first}, "


def _is_formal_industry(industry: str, contact_title: str) -> bool:
    text = f"{industry or ''} {contact_title or ''}".lower()
    return any(keyword in text for keyword in FORMAL_INDUSTRY_KEYWORDS)


def _is_positive(detail: str) -> bool:
    """好消息识别：命中 positive 词或中文正向词（排除“不正常”等否定式）→ 不作为钩子。"""
    text = (detail or "").lower()
    if any(word in text for word in POSITIVE_WORDS):
        return True
    return any(pattern.search(detail or "") for pattern in _ZH_POSITIVE_RES)


def _pattern_for(ftype: str) -> tuple[str, str]:
    """决策树：content_indexing→C；meta/title/broken/language/social/schema→A；兜底 A。"""
    t = ftype.strip().lower()
    if "content_indexing" in t or "indexing" in t:
        return "C", "Blog/content not indexed"
    if "meta" in t:
        return "A", "Meta description issue"
    if "title" in t:
        return "A", "Title tag issue"
    if "broken" in t or "placeholder" in t:
        return "A", "Broken elements"
    if "language" in t:
        return "A", "Language mismatch"
    if "social" in t or "sameas" in t:
        return "A", "Missing social links"
    if "schema" in t or "structured" in t or "jsonld" in t or "faq" in t:
        return "A", "Missing schema markup"
    return "A", "Multiple technical issues"


def _region_name(country: str, language: str) -> str:
    if language == "zh":
        return _COUNTRY_ZH.get((country or "").upper()) or country or "所在地区"
    return country or "the region"


def _rest_text(extra_count: int, language: str) -> str:
    if extra_count <= 0:
        return ""
    if language == "zh":
        return "另外还有 1 处。" if extra_count == 1 else f"另外还有 {extra_count} 处。"
    return "Plus 1 more." if extra_count == 1 else f"Plus {extra_count} more."


def _n_str(count: int, language: str) -> str:
    return f"{count} 处" if language == "zh" else f"{count} thing{'s' if count > 1 else ''}"


def _best_of(findings: list[AuditFinding]) -> AuditFinding:
    return min(findings, key=lambda f: SEVERITY_ORDER.get(f.severity.strip().lower(), 2))


def _connection_note(s, findings, *, domain, company, industry_nom, region) -> str:
    micro = ""
    if findings:
        best = _best_of(findings)
        t = best.type.lower()
        detail = (best.detail or "").lower()
        if "meta" in t and ("missing" in detail or "缺失" in detail):
            micro = s["connection_micro"]["no_meta"].format(domain=domain)
        elif "meta" in t:
            micro = s["connection_micro"]["meta_issue"].format(domain=domain)
        elif "content" in t or "indexing" in t:
            micro = s["connection_micro"]["content"].format(domain=domain)
        else:
            micro = s["connection_micro"]["generic"].format(domain=domain)
    if micro:
        variants = s["connection_variants"]["micro"]
        return variants[_hash_variant("sd1", domain, len(variants))].format(
            micro=micro, industry_nom=industry_nom, region=region
        )
    variants = s["connection_variants"]["no_micro"]
    return variants[_hash_variant("sd1", domain, len(variants))].format(
        industry_nom=industry_nom, region=region, domain=domain, company=company
    )


def _build_first_dm(s, best, *, addr, domain, company, language, extra, problem_count) -> tuple[str, str]:
    """按 best finding 类型选择 pattern A 文案；返回 (first_dm, bestfix_key)。"""
    t = best.type.lower()
    detail = best.detail or ""
    evidence_text = best.evidence or ""
    if "meta" in t:
        detail_l = detail.lower()
        if "missing" in detail_l or "缺失" in detail:
            return (
                s["meta_missing"].format(addr=addr, domain=domain, extra=extra),
                "meta_description_missing",
            )
        if "short" in detail_l or "过短" in detail:
            match = re.search(r"(\d+)\s*(?:characters|chars|字符)", detail_l)
            char_info = f"（{match.group(1)} 字符）" if match else ""
            if language == "en":
                char_info = f" ({match.group(1)} chars)" if match else ""
            return s["meta_short"].format(
                addr=addr, domain=domain, char_info=char_info, extra=extra
            ), "meta_description"
        return s["meta_long"].format(addr=addr, domain=domain, extra=extra), "meta_description"
    if "title" in t:
        preview = (evidence_text or detail)[:50]
        detail_l = detail.lower()
        if "long" in detail_l or "过长" in detail:
            match = re.search(r"(\d+)\s*(?:characters|chars|字符)", detail_l)
            title_len = match.group(1) if match else str(len(preview))
            return s["title_long"].format(
                addr=addr, domain=domain, title_len=title_len, extra=extra
            ), "title_tag"
        if "stuff" in detail_l or "堆砌" in detail:
            return s["title_stuffed"].format(
                addr=addr, domain=domain, title_preview=preview, extra=extra
            ), "title_tag"
        return s["title_generic"].format(
            addr=addr, domain=domain, title_preview=preview, extra=extra
        ), "title_tag"
    if "broken" in t or "placeholder" in t:
        detail_l = detail.lower()
        if "placeholder" in detail_l or "占位" in detail:
            return s["broken_placeholder"].format(addr=addr, domain=domain, extra=extra), "broken_element"
        if "#" in evidence_text or "anchor" in detail_l or "锚" in detail or "href" in detail_l:
            return s["broken_links"].format(addr=addr, domain=domain, extra=extra), "broken_element"
        return s["broken_generic"].format(addr=addr, domain=domain, extra=extra), "broken_element"
    if "language" in t:
        return s["language_mismatch"].format(addr=addr, domain=domain, extra=extra), "language_mismatch"
    if "social" in t or "sameas" in t:
        return s["social_links"].format(
            addr=addr, domain=domain, company=company, extra=extra
        ), "social_links"
    if "schema" in t or "structured" in t or "jsonld" in t or "faq" in t:
        return s["schema"].format(addr=addr, domain=domain, extra=extra), "schema"
    return s["generic_findings"].format(
        addr=addr, domain=domain, n_str=_n_str(problem_count, language)
    ), "default"


def _build_draft_set(
    *, domain, company, contact_name, contact_title, industry, region, findings, language
) -> DraftSet:
    """纯文本生成：decision tree + md5 变体 + 称呼规则；无任何 IO。"""
    lang = language if language in _STRINGS else "zh"
    s = _STRINGS[lang]
    domain = domain.removeprefix("www.")
    formal = _is_formal_industry(industry, contact_title or "")
    addr = _address(contact_name, contact_title or "", formal=formal, language=lang)
    industry_nom = industry or ("同行业公司" if lang == "zh" else "companies")
    reg = _region_name(region, lang)
    fu3 = s["fu3_base"].format(domain=domain)
    pat_e = s["pat_e"].format(
        addr=addr, domain=domain, industry_nom=industry_nom, region=reg, company=company
    )
    cn = _connection_note(
        s, findings, domain=domain, company=company, industry_nom=industry_nom, region=reg
    )
    if not findings:
        return DraftSet(
            connection_note=cn, first_dm=pat_e,
            followup_1=s["fu1_no_findings"].format(
                domain=domain, industry_nom=industry_nom, region=reg, company=company
            ),
            followup_2=s["fu2_no_findings"].format(
                domain=domain, industry_nom=industry_nom, region=reg, company=company
            ),
            followup_3=fu3, pattern="E", pattern_reason="No audit data, AI visibility angle",
        )
    problem = [f for f in findings if not _is_positive(f.detail)]
    if not problem:
        return DraftSet(
            connection_note=cn, first_dm=pat_e,
            followup_1=s["fu1_clean"].format(
                domain=domain, industry_nom=industry_nom, region=reg
            ),
            followup_2=s["fu2_clean"].format(
                domain=domain, industry_nom=industry_nom, region=reg
            ),
            followup_3=fu3, pattern="E", pattern_reason="All findings are positive",
        )
    problem.sort(key=lambda f: SEVERITY_ORDER.get(f.severity.strip().lower(), 2))
    best = problem[0]
    pattern, reason = _pattern_for(best.type)
    extra_count = len(problem) - 1
    extra = s["extra_one"] if extra_count <= 0 else s["extra_multi"]
    if pattern == "C":
        first_dm = s["blog_pat_c"].format(addr=addr, domain=domain)
        bestfix_key = "content_indexing"
    else:
        first_dm, bestfix_key = _build_first_dm(
            s, best, addr=addr, domain=domain, company=company, language=lang,
            extra=extra, problem_count=len(problem),
        )
    bestfix = s["bestfix"].get(bestfix_key, s["bestfix"]["default"])
    fu1 = s["fu1_base"].format(
        domain=domain, bestfix=bestfix, rest=_rest_text(extra_count, lang)
    ).strip()
    fu2 = s["fu2_base"].format(domain=domain, industry_nom=industry_nom, region=reg)
    return DraftSet(
        connection_note=cn, first_dm=first_dm, followup_1=fu1, followup_2=fu2,
        followup_3=fu3, pattern=pattern, pattern_reason=reason,
    )


def _industry_name(session: Session, company: Company) -> str:
    """公司行业显示名（仅读取已入库标准码的 IndustryCode 名称，不猜测）。"""
    rows = session.scalars(
        select(CompanyIndustry)
        .where(CompanyIndustry.company_id == company.id)
        .order_by(CompanyIndustry.is_primary.desc())
    ).all()
    for row in rows:
        code = session.scalar(
            select(IndustryCode).where(
                IndustryCode.scheme == row.scheme, IndustryCode.code == row.code,
            )
        )
        if code is not None and (code.name_zh or code.name_en):
            return code.name_zh or code.name_en
    return ""


def _finding_from_dict(finding: dict[str, Any]) -> AuditFinding | None:
    """从已校验的 finding dict 还原（字段名与 validate_audit_findings 契约一致）。

    容忍别名 type/check、detail/message、evidence/quote；type 缺失或 evidence 为空 →
    None（防御性复核在 draft_for_contact 中完成）。
    """
    ftype = str(finding.get("type") or finding.get("check") or "").strip()
    if not ftype:
        return None
    evidence_text = str(finding.get("evidence") or finding.get("quote") or "").strip()
    if not evidence_text:
        return None
    return AuditFinding(
        type=ftype,
        severity=str(finding.get("severity") or "medium"),
        detail=str(finding.get("detail") or finding.get("message") or ""),
        evidence=evidence_text,
        evidence_id=int(finding.get("evidence_id") or 0),
    )


def draft_for_contact(
    session: Session,
    settings: Any,
    *,
    contact: Contact,
    findings: list[dict[str, Any]],
    language: str = "zh",
) -> DraftSet | None:
    """为联系人生成话术草稿（只返回文本，绝不发送）。

    1) suppression 全链路：公司域名（canonical domain）或联系人任一 email/phone 的
       suppression_key 哈希命中 Suppression 表 → None；
    2) findings 防御性复核：调用方传入已校验 finding dict，本模块逐条确认其 evidence_id
       解析到真实 Evidence 行，且 evidence 文本仍能在该行 raw_excerpt 中找到
       （check_citation）；至少 1 条有效才生成，否则 None；
    3) 本函数不调用任何发送/网络通道（settings 仅用于接口对齐，不产生外联）。
    """
    if not findings:
        return None
    company = session.get(Company, contact.company_id)
    if company is None:
        return None
    # 1) suppression：域名（canonical domain）+ 联系人 email/phone 哈希键
    if company.canonical_domain and session.scalar(
        select(Suppression).where(
            Suppression.type == "domain", Suppression.value == company.canonical_domain,
        )
    ) is not None:
        return None
    suppressed_email = {row.value for row in session.scalars(
        select(Suppression).where(Suppression.type == "email")
    ).all()}
    suppressed_phone = {row.value for row in session.scalars(
        select(Suppression).where(Suppression.type == "phone")
    ).all()}
    points = session.scalars(
        select(ContactPoint).where(ContactPoint.contact_id == contact.id)
    ).all()
    for point in points:
        if point.kind not in ("email", "phone"):
            continue
        key = suppression_key(point.kind, point.value)
        if point.kind == "email" and key in suppressed_email:
            return None
        if point.kind == "phone" and key in suppressed_phone:
            return None
    # 2) findings 存在性 + 引文复核（evidence 文本必须仍在 raw_excerpt 中）
    evidence_by_id: dict[int, Any] = {}
    valid_findings: list[AuditFinding] = []
    for raw in findings:
        if not isinstance(raw, dict):
            continue
        finding = _finding_from_dict(raw)
        if finding is None or finding.evidence_id <= 0:
            continue
        evidence = session.get(Evidence, finding.evidence_id)
        if evidence is None:
            continue
        evidence_by_id[evidence.id] = evidence
        check = check_citation(evidence.id, finding.evidence, evidence_by_id)
        if not check.ok:
            continue
        valid_findings.append(finding)
    if not valid_findings:
        return None
    # 3) 纯文本生成（无网络/发送）
    domain = company.canonical_domain or company.domain or company.name or ""
    industry = _industry_name(session, company)
    return _build_draft_set(
        domain=domain, company=company.name,
        contact_name=contact.name, contact_title=contact.title or "",
        industry=industry, region=company.country or "",
        findings=valid_findings, language=language,
    )
