# 见微 / SignalLens 开发方案与实施计划

文档版本：v5.2 · 2026-12-19  
状态：计划阶段，尚未实现产品代码。  
仓库：https://github.com/kenydey/SignalLens

## 先看这一页

**产品主线：证据账本 → 信号 → ICP 匹配 → 可解释商机。**

1. **产品定位。** 见微是 Signal-first 的商机发现引擎：根据用户输入的关键词、业务需求和 ICP，从公开且允许的来源检索信号，生成带证据、评分和解释的潜在商机。不做全量联系人数据库，不自动外联；对合格公司按需补全经核验的公开业务联系人、邮箱与电话。
2. **架构。** 本地原生桌面应用（后续用 pywebview 窗口）：FastAPI + SQLite(WAL) + 内置后台 worker / 调度循环 + Next.js 静态导出前端；不用 Docker、Redis、Celery 或公网服务。首版先交付本地可运行版 + 一键启动脚本，安装程序后续打包到 Windows 与 macOS。
3. **证据底线。** 无 Evidence 不生成商机；每条证据必须有来源 URL、fetched_at、content_hash 和原文摘录。live 与 fixture 显式隔离，缺 key 时绝不静默用 mock 冒充真实结果。
4. **首发来源。** Tier-0 必过：巨潮资讯（CNINFO）公告、Google News RSS、公开 ATS 职位板（已知 board）、公司公开主页 / 技术栈检测。Tier-1 可降级：中国政府采购网 / 公共资源交易、SEC EDGAR（按目标主体启用）、经审核的中文财经 / 行业媒体 allowlist；单站反爬 / 限流 / 接口变更只降级并记 provider_warning，不阻塞阶段验收。
5. **行业与评分。** 中国市场优先：界面默认以 GB/T 4754-2017 展示与筛选，内部保留 ISIC Rev.5 映射；行业匹配只是 Fit 的一项条件，不使用自定义制造业细分或六维评分。规则决定资格和基础分，LLM 只在证据约束下解释并可做 ±5 分以内的重排。
6. **统一商机列表窗口。** 所有检索出的合格商机集中在独立的 `/opportunities` 列表页（可按 run 过滤、筛选、分页）；点击任意一行进入 `/opportunities/detail?id=<id>` 查看全部信息（含联系人、邮箱、电话及其来源）。运行页只显示进度和摘要，不重复铺商机卡片。
7. **导出。** 商机支持 CSV 与 Excel（`.xlsx`，多个工作表，含商机、信号、证据和联系人明细）导出；两种导出与列表使用同一筛选条件并实时过滤 suppression。另提供 JSON + Markdown 合规审计包。
8. **交付。** 按 0–8 阶段推进，每阶段以实际运行的测试作为门禁；测试未运行绝不写成通过。
9. **联系人与合规。** 仅为合格公司按需补全公开的业务联系人、邮箱与电话；每个值绑定 Evidence，禁止猜测邮箱 / 号码、采集私人生活信息或自动外联。
10. **成本与商业化。** ProviderAttempt 记录每次调用、token、缓存与复用；第一版只做用量计量，不接支付。后续免费层不隐藏已展示商机的证据和来源。
11. **运行形态。** 本地原生、无 Docker：先交本地可运行版和 PowerShell / bash 一键启动脚本；之后用 pywebview 做独立桌面窗口，并分别打包 Windows 与 macOS 安装程序。

## v5.0 对齐结论（2026-12-19）

### 你已选定

- **市场与语言：** 中国大陆优先；简体中文默认，可切换英文；中国区默认行业展示与筛选采用 GB/T 4754-2017；默认时区 Asia/Shanghai。
- **运行与平台：** 本地原生，不使用 Docker / 容器；先交本地可运行版 + 一键启动脚本，正式安装包另阶段。目标平台 Windows 10/11 x64 与 macOS；后续采用独立桌面窗口（优先 pywebview，必要时再评估 Tauri）。
- **用户：** 先做单用户、无需登录；后续再升级多用户账号与角色。
- **成功标准：** fixture 全流程通过，且至少一轮真实无 key 来源 run 成功。
- **界面：** 明亮克制的数据工作台；独立、可排序的商机列表表；可深链详情页；列表直接显示主联系人姓名、职务、邮箱、电话；首页为新建搜索 + 最近运行/周期任务入口；桌面优先、移动端基本可用；常用筛选 + 关键词 + URL 可分享；完整 ICP 表单、高级项折叠。
- **定时与进度：** 每天/每周/每月预设 + 自定义 cron；默认 Asia/Shanghai；重叠跳过、漏跑只补最近一次；单次 run 默认硬超时 60 分钟；SSE 展示阶段、百分比与 provider 警告。
- **来源与联系：** 中文首发：巨潮资讯（CNINFO）公告、中国政府采购 / 公共资源交易、中文企业官网与合规行业媒体 allowlist；官方公开业务来源优先；无核验联系人时显示“未找到”；联系人 90 天未复核算 stale；先内置 Tavily、Brave、Exa；通用 HMAC webhook；Excel / CSV 中文表头；合规包 ZIP = `manifest.json` + `summary.md`；中性的制造业/B2B 服务合成 demo；支持 CSV 导入公司名或域名作为 `seed_domains`。
- **费用、留存与协作：** LLM 有 key 时启用、无 key/失败回退规则；付费 API 默认不花钱，配置并显式启用后只在预算内调用；默认永久保留，提供删除和可配置清理；每阶段本地 commit，不自动 push。

### Harness 代决（你选择“不确定”的项）

- **v1 范围：** 核心闭环 + 已确认功能；中文首发源 + 国际 3+1 先跑稳，其余 P0/P1 扩展源在核心通过后追加。
- **自定义搜索 Provider：** v1 只做 Python entry point 代码适配器，不做通用 HTTP 搜索配置页。
- **本地数据与任务：** SQLite WAL；SQLAlchemy JSON 保存复杂字段；应用内单后台 worker + 定时 tick 线程（SQLite 原子领取 + 单实例锁）；不用 Redis/Celery；未来服务器版再评估 PostgreSQL。
- **桌面壳与运行时：** 后续优先 pywebview（Python 内嵌 FastAPI，无 Node 运行时）；Python 3.12、构建时 Node 22 LTS；本地开发与测试直接原生运行，不依赖容器。

## v5.2 修订要点（2026-12-19）

