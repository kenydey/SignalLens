# 第三方代码声明（Third-Party Notices）

SignalLens 借鉴/移植了以下开源项目的代码或设计。本项目自身许可证为 Apache-2.0（见 LICENSE）。

## 已移植代码（保留版权声明）

### intent-engine — wasaybuilds/intent-engine（MIT License）
- 版权：Copyright (c) 2026 Abdul Wasay
- 移植内容（派生改写）：
  - SaaS 技术栈指纹表（backend/app/signals.py TECH_FOOTPRINTS）→ `apps/api/src/signallens/providers/company_site.py`
  - 电话双通道结构校验思路（backend/app/phone_validator.py pass1/pass2）→ `apps/api/src/signallens/contacts.py normalize_phone`
  - 通用邮箱本地部分名单（backend/app/email_validator.py GENERIC_LOCAL_PARTS）→ `contacts.py GENERIC_LOCAL_PARTS`
  - LLM JSON 响应 markdown 围栏剥离（backend/app/llm_extractor.py _parse_json_content）→ `apps/api/src/signallens/llm.py _strip_fences`
  - DuckDuckGo HTML 结果解析选择器与 uddg 解包（backend/app/scraper.py）→ `apps/api/src/signallens/providers/search_providers.py DuckDuckGoHtmlProvider`
- MIT 条款：以上文件随附本声明即满足“保留版权与许可声明”义务。

### opengtm — buildingopen/opengtm（MIT License，commit c9a7ad6）
- 版权：Copyright (c) 2026 Federico De Ponte
- 移植内容（派生改写）：
  - token 签名去重与 shingle/Jaccard 相似度（opengtm/keywords.py _deduplicate、opengtm/blog.py _generate_shingles/_jaccard_similarity）→ `apps/api/src/signallens/util/text_similarity.py`
  - 分层封顶评分模式（opengtm/analytics.py tier cap 算法）→ `apps/api/src/signallens/caps.py`
  - 官网 AEO 健康检查 29 项（opengtm/analytics.py）→ `apps/api/src/signallens/providers/website_health.py`
  - sitemap 爬取与 10 类 URL 分类（opengtm/sitemap.py）→ `apps/api/src/signallens/providers/sitemap_crawler.py`
- 注意：opengtm 的 analytics/context/keywords/blog/sitemap 模块头注释标注 “Ported from hyperniche/…”，其上游出处许可证在 opengtm 仓库内未体现；SignalLens 已按 MIT 标注并记录“上游出处待核实”，核实后更新本声明。

## 仅设计借鉴（未复制代码，独立重新实现）

### bricks — BraaMohammed/bricks（AGPL-3.0-only）
- 条件 UPDATE 认领锁与启动 stale-run 清扫思路（SignalLens 已有自己的 lease/心跳实现，独立编写）。

## 许可组合提示
- bricks 自身依赖（如 @mozilla/readability MPL-2.0）组合未逐一审计；SignalLens 未引入其依赖树。
- 本声明随每次移植变更同步更新。

## 已复制代码（AGPL-3.0-only；用户于 2026-12-20 明确选择“接受 AGPL，直接复制可移植代码”）

### bricks — BraaMohammed/bricks（AGPL-3.0-only）
- 完整许可文本：`LICENSES/AGPL-3.0.txt`（从 bricks LICENSE 原样复制）。
- 已复制的文件（TypeScript → Python 直译，文件头含 SPDX 与来源注释）：
  - `apps/api/src/signallens/providers/redact.py` ← `api/bricks-api/lib/redact.ts`（redactSecrets）
  - `apps/api/src/signallens/providers/antibot.py` ← `api/bricks-api/app/api/reader/route.ts`（isCaptchaOrChallenge、FETCH_USER_AGENTS）
  - `apps/api/src/signallens/util/identity.py` ← `api/bricks-api/lib/deep-research/output-schema.ts`（normalizeIdentityPart/identityKeyForRecord/wholeRecordKey/appendUniqueRecords/leftJoinEnrichmentRecords）
  - `apps/api/src/signallens/llm.py` 的 `UNTRUSTED_DATA_RULES` ← `api/bricks-api/lib/deep-research/prompt-defense.ts`
  - `apps/api/src/signallens/waterfall.py` 的 `ProviderHealth`/`CLIENT_ERROR_COOLDOWN_SECONDS` ← `api/bricks-api/app/api/ai/provider-health.ts` + `waterfall.ts` 冷却语义
- **法律后果（已向用户说明并获得确认）**：上述文件及其衍生作品受 AGPL-3.0 约束；对外分发或以网络服务提供包含这些文件的软件时，须满足 AGPL 义务（提供相应源码、保留许可与版权声明、注明修改）。SignalLens 其余文件仍为 Apache-2.0；两许可证并存于同一仓库，分发时须同时满足两者对各自覆盖部分的要求。
- 未复制（仍为红线，与许可无关）：邮箱模式猜测、9 家商用验证 API 瀑布、find-phone 个人号码、Puppeteer 任意 JS 执行队列、双代理外联文案、Mastra+PGlite+Next.js 依赖栈、localStorage 存 key、前端 new Function 公式执行。

## 已移植代码（P1 阶段补充）

### opengtm — buildingopen/opengtm（MIT License，commit c9a7ad6）
- `apps/api/src/signallens/contacts/outreach_drafts.py` ← `opengtm/opengtm/message.py` 模板与决策树（派生改写：仅生成文本草稿、suppression 拦截、勾子必须命中 Evidence.raw_excerpt、绝不发送）。
- `apps/api/src/signallens/scoring/icp_dimensions.py` ← `opengtm/opengtm/qualify.py` 维度分解与 reasons/breakdown 结构（行业档按 SignalLens 标准码重写）。
- `apps/api/src/signallens/providers/company_profile.py` ← `opengtm/opengtm/context.py` 20 字段画像 schema（+3 个 SignalLens 补充字段）。
- `apps/api/src/signallens/llm.py` 的 `WEBSITE_AUDIT_FINDING_TYPES`/`WEBSITE_AUDIT_PROMPT` ← `opengtm/opengtm/research.py` findings taxonomy（evidence 经 check_citation 强校验）。

### bricks — BraaMohammed/bricks（AGPL-3.0-only，仅设计借鉴，clean-room 独立实现）
- `apps/api/src/signallens/research.py`：schema 驱动多轮 orchestrator + coverage reviewer + left-join 富化模式；复用已按 AGPL 登记的 `util/identity.py`。
- `apps/api/src/signallens/providers/contact_provider.py`：ContactProvider 协议 + capabilities 端点 + env 门控模式（猜测类能力一律禁用）。
- `apps/api/src/signallens/llm.py` 的 `LlmRouter`：MODEL_MAP + ProviderHealth 冷却（本地 Ollama 优先）；使用已按 AGPL 登记的 `waterfall.ProviderHealth`。

## 数据文件（行业字典）
- `apps/api/data/industry/gbt4754_2017.full.json`：提取自国家标准 GB/T 4754—2017 全文（来源：浙江省统计局发布页，2026-12-20 检索），结构化提取的代码+名称表；再分发版权政策需自行确认。
- `apps/api/data/industry/isic_rev5.full.json`：源自 UNSD 官方 ISIC Rev.5 结构 CSV（经 huggingface.co/datasets/ronnieaban/isic 镜像获取，镜像声明 cc-by-sa-4.0；原始数据版权归联合国）。本文件保留 CC-BY-SA-4.0 署名要求，详见 data/industry/DATA_LICENSES.md。
