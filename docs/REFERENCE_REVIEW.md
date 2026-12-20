# 参考项目代码级 Review 与移植/借鉴方案

> 范围：`reference/` 下三个仓库的代码级审阅（非 README 层面），对照 SignalLens v1 目标给出 P0 直接移植 / P1 借鉴改造 / P2 不建议移植三档方案。

- 审阅方式：逐文件通读 + grep/glob 佐证，结论附 文件:行号。
- SignalLens 不变量（对照基准）：无 Evidence 不生成商机；证据必带 source_url/fetched_at/content_hash/raw_excerpt/provenance；live/fixture 显式隔离；行业只用 GB/T 4754-2017 XG1 / ISIC Rev.5 标准码；LLM 仅受约束解释（引文归一化命中 raw_excerpt+偏移回填）；联系人只采公开业务联系方式、禁止猜测、缺失为常态、suppression 全链路；禁止自动外联；评分=0.55×fit+0.45×trigger + available_signals 掩码；Tier-0/Tier-1 来源门禁；导出上限+合规 manifest；本地 Token+Origin。
- SignalLens 仓库许可证：**Apache-2.0**（本地桌面分发）。

## 许可证矩阵（先看结论）

| 仓库 | 许可证 | 对 SignalLens 的影响 |
|---|---|---|
| bricks（BraaMohammed/bricks） | AGPL-3.0-only（package.json 与 LICENSE 均确认） | **用户已于 2026-12-20 确认接受 AGPL**：可移植且符合不变量的部分已直译复制（见 §4.1 第 10-14 项与 THIRD_PARTY_NOTICES.md），分发/提供服务须履行 AGPL 义务 |
| opengtm（buildingopen/opengtm，commit c9a7ad6） | MIT（Copyright 2026 Federico De Ponte） | 安全；移植/派生文件需保留版权与许可声明。注意 analytics/context/keywords/blog/sitemap 五个模块头注释标注 “Ported from hyperniche/…”，其原始出处许可证在本仓内无法确认，移植前需核实 |
| intent-engine（wasaybuilds/intent-engine） | MIT（Copyright 2026 Abdul Wasay） | 安全；实质拷贝的代码文件保留 MIT 声明（建议 THIRD_PARTY_NOTICES 或文件头注明） |

## 1. intent-engine（wasaybuilds/intent-engine，MIT）

FastAPI(v5.0.0) + Next.js 14(App Router+Clerk) + Celery(Redis) + PostgreSQL。全 68 文件通读；后端 20 个 Python 文件：scraper.py(1267 行)、llm_extractor.py、enrichment.py、signals.py、email_validator.py、phone_validator.py、proxy_manager.py、db.py、repository.py、celery_app.py、tasks.py、main.py、models.py、auth.py、config.py、webhook_delivery.py、webhook_store.py。

### 1.1 架构与数据流
- `POST /api/scrape{niche,location}`(main.py:79) → `run_scrape_job.delay`(tasks.py:19) → `create_scrape_job` 落库 PENDING → Celery worker 串行执行 → 前端 2s 轮询 `GET /api/tasks/{task_id}`（进度经 `update_state(PROGRESS)`，tasks.py:37-48）。
- 管线：Google Maps 发现(Playwright，scraper.py:271-369) → 逐公司官网富化(技术栈 signals.py:29-63、新闻 NEWS_PATHS、决策人 LLM+regex 回退 llm_extractor.py:96-122) → 邮箱 7 种排列+SMTP RCPT 验证(email_validator.py:65-167) → 电话双通道验证(phone_validator.py:226-378) → pandas 去重 → save_leads → webhook 推送。
- 失败回退链完整：LLM→regex→模板；Google Maps→DuckDuckGo HTML(scraper.py:684-760)；Hunter/Apollo 付费回退(enrichment.py)。