1. **前端选型唯一化**：锁定 Next.js App Router（静态导出）+ TypeScript + Tailwind；删除“暂不引入 React/Vite”的残留表述，明确不建立平行前端栈。
2. **首发来源分级与双路径**：把首发来源拆成 Tier-0（必过）与 Tier-1（可降级、不阻塞阶段验收）；QueryPlan 显式区分 Discovery Run 与 Enrichment Run，并分别记录预算与未解析比例。
3. **SQLite 写串行化、引文容错与导出诚实性**：写操作收口到单写者队列、`busy_timeout` 充足、读走独立只读连接；`RunEvent.seq` 在同一写事务内原子递增；引文先归一化空白与全/半角标点后匹配并回填偏移；导出设置上限，manifest.json 记录 `total_matched`、`exported_rows`、`truncated`。
4. **本地 API 防护与 fixture 脱敏**：写操作、导出与 webhook 触发增加本地会话 Token + 严格 Origin 校验；数据目录权限写入 README；录制 fixture 剔除 Cookie、Authorization、密钥与个人邮箱 / 手机号，并带 `captured_at` 与来源条款状态。

## 1. 产品边界与默认假设

**见微只解决一个问题：** 在用户给定的业务、ICP 和时间窗内，从允许的公开来源中找到带证据的公司层面信号，并解释为什么现在值得研究，以及建议下一步做什么。

**MVP 范围内：** 创建搜索 brief（可上传 CSV 种子公司）或周期任务 → 异步运行（SSE 进度、可轮询降级） → 统一商机列表窗口 → 点击打开完整商机详情（含联系人、邮箱、电话及其来源） → 可核验证据 → 反馈 → suppression → CSV / Excel / 合规审计包导出 → CRM webhook → 合规页。

**明确不做：** 全量联系人数据库、私人邮箱 / 手机号采集、猜测或拼接邮箱、自动发邮件、登录后或付费墙绕过、抓取禁止抓取的平台、个人生活信息、购买意图保证。

**默认假设（不阻塞开工）：**

- MVP 是本地单用户原生应用（当前先本地可运行版/桌面窗口开发版），不做账号体系；只绑定 127.0.0.1，不暴露公网；后续再升级多用户账号与角色。
- 用户输入是中文优先，来源内容可为英文；时间窗默认 30 天，MVP 上限 90 天；数据库时间统一 UTC。
- `mode=live` 与 `mode=fixture` 强制二选一。fixture 只允许显式选择；没有任何真实来源可用时 live 运行给出明确错误，不悄悄退回 mock。
- DeepSeek 是可选增强。没有 key 时仍可用规则和模板给出解释，并标记 `generated_by=rules`，不能假装经过 LLM。
- 不引入 pgvector 和语义检索；先用结构化字段、精确匹配和普通 SQL 索引。
- 所有人工反馈仅作为产品状态与评估标签，不在线训练模型。
- 所有合格商机统一通过独立页面 `/opportunities`（商机列表窗口）浏览，默认跨运行汇总，并支持筛选与分页；运行页只显示进度与摘要。点击列表任意商机进入 `/opportunities/detail?id=<id>` 查看完整信息。
- 联系人、邮箱、电话仅限公开的业务用途信息；每一项必须有 Evidence，不存在的字段显示“未找到经核验的公开业务联系方式”，不填占位符或猜测值。
- 联系人补全按需执行：只对通过资格门槛与初步评分的公司调用；联系人的存在不提高资格，也不等于同意被外联。
- 第一版不做账号、多租户、支付或完整积分定价；先单用户，后续再升级多用户账号与角色。用 ProviderAttempt 记录调用、tokens 与缓存复用，为后续成本控制和商业化提供真实事实。
- 默认简体中文，可切换英文；默认行业展示与筛选为 GB/T 4754-2017，保留 ISIC Rev.5 映射；默认时区 Asia/Shanghai。
- 默认永久保留数据，提供删除入口与可配置清理策略。
- 本轮先交本地可运行版 + PowerShell / bash 一键启动脚本；正式 Windows / macOS 桌面安装包另阶段；后续桌面壳优先 pywebview。

## 2. 推荐技术方案

### 2.1 关键设计选择

| 主题 | 方案 | 理由 |
|---|---|---|
| 架构 | 本地模块化单体：FastAPI + SQLite(WAL) + 内置 worker/调度线程 + Next.js 静态导出前端；API 与 worker 共用领域代码 | 无 Docker/Redis/Celery；体积小、启动简单，适合后续安装程序 |
| 异步与调度 | 应用内单后台 worker + 定时 tick 线程；运行状态全部落 SQLite | 单用户本地版不需要独立 broker；接口仍异步返回 202；运行事实不依赖进程内队列 |
| 向量检索 | 第一版不引入向量库；先用结构化筛选、SQLite FTS5 / LIKE 关键词检索 | 核心是证据、实体与规则，不是相似度搜索 |
| 运行模式 | `mode=live` 与 `mode=fixture` 强制二选一；fixture 不触网 | 防止 mock 在真实结果中无声混入 |
| 评分与 LLM | 规则决定资格和基础分；LLM 只在证据约束下写解释，并可做 ±5 分以内的重排（可关闭） | 可复现、可审计；LLM 不可靠地改变资格或抬分 |
| 采集 | httpx + 官方 API/RSS + 遵守 robots 的静态页；第一版不用浏览器 | 更稳、更少条款风险；有 JS 页面需求再按站点审批 |
| 首发来源 | Tier-0 必过：CNINFO 公告、Google News RSS、公开 ATS 职位板（已知 board）、公司公开主页 / 技术栈检测；Tier-1 可降级：中国政府采购 / 公共资源交易、SEC EDGAR（按目标主体）、合规中文媒体 allowlist；搜索 API 可选 | 中国核心闭环不被单个反爬站点阻塞；均无需付费 key 即可启动 |
| 信号 | 先做高精度规则，其余做证据约束的语义提取；技术栈“变化”待有历史快照后做 | 避免凑类制造信号；检测不等于变化 |
| 商业搜索 | 可选、默认关闭、BYOK；内置适配器 + 自定义协议 | 搜索只是发现层，不作为 Evidence |
| 行业分类 | GB/T 4754-2017 为默认展示与筛选（中国优先）；内部保留 ISIC Rev.5 映射 | 标准、可版本化；用户默认看到熟悉的国标 |
| 表单语言 | 简体中文默认、英文可切换；日期显示 Asia/Shanghai、存储 UTC | 中国市场优先，同时可给海外同事使用 |
| 运行与交付 | 本地原生：FastAPI + SQLite + 内置 worker；开发用 Next dev 代理，打包用静态导出由 FastAPI 同源提供；后续 pywebview 桌面壳与 Windows/macOS 安装包 | 无 Docker/容器；先交本地可运行版 + 一键启动脚本，安装程序另阶段 |
| 界面与导出 | 独立商机列表窗口 `/opportunities` + 完整详情页；CSV 与 Excel 导出 | 结果集中管理，避免分散在运行页；审计信息可随表导出 |
| 证据复用 | Evidence 为公司级原子事实，按 URL 与 hash 去重并跨 run 复用；RunEvidence 记录引用 | 避免同一证据重复采集和计费 |
| 渐进补全 | 先低成本来源与初筛，再对高分或缺证据候选调用深源；字段被可信证据覆盖即可早停 | 降成本，不牺牲证据门槛 |
| 联系人 | 对合格公司按需补全公开业务联系人、邮箱、电话；每个值绑定 Evidence | 满足最终输出，不把联系人库作为核心 |
| 购买阶段 | `buying_stage` 仅用规则给辅助标签，LLM 只解释 | 避免用模型凭空判定购买意图 |
| 用量与商业化 | ProviderAttempt 记录 provider 调用、tokens、缓存复用；第一版不做账号、支付或完整积分计费 | 先以真实成本事实为基础，后续再设计免费层与 credits |
| 本地安全 | 127.0.0.1 + 每次安装生成的 local session token；写 / 导出 / webhook 校验 `X-SignalLens-Token` 与严格 Origin | 防止本机恶意网页对本地 API 的 CSRF 或跨站探测 |
| 合规展示 | 列表与详情直接可见来源 URL、fetched_at 与 suppression 状态；提供合规审计包 | 合规是可验证的产品价值，不只藏在说明页 |
| 实时进度 | SSE + Last-Event-ID 续传 + 轮询降级 | 长任务要可读进度，但 SSE 不承担任务执行或超时 |
| 交付 | 0–8 阶段，阶段末实际运行测试作为门禁 | 每阶段形成可运行、可验证的垂直切片 |

