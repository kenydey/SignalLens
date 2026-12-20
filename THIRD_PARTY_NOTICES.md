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
- SignalLens 未复制 bricks 的任何源码或注释文本。仅借鉴以下设计思路并独立实现：
  - 提供商冷却状态机（429/4xx/5xx 差异化冷却）→ `apps/api/src/signallens/waterfall.py ProviderHealth`
  - 条件 UPDATE 认领锁与启动 stale-run 清扫思路（SignalLens 已有自己的 lease/心跳实现）
  - 提示注入防御措辞（UNTRUSTED_DATA_RULES）→ `apps/api/src/signallens/llm.py`
- 依据 AGPL-3.0：不构成其派生作品；SignalLens 保持 Apache-2.0。

## 许可组合提示
- bricks 自身依赖（如 @mozilla/readability MPL-2.0）组合未逐一审计；SignalLens 未引入其依赖树。
- 本声明随每次移植变更同步更新。