### 1.2 数据模型（db.py:21-87，仅 3 表）
- `users(id, clerk_user_id unique, email)`；`scrape_jobs(id, task_id unique, user_id FK, status, niche, location, message)`；`leads(id, scrape_job_id FK, company_name, website, decision_maker_name, title, verified_email, personal_phone, public_phone, *_verified, tech_stack JSON, recent_news, custom_icebreaker, email_1..3, enrichment_source)`。
- **结构性缺口**：leads 无 provenance 五字段（source_url/fetched_at/content_hash/raw_excerpt）、无唯一约束、无 suppression；迁移是手工 ALTER TABLE(db.py:96-120)，无 Alembic。

### 1.3 与 SignalLens 的差距/优势
- 优势：电话双通道校验（E.164 往返一致+toll-free 拒绝，phone_validator.py:226-378）；前端轮询工程（JWT 每 tick 刷新、StrictMode 代际守卫、sessionStorage 断点恢复）；无 LLM 时的确定性回退链；16 列 CSV 客户端导出。
- 冲突：无证据链（LLM 输出即事实）；邮箱排列猜测+SMTP 探测+“Owner / Team”占位名（scraper.py:175-178）；Google Maps 抓取+stealth+住宅代理（ToS/robots 全无）；Apollo phone reveal 个人手机（enrichment.py:177）；无行业标准码/无评分掩码/无 suppression；导出无上限无 manifest；Clerk 外部认证且 `verify_aud=False`(auth.py:46)；无 pytest、无 CI；自动外联使能链（冷邮件序列）。

### 1.4 三档方案
**P0 可直接移植（MIT 安全、纯函数）**
1. **技术栈指纹表合并**：signals.py:11-24 的 12 个 SaaS 指纹并入 `providers/company_site.py` 的 TECH_FINGERPRINTS（补 Salesforce/HubSpot/Stripe/GA/Intercom/Segment/Mailchimp/Zendesk/Hotjar），并补 haystack.lower() 大小写归一（我们现为大小写敏感）。
2. **电话 pass2 校验**：phone_validator.py 的 E.164 重解析+is_possible+is_valid+往返一致+NANP toll-free 前缀表 → `contacts.py` 的 `normalize_phone` 第二段（Numverify 剥离）。
3. **通用邮箱本地部分黑名单**：email_validator.py:15-32 GENERIC_LOCAL_PARTS 作为 `contacts.py` 提取后置的可选降噪开关（默认关闭，产品决策）。

**P1 借鉴+改造**
1. **LLM JSON 稳健解析**（llm_extractor.py:342-406 的 fence 剥离+字段钳制+去重）→ 并入 `llm.py` DeepSeekClient.explain 响应处理；每个产出字段仍必须过 check_citation（这是他们缺失的部分）。
2. **姓名+职务 regex 回退**（llm_extractor.py:19-38,437-452）→ `contacts.py` 新增 `extract_named_contacts(doc)`；中文职务词扩表；**丢弃 “Owner / Team” 占位**；LLM relevance_score 不得进评分。
3. **电话上下文分类与来源优先级**（phone_validator.py:24-46,123-158）→ `contacts.py` 的 scope 标注；**丢弃 MOBILE_HINT_RE 个人手机采集与 Apollo reveal**；姓名邻近窗口只作弱信号且必须绑 evidence_id。
4. **前端轮询工程模式** → `apps/web` 的 usePollingTask hook（代际守卫、sessionStorage 恢复、2s/15min 上限，token 换成我们的本地 Token）。
5. **DDG HTML 解析器**（scraper.py:684-760）→ 仅当 source_policy 允许时注册为“可降级+默认关闭”来源，产出带 content_hash/raw_excerpt 的 FetchedDocument。

**P2 不建议**：Celery/Redis/Postgres/Docker 全套；Google Maps+stealth+住宅代理；Hunter/Apollo/Numverify；SMTP 邮箱猜测；冷邮件序列生成器；Clerk 认证；全局单键 webhook(webhook_store.py:13 多租户泄露)；pandas 只为去重；手工 ALTER TABLE 迁移。

**附带缺陷备忘**（供其思路参考，不移植）：tasks.py:99 与 repository.py:57-59 的 delay 后建行竞态可使 job 永久 PENDING；webhook 全局单键；leads 无 provenance/唯一约束；history 无分页；无 robots/配额/限流。

## 2. opengtm（buildingopen/opengtm，MIT，commit c9a7ad6）