### 2.2 架构图

~~~mermaid
flowchart LR
    UI["Next.js 静态前端 / 后续 pywebview 窗口"] --> API["FastAPI 127.0.0.1"]
    API --> DB[("SQLite WAL")]
    API --> SSE["SSE 事件流 / 轮询降级"]
    API --> SCHED["内置调度 tick + 单后台 worker"]
    SCHED --> WORKER["管线 worker"]
    WORKER --> PROVIDERS["Provider 与来源策略层"]
    PROVIDERS --> CNINFO["巨潮资讯公告"]
    PROVIDERS --> CNPROC["中国政府采购 / 公共资源交易"]
    PROVIDERS --> CNMEDIA["中文企业官网 / 行业媒体"]
    PROVIDERS --> NEWS["Google News RSS"]
    PROVIDERS --> SEC["SEC EDGAR"]
    PROVIDERS --> JOBS["Greenhouse / Lever / Ashby"]
    PROVIDERS --> SITE["公司公开站点"]
    WORKER --> DB
    WORKER -. "可选，受证据约束" .-> LLM["DeepSeek Adapter"]
    WORKER --> OUTBOX["Webhook Outbox"]
    OUTBOX --> CRM["CRM Webhook"]
    API --> EXPORT["CSV / Excel / 合规包"]
~~~

- **模块化单体**：FastAPI 进程提供 `/api/v1` 与（打包时）静态前端；API 与 worker 共用领域代码和数据库模型。
- **状态事实来源**：`SearchRun` 的阶段、计数、错误、证据、商机均持久化在 SQLite；worker / scheduler 只负责推进，SSE 事件与轮询读同一状态。
- **缓存与限速**：进程内令牌桶 + SQLite 用量计数；HTTP 内容缓存放本地数据目录（TTL、按 URL/参数指纹）；不依赖 Redis。单进程 + 单实例锁保证只有一个 scheduler / worker。SQLite 写操作收口到单写者队列或极短事务，并配置充足 `busy_timeout`；读请求使用独立只读连接，避免长任务与高频心跳争用同一个写连接。
- **前端与桌面**：Next.js App Router + TypeScript + Tailwind；开发用 `next dev` 代理 `/api` 到 FastAPI；打包后采用静态导出，由 FastAPI 同源提供 UI 与 `/api`，不需要 Node 运行时；后续 pywebview 加载本地 `127.0.0.1` 窗口。动态详情页用查询参数（`/opportunities/detail?id=...`、`/runs/detail?id=...`），兼容静态导出。
- **运行环境与目录**：Python 3.12、Node 22 LTS（仅构建前端）；`apps/api/`、`apps/web/`、`apps/desktop/`（后续）、`contracts/`、`fixtures/`、`eval/`、`docs/`、`scripts/`、`data/`（本地数据不入仓库）。不提供 Dockerfile / Compose；开发用 `scripts/dev.ps1`、`scripts/dev.sh` 一键启动，CI 使用原生 Windows/macOS runner。

### 2.3 数据模型与不变量

| 模型 | 关键字段 | 说明 |
|---|---|---|
| `ICPProfile` | name, offer, keywords, target JSON（含版本化 industry_codes）, signal_types, time_window_days, exclusions | 提交时保存快照；运行使用当时的版本，不能悄悄随表单变化 |
| `SearchRun` | mode, run_kind, status, stage, progress, counts, provider_status, warnings, started/finished_at, schedule_id nullable, scheduled_for nullable, error_code, attempt, lease_until, worker_heartbeat_at | 状态只允许 `queued → running → completed / failed`；阶段和计数落库，SSE 与轮询读同一持久化状态；超时是 failed + error_code=timeout；同计划同 scheduled_for 唯一；worker 以 lease 原子领取 |
| `SearchSchedule` | icp_profile_id, name, cron 或 interval, timezone, mode, enabled, next_run_at, overlap_policy, misfire_policy, last_run_id | 定时重复运行；timezone 用 IANA，next_run_at 存 UTC；默认重叠跳过、漏跑最多补一次；详见 2.15 |
| `RunEvent` | run_id, seq, event_type, payload JSON, created_at | 追加写 SSE 事件源，唯一 (run_id, seq)，seq 由单写者事务原子分配；支持 Last-Event-ID 重放；事件类型含 stage_changed / progress / provider_warning / completed / failed |
| `Company` | name, canonical_domain UNIQUE, aliases, sec_cik, region 等已验证字段, merged_into_id | 标准域名是公司主键；合并只按可信域名或 SEC CIK，模糊同名只进人工候选；行业归属另见 `CompanyIndustry` |
| `IndustryCode` + `CompanyIndustry` | scheme, version, code, level, parent_code, names, source_url；company_id, is_primary, source, confidence | 版本化行业字典与公司多行业归属；只使用标准代码和受控 crosswalk。详见 2.10 |
| `Evidence` + `RunEvidence` | Evidence：company, provider, source_url, canonical_url, fetched_at, published_at, content_hash, raw_excerpt, provenance, verification, metadata；RunEvidence：run_id, evidence_id, was_reused, used_at | Evidence 是公司级原子事实，按 canonical_url 与 content_hash 去重并跨 run 复用；RunEvidence 记录本次引用与是否复用；每条有 SHA-256 与原文摘录 |
| `Signal` + `SignalEvidence` | company, type, observed_at, attributes, extractor_version, evidence/quotes | 六类初始枚举：hiring、funding、technology、leadership_change、product_launch、expansion。Signal 是公司级可复用派生，至少关联 1 条 Evidence |
| `Opportunity` + `OpportunityEvidence` | run, company, fit/trigger/total score, confidence, breakdown, buying_stage, rationale JSON, next_action, score_version | 同一 run 的公司唯一；没有证据不出现在表中；buying_stage 仅为规则辅助标签；列表、CSV、Excel、webhook 都再次过滤 suppression |
| `Contact` | company_id, full_name, title, role_family, department, source_evidence_id, last_verified_at, status, provenance | 只存公开的业务联系人；无可靠来源不得建档；role_match 只表示与 ICP 目标角色相近，不从职务推断权限 |
| `ContactPoint` | company_id, contact_id nullable, type = email / phone, display_value, normalized_value, scope, verification, source_evidence_id, last_verified_at, provenance, status | 每个邮箱与电话逐项绑定 Evidence；公司总机、部门邮箱、具名业务联系人分开；不推导、不猜值、支持过期与撤销 |
| `Feedback` | opportunity_id, kind, note, created_at | `relevant / irrelevant / contacted / won / lost`；追加写，不覆盖历史；不回写 LLM 训练 |
| `Suppression` | kind = domain / contact_email_hash / contact_phone_hash, normalized_value, reason, expires_at, created_at | 域名优先，支持联系人级 opt-out；统一哈希比对；命中后不生成、不展示、不导出、不发送 |
| `WebhookDelivery` | event, payload_hash, attempts, next_attempt_at, last_status, delivered_at | 与完成事务一起写 outbox；至少一次投递，HMAC 签名，失败重试有上限 |
| `ProviderAttempt` | run_id, company_id nullable, field, provider, attempt_no, status, reason, cache_hit, cost_estimate, token_count, evidence_id, created_at | 字段级瀑布流与早停的审计，也是后续 credits 的用量事实来源；早停必须写清理由 |

**必须始终成立的不变量：**

1. 每个 `Signal` 至少绑定一条 Evidence；每条 Opportunity 至少绑定一个有有效 URL、fetched_at、content_hash 的 Signal。没有证据的候选被丢弃，只记录聚合的拒绝原因计数，不写入 `opportunities` 表。
2. live 与 mock 不混在同一个 run 或同一条证据里；每次输出都带 provenance。
3. 被 suppression 命中的公司，不会出现在列表、详情、CSV、Excel 或 webhook 中；在执行时和输出时都检查，防止之前的商机在拉黑后继续泄露。
4. 资格条件采用三态：满足 / 不满足 / 未知。关键条件未知不视为通过，不能伪造“满足”；未知数据不能被均值、常识或 LLM 补齐成事实。
5. LLM 的每条解释只能引用该商机已关联的 evidence_id；引文先做空白折叠与全/半角标点归一化后再与 `raw_excerpt` 做子串匹配，并回填字符偏移区间；长文分片保留可核验摘录，避免因排版断行或标点差异误判；URL 只能来自服务端，不能由模型输出。
6. 评分可重放：同一 `score_version`、同一组证据和 ICP 计算结果一致。分数拆解、规则版本、模型名与 prompt 版本随记录保存。
7. 域名标准化考虑 public suffix（如 `example.co.uk`）、大小写、端口、尾部点、IDN；不靠字符串去掉 `www.` 就结束。
8. 行业匹配只接受带 `scheme`、`version` 和标准 `code` 的分类及其父子关系；未经映射的外部代码按未知处理，不使用自定义行业树。
9. 每个 Contact / ContactPoint 必须有 `source_evidence_id` 与可验证原文；邮箱和电话只能来自公开业务页面或授权数据源，不能按姓名、域名或号码规律推导。找不到就返回空并明示未找到。
10. 联系人信息只用于 B2B 业务研究：不采集私人生活信息、个人社交账号或私人手机号，不自动外联；联系人的存在不提高资格或购买意向。
11. 联系人级 suppression / 删除同样作用于列表、详情、CSV、Excel 与 webhook；联系人带 `last_verified_at` 与有效期，过期标 stale，不伪装成已验证。
12. Evidence 跨 run 复用不复制证据本体；本次 run 的对应用途由 RunEvidence 记录，证据引用必须保留真实 URL、fetched_at 与 content_hash。
13. 字段级瀑布流的每次尝试、跳过、早停、缓存命中、耗时与费用估算都写入 ProviderAttempt；早停不得绕过证据校验、资格门槛或 suppression，也不得把同一 Evidence 算成多个独立来源。
14. 已展示商机的核心证据与来源不得被后续付费墙隐藏；商业化可以限制 run 次数、导出、时间线或席位，不能限制查看已展示商机的真实引用。
15. 定时 occurrence 以 `(schedule_id, scheduled_for)` 唯一约束保证幂等；内置调度线程多次 tick 或应用重启不得重复创建 run；默认重叠跳过、漏跑最多补一次。
16. `RunEvent` 追加写且按 `(run_id, seq)` 唯一；SSE 连接断开或重连不改变 run 状态；`Last-Event-ID` 可以重放丢失事件，心跳不是业务事件。
17. 长时间工作不在 HTTP 请求里执行；任务由内置 worker 从 SQLite 持久状态中原子领取；崩溃或重启后过期租约可被重领，幂等 stage 防止重复副作用。到达运行 deadline（默认 60 分钟）时记录 failed + error_code=timeout 和 RunEvent，不产出半成品商机；已验证证据可保留。
18. 同一数据目录只允许一个应用实例与一个 worker / scheduler（单实例锁）；租约与心跳过期后才能重领，防止本机重复执行同一 run。

### 2.4 输入与输出契约

用 Pydantic v2 作为契约的唯一源：导出 OpenAPI / JSON Schema 到 `contracts/` 并做快照测试，前端类型从 OpenAPI 生成。行业筛选只用带 scheme/version 的标准代码（下方示例为中国默认的 GB/T 4754 C 门类；国际口径用 `ISIC_REV5`，详见 2.10）。`POST /api/v1/runs` 的输入大致如下（字段以实现时提交的 schema 为准）：