纯 Python CLI/库（16 文件约 5,700 行），**无数据库、无 HTTP 服务、无队列**，状态为内存 dict + /tmp JSON 文件；Gemini(google-genai SDK 或 curl subprocess)+Google Search grounding 驱动。管线：discover→research→qualify→message→outreach→sync(CRM)；内容管线 context→keywords(7 阶段)→blog(5 阶段)；评估 analytics(29 项 AEO 健康检查，免 key)。

### 2.1 关键实现细节
- **qualify 六维评分**（qualify.py:89-272）：company_size 0-20 / industry_fit 0-25 / digital_maturity 0-15 / pain 0-20 / revenue 0-10 / contact 0-10，直接相加 min(Σ,100)；tier hot≥70/warm≥45；每维输出 reasons+breakdown（可解释性结构值得学）。行业档是自由文本表 INDUSTRY_TIERS（与标准码冲突）；ICP_PROFILES 的 require_blog/ideal_size_range 是死配置。
- **message 纯规则话术引擎**（message.py:33-526，零 LLM）：EN/DE 双语模板、md5(domain) 确定性变体、正式行业称呼表、德语性别词尾判断、positive_words 过滤、按 best finding 类型分派 A-E 模式；已知缺陷：无 280 字符硬截断。
- **outreach 状态机**（outreach.py）：四触 Day0/3/10/21（TOUCH_GAPS），**程序从不发送**（人工 mark_sent）；get_due_today 的 include_overdue 分支冗余 bug(L149)。
- **analytics AEO 健康检查**（analytics.py:45-1135）：httpx 抓主页+robots+sitemap；robots 解析(L112-145)；4 项 AI 爬虫（gptbot/claudebot/perplexitybot/ccbot）+16 项技术（title/meta/H1/alt 覆盖率/viewport/JSON-LD/HTTPS/canonical 归一/robots meta/词数/内链/lang/sitemap/响应时间/hreflang）+6 项结构化数据（@graph 展平、org 权重、FAQ、sameAs、新鲜度、必填字段表）+3 项权威（about/联系邮箱电话地址正则/社媒正则）；**分层封顶评分**（L868-994）：基础分=Σ(severity 值×impact)/Σimpact，Tier0 爬虫封死→10 分/3-4 个→25/noindex→5，Tier1 缺 Organization→45、缺 title/HTTPS→55，Tier2 不完整→75/85/90/95，最终=min(层 cap, 基础分)；等级 A+..F。
- **sitemap 爬取与 10 类 URL 分类**（sitemap.py:44-134，含德语路径 /magazin /impressum /datenschutz）；DANGEROUS_PROTOCOLS 拒绝 javascript:/file:/data:；ElementTree 非 defusedxml；子 sitemap 并发无上限；MAX=500。
- **小工具**：keywords._deduplicate（精确+token 排序签名，keywords.py:454-476）；blog 5-gram shingle+Jaccard 0.65（blog.py:158-175，但只对会话内去重，README 声称对比 sitemap 内容与代码不符）。
- **缺陷**：discover 域名验证接受 403（Cloudflare 拦截站放行）；research 的 evidence 只是提示词要求、无程序校验；CRM token 走 URL query(sync.py:38)；/tmp 路径 Windows 不兼容；context 旧 SDK 回退包未声明依赖；零测试、无 CI。

### 2.2 与 SignalLens 对照
- 冲突：无证据表（LLM 输出即事实）；自由文本行业；单一 Gemini+Search 商业来源；六维散点相加 vs 0.55/0.45+掩码；sync 自动把联系人+话术推 CRM（外联/数据外传）；无 suppression、无导出上限、无鉴权。
- 优势（最值得拿的增量）：**AEO 健康检查 29 项全本地免 key + 分层封顶评分**；**sitemap 爬取+URL 分类**；六维评分 reasons/breakdown 可解释结构；纯规则双语话术模板引擎；token 签名去重与 shingle/Jaccard 工具。

### 2.3 三档方案
**P0 直接移植（MIT）**
1. **AEO 健康检查** → `providers/website_health.py`：29 项检查整体移植，每条输出改写为 Evidence 行（source_url/fetched_at/content_hash=响应哈希/raw_excerpt=触发片段），评分表落版本化规则 JSON。
2. **sitemap 爬取+分类** → `providers/sitemap_crawler.py`：保留 DANGEROUS_PROTOCOLS，**补 SSRF/内网过滤（走我们的 http_client.validate_url）与 defusedxml**；输出分类 URL 作为官网活动信号素材。
3. **算法小工具** → `entities.py`/util：token 签名去重 + shingle/Jaccard 相似度（用于公司/证据去重与内容重复检测）。
4. **分层封顶评分计算器** → `scoring/caps.py`：min(层 cap, 基础分) 通用实现，与 0.55/0.45 公式正交，供来源/信号门禁复用。

**P1 借鉴+改造**
1. **六维 ICP 评分框架** → `scoring/icp_dimensions.py`：维度分解+reasons+breakdown 结构保留；行业档改为查 GB/T/ISIC 码表；信号源改为只消费有 raw_excerpt 的 Evidence；缺失维度走 available_signals 掩码而非少得分；删除死配置。
2. **七维网站审计 taxonomy**（research.py:28-71 findings schema）→ llm.py 提示词 schema 升级为 website_audit_v1：type/severity/detail/evidence 四元组，evidence 必须过引文校验，不过的 finding 丢弃。
3. **话术模板引擎**（若未来需要“联系理由草稿”而非发送）→ `contacts/outreach_drafts.py`：双语模板+确定性变体+正式称呼规则保留；只生成文本入导出合规包；勾子必须引用真实 Evidence；suppression 名单直接拒绝生成；绝不接发送通道。
4. **23 字段公司画像 schema**（context.py:55-75）→ Company/ICP 扩展字段：逐字段绑 Evidence，无法举证的落空；无 key 域名兜底需标 provenance=derived。

**P2 不建议**：discover（无证据生成线索+单商业 API）；sync CRM webhook（自动外联+token 走 URL）；outreach 状态机（外联定位，TOUCH_GAPS 数据可留档）；blog/keywords 内容管线；run_mentions 可见性测量（方法论不可靠）；app.py/floom 绑定；skills/cold-outreach.md。

**许可证注意**：analytics/context/keywords/blog/sitemap 五模块头注释标注 “Ported from hyperniche/…”；其上游许可证本仓无法确认，移植前需核实原始出处。

## 3. bricks（BraaMohammed/bricks，AGPL-3.0-only）

React18+Vite 前端（表格即产品）+ Next.js 15 App Router 后端（api/bricks-api）。约 530 文件。**表格数据不落服务端数据库**（浏览器 IndexedDB/localforage key `vibe-sheet-storage`）；服务端仅 PGlite(WASM Postgres)+Drizzle 存 Deep Research 4 张表（app_meta / deep_research_runs / deep_research_run_messages / deep_research_records，schema.ts:22-81，迁移按文件名序幂等应用）。