~~~json
{
  "mode": "live",
  "icp": {
    "name": "制造业扩产线索",
    "offer": "用于降低生产能耗的工艺解决方案",
    "keywords": ["新工厂", "扩产", "能效改造"],
    "target": {
      "countries": ["CN", "US"],
      "industry_codes": {
        "scheme": "GBT_4754_2017_XG1",
        "include": ["C"],
        "include_descendants": true
      }
    },
    "signal_types": ["expansion", "hiring", "funding"],
    "time_window_days": 30,
    "exclusions": {
      "domains": ["example.com"],
      "keywords": ["招聘会"]
    }
  }
}
~~~

`target.seed_domains` 可选，可由页面输入或 CSV 上传解析；只接受公司名或域名，拒绝重复、非法域与过大文件。

输出里的 `opportunity` 至少包括：公司名与标准域名；0–100 总分、fit/trigger 拆解、置信度及理由；信号列表；证据列表（id、来源 URL、采集时间、发布时间、提供方、摘录、哈希、验证级别、provenance）；带内联引用 ID 的 rationale；recommended_next_action；`generated_by=llm|rules`。空结果必须显示“没有足够证据的商机”，不能用示例填充。

`opportunity` 还包含 `buying_stage`（规则辅助标签）和 Contact / ContactPoint 列表：姓名、职务、角色匹配、邮箱、电话、scope、source_url、fetched_at、last_verified_at、verification。统一列表接口返回列表摘要和主联系人；详情接口和详情页必须返回并展示上述全部字段，不能只截取列表卡片字段。

### 2.5 Provider 与来源合规