### 3.1 核心实现要点
- **CSV 导入**（纯前端 Papa.parse{header:true}，“parsed locally, never uploaded”，导入前自动快照最近 5 份到 IndexedDB）。
- **列级执行调度**（useFormulaExecution.ts）：公式按前缀分派（Agent/EmailFinder/Provider/通用 AI）；通用 AI 公式经 new Function 执行；行筛选 all/first-x/range/errors-only/column-filter；`// @provider // @model` 元数据解析；前端 p-limit 限流 + 按 provider/model 定制并发与间隔（Groq 1-2 并发 2000-3000ms、Gemini 5/4000ms、EmailFinder min(provider,2)/≥2500ms）。
- **搜索/抓取瀑布**：/api/search serper→tinyfish→exa→tavily→duckduckgo(cheerio 解析 .result__body+uddg 解包)；/api/reader Readability+Turndown、captcha 特征检测(8 种)、真实 Chrome UA+Sec-CH-UA+Sec-Fetch-* 旋转、403 换 UA 重试、MIN_USEFUL_CHARS=300/MAX=8000；/api/fetch-page 免费栈+付费栈(firecrawl→tinyfish→scrape.do→scraperapi→diffbot→tavily→scrapfly)。
- **AI 瀑布网关**（OpenAI 兼容）：6 提供商 ollama→nvidia-nim→cloudflare→openrouter→google-ai-studio→groq；429→cooldownOnRateLimitMs、4xx→10s、5xx/网络→cooldownOnErrorMs，provider-health 状态可磁盘持久化；响应头 x-provider-used/x-attempts。
- **Provider Tools 联系人富化**（服务端密钥）：RouteProvider 接口+env 门控+capability 端点；输入硬化常量表（名字≤200/domain≤255/查询键≤50/深度≤6/数组≤200/字符串≤1000/序列化≤16KiB/分页≤32768）；Icypeas 异步搜索(3s 轮询/45s 超时)+9 家邮箱验证瀑布(quickemailverification→…→icypeas，“invalid 即停、unknown 级联”)；read-gate 2100ms 全局最小读取间隔。
- **Puppeteer 队列**：浏览器池(5/500MB)、per-domain 1s、随机 UA；**红旗：服务端 new Function 执行用户 JS 且校验被显式禁用（queue.ts:235 “VALIDATION DISABLED FOR TESTING”）**；CORS 全开无鉴权、API key 可存 localStorage。
- **Deep Research 双引擎**：A=bricks（Mastra workflow：planSources→researchRounds(并行 Search Sub-Agent+Coverage Reviewer, re-spin≤2)→tableBuilder，caps MAX_SOURCES=6/MAX_TOOL_CALLS=8/MAX_RECORDS=150/MAX_RESPINS=2/MAX_WALL_CLOCK=840000ms，命中 cap 返回部分结果 completed 而非 failed）；B=provider-loop（Orchestrator 唯一工具 agentic_search，maxSearches 1..8）。output-schema 身份列校验+保守 URL 规范化+复合身份键+appendUniqueRecords+leftJoinEnrichmentRecords（非空胜出）；条件 UPDATE 认领锁(repository.ts:97)+启动 stale-run 清扫(stale-runs.ts:20)+进程内执行锁；SSE 事件总线+前端断线重连；prompt-defense.ts UNTRUSTED_DATA_RULES 注入防御措辞嵌入全部 Orchestrator 提示。
- **测试文化**：node:test 24 个 *.test.ts + LLM 打桩(stub-fetch)+路由直测(NextRequest harness)+60+ repro 脚本，离线可跑。

### 3.2 与 SignalLens 对照
- bricks 缺失：证据链五字段/证据优先硬约束；Tier 来源门禁与 robots 预算；标准行业码；0.55/0.45+掩码评分；suppression；live/fixture 隔离；独立 worker/scheduler（其 deep research 是请求内 SSE，maxDuration 900s）；导出上限与合规 manifest；鉴权（CORS 全开）。
- bricks 优势：提供商冷却状态机；输入硬化+错误脱敏；反爬细节(UA/Sec-CH-UA/captcha 检测/403 换 UA/per-domain 限速)；schema 驱动抽取+身份去重+富化 left-join；并发三件套(条件 UPDATE 认领/stale 清扫/进程内锁)；SSE 总线+重连；提示注入防御措辞；RouteProvider+capability+env 门控；LLM 打桩与 repro 回归文化。

### 3.3 三档方案（注意：AGPL 下任何档位都禁止复制代码，只能复刻设计独立重写）
**P0 设计/算法复刻（独立重新实现）**
1. 提供商健康冷却（429/4xx/5xx 差异 cooldown+可选持久化）→ `waterfall.py` 增加 ProviderHealth。
2. 瀑布结果三态（result/no_providers/all_failed+503 语义）→ `waterfall.py` 返回契约统一。
3. 最小间隔限速闸（read-gate 2100ms）→ 已有 min_interval，第三方验证 API 前复用。
4. 响应封顶+错误脱敏（截断+redactSecrets）→ `providers/base.py` 统一封顶、`evidence_store` 落库前截断 raw_excerpt。
5. 反爬头+captcha 检测+403 换 UA → `providers/http_client.py`。
6. 身份规范化去重（URL 规范化+复合键+整行兜底）→ `entities.py` 公司身份键（**不得替代标准行业码**）。
7. 条件 UPDATE 认领+启动 stale 清扫 → `worker.py`（我们已有 lease+recover_expired_leases，补“整行兜底”思路即可）。
8. 大块插入（chunk=500）→ `evidence_store.py` 批量写。
9. errors-only/column-filter 重跑选项 → worker 重试策略（仅失败项）。
10. 提示注入防御段 → `llm.py` 系统提示后缀。

**P1 借鉴+改造**
1. **Deep Research orchestrator 模式** → 新模块 `research.py`：schema 驱动多轮+coverage reviewer+富化 left-join；冲突化解：每条记录入库必须绑 Evidence 五字段；行业字段必须映射标准码；来源必须过 Tier 白名单（去 exa/firecrawl/parallel 引擎，只留结构）。
2. **ContactProvider 协议+capability 端点+env 门控** → `contacts.py` + `GET /api/capabilities`；只允许公开业务联系方式型 provider；禁止 find-email 猜测与 9 家验证瀑布；结果过 suppression。
3. **AI 网关 MODEL_MAP+冷却** → `llm.py` provider 路由层（不影响受约束解释不变量；本地 Ollama 保持优先级 1）。
4. **SSE 事件总线+前端重连** → `events.py`/前端（需加 Token+Origin 鉴权，不能照搬无鉴权实现）。
5. **输入硬化常量表** → `schemas_api.py` Pydantic 约束。
6. **Email finder 分阶段提示结构**（仅保留“从公开页面提取已有邮箱”）→ `llm.py` 提示模板参考，删除模式猜测。
7. **DDG HTML 兜底解析** → `providers/search_providers.py` 降级源（选择器可取自 intent-engine 的 MIT 实现，见 §1）。

**P2 不建议**：任何 AGPL 代码直接复制/改编；邮箱模式猜测；9 家商用验证 API 瀑布；find-phone 个人号码；Icypeas/Exa Agent/Firecrawl Agent 等第三方数据商为核心来源；Puppeteer 任意 JS 队列；双代理外联文案；Mastra+PGlite+Next.js 依赖栈；localStorage 存 key+全开 CORS；前端 new Function 执行用户公式。

**许可证结论**：AGPL-3.0-only；修改版经网络提供须开放对应源码（§13）。直接移植=许可证不安全；仅接口/算法思路级借鉴+独立重写安全。其第三方依赖（如 Readability MPL-2.0）组合未逐一审计——未在代码中确认。


## 4. 跨项目合并移植路线（按落地优先级）

### 4.1 本次直接实施（P0，许可证安全）

| # | 内容 | 来源 | 落地位置 | 状态 |
|---|---|---|---|---|
| 1 | SaaS 指纹表合并 + 大小写归一匹配 | intent-engine(MIT) | `providers/company_site.py` | 已完成 |
| 2 | 电话 pass2 结构校验（E.164 往返+toll-free 拒绝） | intent-engine(MIT) | `contacts.py normalize_phone` | 实施中 |
| 3 | token 签名去重 + shingle/Jaccard 相似度 | opengtm(MIT) | `util/text_similarity.py` | 实施中 |
| 4 | 分层封顶评分计算器 min(cap, base) | opengtm(MIT，设计) | `scoring/caps.py` | 实施中 |
| 5 | LLM 响应 fence 剥离 + 提示注入防御措辞 | intent-engine/opengtm/bricks(设计) | `llm.py` | 实施中 |
| 6 | DDG HTML 搜索降级源（选择器+uddg 解包） | intent-engine(MIT) | `providers/search_providers.py`（Tier-1 未审默认关闭） | 实施中 |
| 7 | ProviderHealth 冷却状态机（429/5xx 分类） | bricks(AGPL，仅设计复刻) | `waterfall.py` | 实施中 |
| 8 | 官网 AEO 健康检查 29 项 + 分层封顶评分 | opengtm(MIT) | `providers/website_health.py` | 已完成（11 tests） |
| 9 | sitemap 爬取 + 10 类 URL 分类（+SSRF/DTD 加固） | opengtm(MIT) | `providers/sitemap_crawler.py` | 已完成（15 tests） |