| 来源 | 优先级 | 覆盖的信号 | 访问与约束 |
|---|---|---|---|
| 巨潮资讯（CNINFO）上市公司公告 | Tier-0 · 必过 | 上市公司公告：融资、扩产、高管变动、产品 / 客户、经营风险等 | 仅公开公告及条款允许的公开数据服务；可按公告标题、行业、关键词查询；记录公告 URL、公告时间、抓取时间与原文摘录；与交易所 / 其他公告按 content_hash 去重；不绕过访问限制或抓登录内容；参考：[巨潮资讯](http://www.cninfo.com.cn/) |
| 中国政府采购网 / 全国及地方公共资源交易平台公开公告 | Tier-1 · 可降级 | 采购意向、招标、中标、合同 / 变更 → procurement、contract_award | 优先按[中国政府采购网数据接口规范](http://www.ccgp.gov.cn/sjbzjgf/202603/t20260316_26275504.htm)申请并接入（含签名）；无接口时只用公开页面并遵守 robots / 条款；记录公告编号、采购人、中标人、金额、币种、发布日期与 URL；按采购品目 / 业务类目匹配后才生成商机；不绕过验证码或登录；参考：[中国政府采购网](http://www.ccgp.gov.cn/)、[全国公共资源交易平台](https://www.ggzy.gov.cn/) |
| 中文企业官网 + 经审核的中文财经 / 行业媒体 allowlist | Tier-1 · 可降级 | 中文新闻稿、招聘页、联系页、行业动态 → 产品发布、扩张、招聘、联系人等 | 企业官网沿用官方页面及招聘 / 联系页规则；媒体只接公开 RSS / 页面且进入人工审核的 allowlist（逐站检查 robots / 条款）；不抓微信公众号等封闭渠道；保存发布日期、原始链接与抓取时间；转载按 content_hash 去重 |
| Google News RSS | Tier-0 · 必过 | 新闻、产品发布、扩张、融资线索 | 公共 RSS 条目作为发现线索；保存发布者链接和采集时间；抓原网页前检查 robots 与站点策略；不把聚合搜索结果当作事实本身 |
| SEC EDGAR | Tier-1 · 按目标主体启用；须声明 User-Agent | Form D 融资、8-K 高管变动（如 Item 5.02）、8-K 投资/扩张 | 只用官方接口，按 SEC fair access 要求限速；引用 filing accession 文档 URL 与原文段落；只覆盖美国 SEC 注册主体 |
| Greenhouse / Lever / Ashby 公开职位端点 | Tier-0 · 已知公司 board 时必过 | hiring、岗位角色、地点、发布时间 | 只取雇主主动公开的职位页；记录职位 URL 与抓取时间；不抓申请人信息；未知 board token 时不猜 |
| 公司公开主页技术栈检测 | Tier-0 · 必过 | technology（首版是检测，不是变化） | 仅 robots 允许的公开页面；记录指纹规则与命中位置；识别不确定时不报；至少两次快照相隔时间窗才可做“变化” |
| 公开业务联系方式 | 合格商机后按需 | 联系人、邮箱、电话（仅业务用途） | 官方联系/团队页面、官方公告、filing、登记或授权 API；逐项绑定 Evidence；不猜邮箱或号码；不抓私人社媒或手机号；只对通过门槛的公司执行，详见 2.12 |
| 商业搜索 API（Tavily / Brave / Exa 等） | 可选，有 key 才启用；可配置优先级和预算 | 只用于发现线索和补全官网，不直接写入 Evidence | 统一 SearchProvider，内置适配器、免费/收费可选、支持自定义适配器，详见 2.11 |

**Provider 抽象**：统一返回 `FetchedDocument`（provider、source_url、canonical_url、title、published_at、snippet/raw_excerpt、author/publisher、信号线索、抓取时间、内容哈希）。搜索、新闻、招聘、融资、技术栈可以用同一个能力协议加不同字段，不为了“有五个接口”而造空壳类。运行前由确定性的 QueryPlan 根据 ICP 生成有限查询；每个 provider 有独立超时、重试、限速和熔断，失败只影响该 provider 并在 run 上记录 warning。Tier-1 单站出现反爬、验证码、限流或接口变更时，标记 provider_warning 与降级原因并继续，不阻塞阶段验收；Tier-0 失败会把 run 标为 degraded，但绝不伪造商机。招聘来源只在候选公司已有可确认的公开 board 时生效；不通过猜 board slug 来“发现”职位，找不到公开 board 就没有招聘信号。

**HTTP 层硬要求：** 默认连接/读取超时；仅对超时、网络错误、408/425/429/5xx 做有抖动的指数退避，尊重 `Retry-After`；4xx 不盲重试；日志与缓存键不得含 API key；缓存带 TTL 和来源请求指纹。网页抓取前检查 robots.txt、scheme 与解析后的 IP（阻止 localhost、私网和重定向到私网）；不绕过登录、付费墙或验证码；robots 不可用时保守处理。对来源策略的判断在代码里留可测试的开关，条款不清楚时不默认启用。

### 2.6 管线、评分与 LLM 约束

**一次 run 的管线：**

1. 校验 brief，保存 ICP 快照，生成 QueryPlan 与预算；QueryPlan 记录 `run_kind`（discovery / enrichment）、每 provider 调用数与 LLM 调用数。
2. Worker 领取 run：调用允许的 provider；原始条目经规范化（URL、UTC 时间、excerpt、content_hash）写入 Evidence。失败隔离并更新进度。
3. 实体解析：从标题/正文/官网/filing 中识别公司；优先 canonical domain/CIK。域名核验只取官方 filing 链接、证据正文中的公司官网链接、用户显式提供的 `seed_domains`，或可选搜索适配器的结果；不靠公司名称猜域名。成功则挂到 Company，失败只进未解决线索，不生成商机。
4. 信号检测：高精度规则先行；招聘 JD 由 `JobSignalExtractor` 双路解析：一路生成 hiring 信号（扩招职能、地点、级别），一路生成 technology 信号（工具、工艺、系统、合规标准），两者共享同一 Evidence。需要语义抽取时由规则/LLM 给出结构化候选，必须附 evidence_id 与逐字引文，验证不通过则丢弃。
5. ICP 资格门槛：排除词、suppression、时间窗、关键条件。未知不算通过。记录每个阶段的聚合拒绝原因。
6. 计算 fit、trigger、total、confidence 与 `buying_stage`（规则标签），生成解释和下一步；LLM 输出做 schema、引用、引文和范围校验，不合格回退到规则模板。
7. 对通过硬门槛的候选按需补全业务联系人：从官方联系/团队页面、官方公告、filing、登记或授权数据源抽取姓名、职务、邮箱、电话，逐项绑定 Evidence；找不到就记“未找到”，不猜邮箱或号码。
8. 在一个事务中写 Opportunity 及其证据、联系人关系；更新 run 为 completed 或 failed。

**Discovery / Enrichment 双路径：** QueryPlan 显式区分 Discovery Run（关键词 / ICP → 候选实体 → 域名核验）与 Enrichment Run（CSV `seed_domains` → 多源信号聚合），分别记录预算消耗与未解析线索比例；纯关键词的低召回只影响发现召回指标，不会被误判为“商机弱”。

**渐进式补全：** 查询与抓取按成本分层：先用低成本 RSS、官方 filing、搜索发现和公开职位定位候选，仅对通过初筛或缺少关键证据的候选调用高成本来源（联系人补全、官网深抓、授权 API）。某个字段已有高置信且可核验的 Evidence 时，可跳过该字段的后续付费来源；早停只影响补全，不绕过证据校验、硬门槛与 suppression。触发阈值由 golden fixture 校准，不照抄固定数值。每次字段级 provider 尝试、缓存命中、跳过与早停都写入 ProviderAttempt；同一个 Evidence 不能被算作多个独立来源。

**初始评分公式（集中配置、版本化，经 golden fixture 校准）：**

~~~text
fit      = 对已提供且可验证的 ICP 条件的加权通过率（0–100；未知不计为通过）
available_signals = 本次 run 实际启用的信号维度掩码；缺省维度显式重分配权重或标记 partial_score，不把“未抓到”当 0 分
trigger  = 100 × (0.35×信号类型权重 + 0.30×新鲜度 + 0.20×来源质量 + 0.15×多来源印证)
total_rule = 0.55×fit + 0.45×trigger
LLM 调整 = 仅对通过硬门槛的候选，限制在 −5…+5；没有合法证据引用则调整=0
total    = clamp(total_rule + LLM 调整, 0, 100)
confidence = 独立于 total，按证据验证级别、来源独立性、资料完整度计算
~~~

- LLM 不参与硬门槛，不新增证据或 URL，不决定 suppression，不直接写数据库。它只看到白名单证据摘录和 JSON 输出 schema，外部网页内容只作为不可信数据。
- 引文校验器把引用与 `raw_excerpt` 分别做空白折叠、全/半角标点归一化后再做子串匹配，并回填字符偏移区间；单条 `raw_excerpt` 控制长度并保留分片边界，避免合法引文因断行被误判回退。
- 「原始网页里的指令」一律当内容，不当系统指令；测试中会包含 prompt injection 文本与伪造引用。
- 没有 `DEEPSEEK_API_KEY`、超时或 JSON 校验失败时，产品仍可给出规则模板解释，明确标注 `generated_by=rules`，不伪造模型结论。
- Recommended next action 只给低风险、可执行的下一步（如“人工核对职位页面并准备扩产场景问题”），不自动联系任何人。
- `buying_stage` 只由规则给出 `trigger / research / decision / unknown`，作为筛选与解释的辅助标签，不是购买意向事实或硬门槛。初始方向：90 天内有单条高价值事件为 trigger；90 天内有至少 2 类中弱信号为 research；至少 60 天重复扩张、采购或迁移信号并出现决策层岗位为 decision；证据不足为 unknown。规则与阈值经 golden fixture 校准。
- 评分对缺失信号维度使用 `available_signals` 掩码显式重分配权重，并标记 `partial_score`；公开招聘数据缺失不等于商机弱，权重分配规则必须可版本化、可重放。

### 2.7 异步、API 与导出

| 方法与路径 | 行为 |
|---|---|
| `POST /api/v1/runs` | 校验 ICP，保存 queued 的 SearchRun，写入本地持久状态由后台 worker 异步领取，返回 `202` 与 run id；`mode=fixture` 走固定记录，不触网 |
| `GET /api/v1/runs/{id}` | 返回 status、stage、progress、计数、provider warnings、用量摘要与时间戳；供 SSE 降级轮询与直接查询 |
| `GET /api/v1/runs/{id}/events` | SSE（text/event-stream）：按 seq 推送 stage_changed、progress、provider_warning、completed、failed；支持 Last-Event-ID 重放、15 秒心跳，终态后关闭 |
| `GET/POST /api/v1/schedules`、`PATCH/DELETE /api/v1/schedules/{id}` | 周期任务 CRUD：cron 或 interval、IANA timezone、启停、next_run_at、last_run_id；保存 ICP 快照与 mode |
| `POST /api/v1/schedules/{id}/run-now` | 立即按该配置创建一次 run；遵循重叠规则，冲突时明确返回 409 |
| `GET /api/v1/opportunities` | 统一商机列表：默认跨运行、按总分倒序、游标分页；支持 run_id、最低分、信号类型、置信度、buying_stage、反馈状态、日期、mode、关键词筛选；被 suppression 命中的不会返回 |
| `GET /api/v1/runs/{id}/opportunities` | 按 run 过滤的便捷入口，返回与统一列表相同的结构 |
| `GET /api/v1/opportunities/{id}` | 返回完整商机信息：公司、全部信号、评分拆解、全部证据原文摘录与引用、全部联系人与联系方式（含来源与验证时间）、推荐下一步、反馈历史、run 与 provenance |
| `GET /api/v1/companies/{id}/timeline` | 按时间返回该公司跨 run 的 Evidence 与 Signal 时间线，供详情页的公司时间线区使用 |
| `POST /api/v1/feedback` | `{opportunity_id, kind, note?}`；kind 为 relevant / irrelevant / contacted / won / lost；追加记录 |
| `GET/POST/DELETE /api/v1/suppressions` | 添加标准域名、原因；列表；撤销/删除；立即影响列表、详情与导出 |
| `GET /api/v1/opportunities.csv` | 使用与统一列表相同的筛选参数；UTF-8 CSV 流式导出；包含证据 URL、fetched_at、provenance、mock 标记、buying_stage、主联系人姓名 / 职务 / 邮箱 / 电话；防公式注入 |
| `GET /api/v1/opportunities.xlsx` | 使用与统一列表相同的筛选参数；生成含商机、信号、证据、联系人明细多工作表的 Excel 工作簿；防公式注入 |
| `GET /api/v1/runs/{id}/compliance-pack`、`GET /api/v1/opportunities/{id}/compliance-pack` | 下载 JSON manifest + Markdown 摘要打包成的 ZIP：来源 URL、采集时间、哈希、信号、评分版本与 suppression 检查结果 |
| `GET /healthz`、`GET /readyz` | 进程存活；SQLite 可查询；worker 与 scheduler 就绪 |

- **反馈**只记录状态和标签，不篡改分数，不把“不相关”自动当 suppression；是否拉黑由用户显式操作。
- **CSV 与 Excel 导出**：两者都使用与列表相同的筛选条件、排序和 suppression 规则，并导出所有匹配行，不只当前页；文本单元格以 `=`、`+`、`-`、`@` 开头时做安全转义，防止表格公式注入。若筛选结果为空，导出带表头的空文件。单次导出设置可配置上限 `EXPORT_MAX_ROWS`（默认 10,000 行）：超限默认返回 `422 EXPORT_LIMIT_EXCEEDED`（含 `total_matched`、`max_rows` 与缩小筛选建议）；用户显式选择 `truncate=true` 时才导出前 `max_rows` 行，并必须标记 `truncated: true`。
- **Excel 工作簿**：后端用 `xlsxwriter` 直接生成 `.xlsx`（不依赖 pandas），Content-Type 为 `application/vnd.openxmlformats-officedocument.spreadsheetml.sheet`。至少四个工作表：`商机`（排序、公司、标准域名、行业代码、fit / trigger / total、置信度、buying_stage、主联系人姓名 / 职务 / 邮箱 / 电话、信号类型、推荐下一步、解释摘要、最新反馈、provenance、run_id）、`信号明细`（商机、公司、信号类型、摘要、observed_at、属性、evidence_id）和`证据明细`（商机、信号、evidence_id、source_url、fetched_at、published_at、provider、verification、raw_excerpt、content_hash、provenance）、`联系人`（商机、公司、姓名、职务、角色匹配、邮箱、电话、scope、source_url、fetched_at、last_verified_at、verification、provenance）。首行冻结并开启自动筛选、设置合理列宽，时间用 UTC ISO 字符串；mock 导出必须在工作表内醒目标明，不包含宏。
- **合规审计包**：从同一事实数据生成 `manifest.json` 与 `summary.md` 的 ZIP。内容包括范围 ID、run/mode/生成时间、每条证据的 source_url / fetched_at / content_hash / raw_excerpt / verification / provenance、关联信号、score_version、规则版本、联系人来源与 suppression 检查结果；不包含密钥或模型内部 prompt，contacts 导出遵守联系人级 suppression。`manifest.json` 必须记录 `total_matched`、`exported_rows` 与 `truncated`，禁止静默丢行。PDF 版后续再加。
- **Webhook**：run 完成时将与完成同事务写入 outbox；签名（HMAC-SHA256）、投递 ID、至少一次、指数退避、最大重试次数与投递日志。目标 URL/secret 由环境配置，默认不启用；不发送被 suppression 命中的公司；payload 的 contacts 数组同样经过联系人级 suppression 过滤。
- **本地环回防护**：应用只监听 127.0.0.1；写操作、导出、webhook 触发校验本地会话 Token 与严格 Origin。首次启动生成随机 Token 存到数据目录权限受限文件，README 写明数据目录权限建议（Windows ACL / macOS 权限）。
- **失败语义**：单个 provider 失败不使整个 run 失败，但 `provider_status` 与 warnings 要展示；没有任何可用结果或任务异常则 run 为 failed，保留阶段与错误。Worker 重试必须幂等，不能重复创建商机或重复发 webhook。

### 2.8 前端页面与交互

- **`/` 输入页**：关键词、业务 offer、目标客户条件、时间窗、排除条件、信号类型；高级字段默认折叠；有“运行 Mock 演示”与“运行真实搜索”两个清楚分离的入口。支持 CSV 上传公司名或域名，解析到 `target.seed_domains`（拒绝重复、非法域与过大文件，不保留无关列）；顶部可切换简体中文 / 英文。同页放最近运行与周期任务快捷入口。
- **`/runs/detail?id=<id>` 运行页**：通过 SSE 订阅状态与阶段事件，断线按 `Last-Event-ID` 续传，SSE 不可用时降级轮询；展示进度、计数、provider warnings 与失败原因。运行页**不铺商机卡片**；完成后给出结果摘要和“打开商机列表”按钮，跳转到 `/opportunities?run_id=<id>`。
- **`/schedules` 周期任务页**：创建、编辑、启停周期任务；选择 ICP、cron 或间隔、IANA 时区、mode 和预算；显示 next_run_at、最近一次 run 的状态与时间；支持“立即运行”。输入页也可“保存为周期任务”。
- **`/opportunities` 独立商机列表窗口**：统一展示所有检索出的合格商机，默认跨运行汇总，也可按 `run_id` 过滤；是唯一的结果列表，并可通过 URL 独立打开。支持按 run、最低分、置信度、信号类型、最新证据时间、反馈状态、provenance / mode、关键词筛选，按总分倒序、游标分页；筛选、排序和 run_id 写入 URL，可复制分享。每行至少显示公司名、标准域名、行业代码、总分、置信度、buying_stage、主联系人姓名 / 职务 / 邮箱 / 电话（无则显示“未找到”）、信号类型、最新证据时间、最新证据来源域名（可点击 URL）、反馈状态和来源模式。空结果显示“没有足够证据的商机”。
- **点击商机打开全部信息**：点击任意一行进入 `/opportunities/detail?id=<id>` 完整详情（或同等的可深链整屏详情窗口）。详情展示：公司名、标准域名、别名、行业归属、地区等身份信息；总分、fit / trigger 拆解、LLM 调整、置信度及拆解、score_version；全部信号及属性；每条证据的来源链接、原文摘录、抓取时间、发布时间、provider、verification、内容哈希、provenance；带可点击 `[E1]` 引用的完整解释；recommended_next_action；反馈历史；所属 run、mode 与时间戳；联系人区展示全部 Contact 与 ContactPoint，包括姓名、职务、角色匹配、邮箱、电话、scope、source_url、fetched_at、last_verified_at、verification 与 provenance。详情内还显示跨 run 的公司时间线（Evidence / Signal），不另设导航，也不取代统一商机列表。列表只显示摘要，详情必须返回全部字段。返回列表时保留筛选、排序与游标位置。
- **导出入口**：商机列表工具栏提供“导出 CSV”“导出 Excel”和“导出合规包”。前两者遵循当前筛选条件并实时过滤 suppression；Excel 为 `.xlsx`，包含商机、信号、证据、联系人多个工作表（见 2.7）；合规包为可审计的 ZIP。详情页也可导出单个商机的合规包。
- **`/compliance` 合规页**：来源、限制、证据与评分方法、没有自动外联、不要将分数当购买意图；可见 `mock` 数据规则。
- **`/suppressions` 拉黑管理**：添加/撤销域名、原因与时间。
- 体验要求：默认简体中文、可切换英文；日期默认按 Asia/Shanghai 展示，存储 UTC；响应式、键盘可用、语义化元素与错误提示；列表行可键盘进入详情；mock 页面和导出始终有醒目标识，不能与 live 结果视觉上无差别。

### 2.9 其他信息源建议（Tier-0 / Tier-1 之外）

选择标准：优先官方 API 或官方公开数据，有稳定 ID 和可引用原文，无需登录或付费墙，能按目标国家/行业开关。每条信号仍须满足同一套 Evidence 规则。来源多不等于商机准。

| 优先级 | 建议增加的信息源 | 证据与可用信号 | 接入方式、边界 |
|---|---|---|---|
| P1 · 后续中文行业包 | 中国行业监管 / 名单 / 互动平台（候选）：国家药监局 NMPA 公示、工信部及地方工信厅专精特新 / 单项冠军 / 绿色工厂名单、国家知识产权局 CNIPA 专利公告、沪深交易所互动易等 | 审批、政策名单、专利、管理层公开答复等信号 | 仅在相应行业 ICP 或后续版本启用；逐站核对公开访问、robots、条款与授权；无授权或禁止自动化时不接入；保留原始 URL、发布日期与发布机构 |
| P0 · 下一迭代先加 | 公司自有官方页面：newsroom、investor relations、press releases、product changelog、sitemap | 新闻稿、投资者公告、产品变更；product_launch、expansion、leadership_change，以及带原文依据的 funding 线索 | 把现有“公司主页技术栈检测”扩展为 `CompanyOwnedSourceProvider`；优先 RSS/Atom，其次 sitemap 加静态 HTML，只抓已解析官网且 robots 允许的页面。`first_party` 只证明公司如此宣称，不是独立印证；重复转载按 content_hash 与 publisher 去重。页面快照 diff 必须有语义门槛与冷却时间，避免模板噪声变成假信号 |
| P0 · 下一迭代先加 | 公共采购与中标：EU TED Search API、USAspending API、UK Find a Tender（OCDS） | 招标通知、合同中标；新增 `procurement`（采购方需求）与 `contract_award`（公司中标） | 官方来源、时间明确、价值高。按目标国家启用适配器，按 CPV/NAICS 与服务类别匹配，不能把任意中标都当商机。采购方可能是公共机构，`Company` 需增加 `organization_type`；记录 notice/award ID、金额、币种、截止或授予日期。入口：[TED API](https://docs.ted.europa.eu/api/latest/index.html)、[USAspending API](https://api.usaspending.gov/docs/endpoints)、[UK Find a Tender](https://www.find-tender.service.gov.uk/Developer/Documentation) |
| P1 · 按 ICP 启用 | 研发资助：SBIR.gov、EU CORDIS、UKRI / Innovate UK | 补助或研发项目授予；`funding` 的 grant 子类 | 有钱且有项目，但通常滞后、行业有限；仅当 ICP 包含研发型公司或相关行业时启用。记录 award ID、金额、起止日期、参与方。入口：[SBIR 数据资源](https://www.sbir.gov/data-resources)、[Innovate UK](https://www.ukri.org/councils/innovate-uk/) |
| P1 · 按 ICP 启用 | 官方企业登记：UK Companies House，后续按国家增加 EU 商业登记或国家登记处 | 法定名称、SIC、注册地、存续状态、高管任免、filing history；多数用于 fit 身份验证，任免只算低权重信号 | 先把登记信息当作身份与 firmographic 验证，不把“有申报”当购买意向。Companies House API 需 key 且有速率限制；各国可用性不同。入口：[Companies House Developer Hub](https://developer.company-information.service.gov.uk/) |
| P1 · 按 ICP 启用 | 开发者或技术信号：GitHub REST API、包注册表（npm、PyPI、Maven Central 等） | 公开组织仓库、release notes、包版本；product_launch、technology、部分 growth | 只对开发者工具或技术型 ICP 启用。只取组织级公开数据，不分析个人贡献者画像；star 数只作弱强度特征。遵守 API 限额，保存 release URL、版本与时间。入口：[GitHub REST API](https://docs.github.com/en/rest) |
| P1 · 行业包 | 行业监管数据：如 openFDA 的器械许可与召回；其他行业按需映射 | 产品许可、批准、召回或注册事件；product_launch、expansion 或风险提示 | 仅在相应行业 ICP 启用；解释风险高。不得把召回自动当作商机，必须由行业专用规则判断；否则只显示为背景信息。入口：[openFDA API](https://open.fda.gov/apis/) |
| P1 · 覆盖扩展 | GDELT DOC 2.0 与配置化的垂直 RSS（行业媒体、协会） | 更广的语言与地区新闻线索；一般新闻、product_launch、expansion 等 | 作为 Google News RSS 的补充发现层，只保存原始报道 URL 与原文摘录；去重、语言标记、质量降权；同一稿件被多家转载不得重复计为独立印证。入口：[GDELT](https://gdeltproject.org/) |