### 4.2 P1 借鉴改造（2026-12-20 已全部实施）

| # | 内容 | 落地模块 | 关键改造 |
|---|---|---|---|
| A | 六维 ICP 评分框架（维度+reasons+breakdown） | `scoring/icp_dimensions.py` | ✅ 完成（9 tests）行业档→标准码表；信号源→仅 Evidence；缺失维度→掩码重归一化 |
| B | 七维网站审计 taxonomy（findings schema） | `llm.py` 提示 schema `website_audit_v1` | ✅ 完成（5 tests）evidence 必须过引文校验，不过即丢弃 |
| C | 话术草稿引擎（双语模板+确定性变体+正式称呼） | `contacts/outreach_drafts.py` | ✅ 完成（10 tests）仅文本草稿；勾子必须引用真实 Evidence；suppression 名单拒绝生成；绝不接发送通道 |
| D | 23 字段公司画像 schema | CompanyProfile 表 + `providers/company_profile.py` | ✅ 完成（8 tests + 迁移）逐字段绑 Evidence；无法举证落空；降级标 provenance=derived |
| E | Deep Research orchestrator 模式（schema 驱动+coverage reviewer+富化 left-join） | `research.py` | ✅ 完成（8 tests）字段值必须命中 raw_excerpt 才保留；复用 AGPL 登记的 util/identity |
| F | ContactProvider 协议 + `GET /api/v1/capabilities` | `providers/contact_provider.py`+routes | ✅ 完成（5 tests）只允许公开业务联系方式型 provider；猜测类能力恒为 false |
| G | 输入硬化常量表 | `schemas_api.py` | ✅ 完成（6 tests）长度/数量上限 |
| H | LLM provider 路由（MODEL_MAP+冷却，本地 Ollama 优先） | `llm.py LlmRouter` | ✅ 完成（6 tests）429→冷却换 provider；成功 reset；输出仍过引文校验 |

### 4.3 不移植（P2 红线备忘）

- bricks：任何 AGPL 代码的直接复制/改编；邮箱模式猜测；9 家商用验证 API 瀑布；find-phone 个人号码；Icypeas/Exa/Firecrawl Agent 等第三方数据商；Puppeteer 任意 JS 队列（校验被禁用）；双代理外联文案；Mastra+PGlite+Next.js 依赖栈；localStorage 存 key；前端 new Function 公式执行。
- opengtm：discover（无证据生成线索）；sync CRM webhook（自动外联+token 走 URL）；outreach 状态机；blog/keywords 内容管线；run_mentions；floom 绑定。
- intent-engine：Celery/Redis/Postgres/Docker；Google Maps+stealth+住宅代理；Hunter/Apollo/Numverify；SMTP 邮箱猜测；冷邮件序列生成器；Clerk；全局单键 webhook；pandas 去重；手工 ALTER TABLE。

## 5. 合规行动项（2026-12-20 更新：bricks 直译复制）

- 用户明确选择“接受 AGPL，直接复制可移植代码”。已复制：`providers/redact.py`、`providers/antibot.py`、`util/identity.py`、`llm.py` 的 UNTRUSTED_DATA_RULES、`waterfall.py` 的 ProviderHealth/CLIENT_ERROR_COOLDOWN_SECONDS；`LICENSES/AGPL-3.0.txt` 已入库；NOTICE 已更新法律后果说明。
- 仍不复制（与许可无关的红线）：邮箱猜测、商用验证瀑布、find-phone、Puppeteer 任意 JS、外联文案、Mastra/PGlite、localStorage 存 key、new Function。

1. 已新增 `THIRD_PARTY_NOTICES.md`（登记两个 MIT 来源与 bricks 的“仅设计借鉴”声明）；被移植文件头部已加来源注释。
2. opengtm 的 analytics/sitemap 等模块头注释标注 “Ported from hyperniche/…”，其上游许可证未在本仓确认——website_health 与 sitemap_crawler 落地时先按 MIT 标注并记录“上游出处待核实”，待核实后再定稿 NOTICE。
3. bricks 一律 clean-room：对照其行为描述独立实现，不保留其任何源码/注释文本。