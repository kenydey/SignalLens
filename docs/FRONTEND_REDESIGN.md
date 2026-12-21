# SignalLens 前端重设计方案（v1.0）

> **实施状态（2026-12-21）**：阶段 0–3 主体已落地（commit 见 git log）：设计 tokens 与 AppShell、三栏商机工作台 + 证据抽屉、质量面板、深链详情页、工作台首页、运行步骤条、运行列表、后端 facets 与列表扩展字段、signal evidence_refs。
> **第四轮接线补齐（2026-12-21）**：详情页接入公司时间线 `GET /companies/{id}/timeline`（跨运行 signals+evidences 时间线）；AppShell 侧栏接入 `/healthz` + `/readyz` 探针（30s 轮询，状态点：在线/降级/离线，title 显示 readyz JSON；dev 代理新增 /healthz、/readyz 重写）；运行记录页新增「导出全部 CSV / Excel」（不带 run_id，跨运行全量导出）。
> **第三轮补齐（2026-12-21）**：反馈回读（GET /feedback + 详情 feedback 数组，抽屉/详情回显历史反馈）；运行取消/重试（POST /runs/{id}/cancel 协作式取消、POST /runs/{id}/retry 基于同 ICP 新建 run；SSE 具名事件监听修复）；工作台运行中 3s 轮询自动刷新；GET /runs 分页 + /runs 页面分页控件；合规页接入 /capabilities 能力声明。
> **第二轮打磨（2026-12-21）**：schedules / suppressions / compliance / tools 逐页重写为设计系统组件（双语）；英文模式 UI 文案审计通过（剩余中文均为后端数据）；移动端断点调优（列表优先于筛选栏、抽屉全宽 overlay、顶栏搜索自适应）；筛选/排序/分页全部下沉后端（GET /opportunities 支持 stage、signals、min_score、q、sort、order、offset、limit，返回 total 与 next_offset）。**未打包**（遵守 AGENTS.md）。

> 输入依据：附件两张参考图（SignalLens Frontend Concept、Clay 工作台截图）、现有 apps/web 代码、docs/DEVELOPMENT_PLAN.md 产品不变量、docs/REFERENCE_REVIEW.md。
> 本文是**设计方案**（视觉 + 交互 + 组件 + 数据映射 + 分阶段实施），不含打包动作（遵循 AGENTS.md 的打包禁令）。

---

## 0. 一页摘要

**设计命题：把「见微 · SignalLens」从可用的内部工具，升级为有 Clay 级表面工艺的「证据工作台」。**

三句话：

1. **布局学概念图**：三栏工作台 —— 左 ICP 与筛选、中商机列表、右证据与理由抽屉；顶部是 Run 上下文条。
2. **工艺学 Clay**：冷调浅灰蓝画布、纯白卡片、细边框、大留白、单一墨绿主按钮、三态小徽章、环形质量分析、流程步骤条。
3. **灵魂是 SignalLens**：证据优先、可解释、本地私有。参考图里与不变量冲突的部分（私人手机号、个人邮箱、空口 Verified、Hunter accuracy 97.15%）**一律不照搬**，换成真实字段与可诚实计算的指标。

设计关键词：**冷静、精密、克制、编辑感**。品牌「见微」的镜头隐喻贯穿在 icon（同心透镜）、焦点高亮、微弱蓝绿渐变里，但不做花哨插画。

---

## 1. 参考图拆解

### 1.1 SignalLens Frontend Concept —— 要落地的 8 个要点

| # | 概念图元素 | 采用方式 |
|---|---|---|
| 1 | 三栏布局：左筛选 280px / 中列表自适应 / 右证据抽屉 ~420px | 直接采用为 /opportunities 主界面 |
| 2 | 顶部 Run 上下文条：Run 标题 + 完成时间 + 计数 + 导出行 | 采用；标题用 ICP 名、计数取 run.counts（opportunities / evidences / unresolved_leads） |
| 3 | 蓝色分数胶囊（89/82/78…）+ Fit / Trigger 小字副行 | 采用；颜色改为按分数档位（见 §4.5），数字用 tabular-nums |
| 4 | 阶段徽章（Decision / Research / Trigger）+ 信号 chips（Hiring · Expansion · Procurement） | 采用；取值严格来自 buying_stage 与 signal_types |
| 5 | 信号小图标（Hiring / Expansion…） | 采用；signal_type → 线性小图标映射 |
| 6 | 联系人摘要：「姓名 · 职务」「公开邮箱」「N Sources · 日期」、Feedback 状态 | 采用，但只显示后端 contacts / main_contact 里真实存在的公开业务联系方式 |
| 7 | 右栏证据卡：[E1] 标题、来源域名、日期、摘录、高亮、Source / Content Hash / Fetched | 采用为右栏核心组件；摘录高亮用原文命中区间（signal.quote / evidence.raw_excerpt） |
| 8 | 左栏 ICP Brief 卡、分数滑杆、Buying Stage 复选、Signal Types 复选、Time Window、Suppression 常驻 | 采用；计数需要后端 facets（见 §8），无则先不显示计数 |

### 1.2 概念图中必须修正的三处（与不变量冲突）

1. **隐私**：概念图出现「138****8890」手机号与个人 Gmail 风格邮箱。SignalLens 只展示**公开业务联系方式**（公开页面/公告中出现的 business email、公开电话）；缺失即「未找到」，不猜、不放私人手机号。若 main_contact 为 null，列表联系人列显示灰字「未找到公开联系人」。
2. **诚实徽章**：概念图写「Verified Contact / Verified via Official Announcement」。UI 不硬编码「Verified」，而是渲染后端 verification / provenance 的真实取值，并配来源链接可点开核对；没有对应取值时显示中性「有来源」。
3. **Live 标识**：用 run.mode 真实值。live 用墨绿小圆点「真实搜索」；fixture 用琥珀「演示数据」，避免演示数据被当作真实商机。

### 1.3 Clay —— 可迁移的 6 个系统级资产（与不可迁移项）

| Clay 元素 | SignalLens 转译 | 数据来源 |
|---|---|---|
| Input → Enrich → Validate → Analyze 步骤条 | Run 阶段条：检索 → 抓取 → 抽信号 → 证据 → 评分 → 产出 | run.stage / run.events（SSE） |
| 三态小徽章（Found 绿 / Not found 灰 / Uncertain 琥珀） | ① Buying Stage 四态：Trigger 琥珀、Research 蓝、Decision 紫、Unknown 灰；② 联系人三态：已找到公开邮箱 / 仅公开电话 / 未找到 | buying_stage；contacts.points；main_contact |
| Quality analysis：大数字 + 环形图 + 图例计数 + 脚注 | 「证据质量」面板：可诚实计算的指标（见 §6.1） | facets / run counts / dimension_scores |
| 顶栏全局搜索 | 商机全局搜索框（Cmd/Ctrl+K → /opportunities?q=） | list API 的 q |
| 浅灰蓝画布 + 白卡 + 深绿主按钮 + 充足留白 | 直接吸收为视觉 tokens（§4） | — |
| 徽章聚合计数（5 enriched / 2 missing / 1 uncertain） | 阶段、信号、联系状态聚合计数 | 需 facets API（§8） |

**不可迁移**：Hunter accuracy 97.15% 这类「准确率」——SignalLens 没有可计算它的真实数据来源，编造即失信；改为 confidence 分布、partial_score 比例、六维 available 覆盖率、证据/信号数等真实指标。Clay 的「Enrich contacts · 找人邮箱」的补全主义语义、Clay logo/插画/头像也不采用。

---

## 2. 现状盘点（基于 apps/web 代码）

**技术栈**：Next.js App Router（静态导出）+ TypeScript + React 客户端组件；唯一全局样式表 app/globals.css（约 40 行，CSS 变量 + 基础类）；共享组件只有 StatusBadge、ScoreBar、LangSwitch；i18n 为 app/lib/i18n.tsx 的中英字典 + Context；api.ts 提供 apiGet / apiSend / downloadFile / getToken（本地 bootstrap token 存 localStorage）。**没有 Tailwind、没有组件库、没有图标库**。

| 路由 | 现状 | 主要问题 |
|---|---|---|
| / | 新建运行表单 + 最近运行 | 十个原生控件平铺；模式/行业/信号选择没有分组与解释 |
| /opportunities | 基础表格（总分/Fit/Trigger/置信度/公司/域名/阶段/联系人）+ run_id 与 q 输入框 + 导出按钮 | 无筛选、无选中态、无证据抽屉；信息展示为裸数字；联系人三列拼接容易露出敏感信息 |
| /opportunities/detail | 卡片堆叠：分数 kv、六维 kv、解释、信号 pills、证据 pre、联系人列表、反馈 | 无主次、无叙事；证据与信号割裂；操作按钮散落 |
| /runs/detail | 运行状态与进度 | 无流程可视化，未体现 Clay 步骤条气质 |
| /schedules、/suppressions、/compliance | 功能页 | 样式原始、缺空态/确认 |
| /tools/health、/tools/sitemap | 后加的 JSON 结果工具页 | 仅调试可用，非产品化 |

**可用数据字段（来自 api.ts 与 routes.py）**

- 列表项 OpportunityItem：id, company_id, company_name, domain, total_score, fit_score, trigger_score, confidence, buying_stage, partial_score, generated_by, main_contact{name,title,email,phone}。
- 详情 OpportunityDetail：company{id,name,domain}、scores{total,fit,trigger,confidence,partial_score,score_version}、buying_stage、dimension_scores（六维 {score,max,reasons,available}）、rationale、recommended_next_action、evidences[{id,source_url,fetched_at,content_hash,raw_excerpt,verification,provenance}]、signals[{id,signal_type,published_at,attributes}]、contacts[{name,title,verification,is_stale,source_url,points[{kind,value,scope,source_url,fetched_at}]}]。
- 运行 SearchRun：id, mode, run_kind, status, stage, progress, counts{opportunities,evidences,unresolved_leads}, warnings[], provider_status, error_code, 时间戳。事件流 /runs/{id}/events（SSE：stage_changed 等）。公司时间线 /companies/{id}/timeline。
- 其他：/industry-codes（标准码检索）、/capabilities、/schedules、/suppressions、/feedback、/website-health、/sitemap、导出 CSV/XLSX/compliance-pack。

**差距清单**：视觉原始；无三栏工作台；无筛选与状态聚合；详情缺叙事层级；i18n 覆盖不全（大量硬编码中文）；无 skeleton/空态体系；无响应式；无质量分析面板；运行无步骤条。

---

## 3. 设计原则

1. **证据在前（Provenance-first）**：每个分数、信号、联系人都能在 2 次点击内回到原文与来源链接。
2. **克制用色**：一屏只有一个主色按钮（墨绿）；颜色只用于表达状态与语义，绝不装饰。
3. **呼吸与秩序**：8pt 网格；卡片留白 20–24px；一屏信息密度高但不挤。
4. **编辑感排版**：小号大写小节标签（11px、字距 0.08em、ink3）；数字全部 tabular-nums；哈希用等宽。
5. **双语对称**：所有新增文案同时写 zh/en 到 i18n 字典，不再硬编码中文。
6. **本地感**：侧栏底部常驻「本地 SQLite · 数据不出机」chip；不出现账号头像/团队/云同步等不存在的概念。
7. **诚实空态**：没有就是「未找到」，不填占位假数据；空状态给出下一步建议。


---

## 4. 设计 Token（落地为 app/styles/tokens.css）

### 4.1 色彩

~~~css
:root {
  color-scheme: light;
  /* canvas & surface —— 冷调浅灰蓝画布，取自 Clay 气质 */
  --sl-canvas: #F4F7FB;
  --sl-surface: #FFFFFF;
  --sl-surface-2: #F8FAFC;
  --sl-border: #E4E9F0;
  --sl-border-strong: #D3DAE4;
  /* ink */
  --sl-ink: #0F1B2D;
  --sl-ink-2: #3D4B60;
  --sl-ink-3: #6B7A90;
  --sl-ink-4: #93A0B3;
  /* brand —— 单一深墨绿主按钮 */
  --sl-brand: #0B6E63;
  --sl-brand-hover: #095A51;
  --sl-brand-soft: #E6F4F1;
  /* info / link */
  --sl-info: #2563EB;
  --sl-info-soft: #E8F0FE;
  /* semantic bg / ink */
  --sl-ok-bg: #E3F7EC;      --sl-ok-ink: #0E7A55;
  --sl-warn-bg: #FEF3D6;    --sl-warn-ink: #9A6B00;
  --sl-err-bg: #FDE8E8;     --sl-err-ink: #C03636;
  --sl-violet-bg: #EEEAFB;  --sl-violet-ink: #5B49C7;
  --sl-neutral-bg: #EEF2F7; --sl-neutral-ink: #64748B;
  /* focus ring */
  --sl-ring: 0 0 0 3px rgba(11, 110, 99, .22);
  /* radii */
  --sl-radius-card: 14px;
  --sl-radius-control: 10px;
  --sl-radius-pill: 999px;
  /* shadows */
  --sl-shadow-card: 0 1px 2px rgba(15,27,45,.04);
  --sl-shadow-pop: 0 12px 32px -16px rgba(15,27,45,.18);
}
~~~

### 4.2 间距、圆角、阴影

- 圆角：卡片 14px；按钮/输入 10px；胶囊 999px；小徽章 8px。
- 阴影：卡片 0 1px 2px rgba(15,27,45,.04)；浮层/抽屉 0 12px 32px -16px rgba(15,27,45,.18)；不叠重阴影。
- 间距标尺：4 / 8 / 12 / 16 / 20 / 24 / 32 / 40；页面左右 padding 24；卡片 padding 20–24；表格行高 64–72px。
- 断点：≥1440 三栏；1200–1440 左栏收窄到 240、右栏 380；≤1180 右栏改 overlay 抽屉；≤900 侧栏折叠为顶栏汉堡、三栏变单栏。

### 4.3 字体

- 字族：ui-sans-serif, "Segoe UI", "PingFang SC", "Microsoft YaHei", sans-serif；等宽：ui-monospace, "Cascadia Mono", Consolas。
- 字号：display 28/700；h1 22/650；h2 17/650；body 14/1.55；caption 12.5；micro-label 11/600 大写 字距 .08em。
- 所有数字（分数、计数、日期、哈希）加 font-variant-numeric: tabular-nums。

### 4.4 动效

- 标准时长 160ms，缓动 cubic-bezier(.2,.8,.2,1)；仅用于 hover、抽屉滑入、徽章切换；尊重 prefers-reduced-motion。

### 4.5 分数 → 颜色档位（统一规则）

| 分数 | 颜色 | 语义 |
|---|---|---|
| ≥ 85 | 深墨绿实心白字 | 强信号 |
| 70–84 | 蓝（ink #1D4ED8 / bg #E8F0FE） | 值得跟进 |
| 55–69 | 琥珀（ink #9A6B00 / bg #FEF3D6） | 待观察 |
| < 55 或 null | 中性灰 | 弱 / 无分 |

阶段徽章：Trigger = 琥珀；Research = 蓝；Decision = 紫；Unknown = 灰。取值来自 buying_stage，前端只做枚举映射与兜底，不编造。

---

## 5. 信息架构与 AppShell

**布局**：左侧固定 216px 侧栏（Clay 式）+ 右侧内容区（背景 canvas）。移动端（≤900）侧栏折叠为顶栏 + 抽屉。

- 品牌区：同心透镜 icon + 见微 · SignalLens，副标题「见微知著 · See the signal」。
- 导航（icon + 文本）：工作台（/）、商机（/opportunities）、运行记录（/runs）、周期任务（/schedules）、工具（/tools/health、/tools/sitemap）、拉黑名单（/suppressions）、合规说明（/compliance）。
- 侧栏底部：本地数据徽章「本地 SQLite · 数据不出机」+ LangSwitch。
- 顶栏（内容区上方）：面包屑 / Run 上下文（仅在商机关联页）+ 全局搜索（Cmd/Ctrl+K 聚焦，回车跳 /opportunities?q=）+ 主按钮。

**路由与 URL 状态**

- /opportunities?run_id=&q=&stage=&signal=&min_score=&sort=&dir=&id=
  - id 为当前选中商机 → 右栏装载 /opportunities/detail?id=；可复制分享（本地应用内深链）。
- /opportunities/detail?id=（保留，完整详情 + 移动端落地）
- /runs（新增列表页）+ /runs/detail?id=（保留路径）
- /、/schedules、/suppressions、/compliance、/tools/health、/tools/sitemap：保留并统一外观。

---

## 6. 页面蓝图

### 6.1 /opportunities —— 商机工作台（核心）

~~~text
┌───────────┬──────────────────────────────────────────────────────────────────────────────┐
│ 见微 lens │  ← 运行   Run #124 · 制造业扩产与能效改造线索   ● 真实搜索 · 已完成 2 分钟前  │
│           │  92 公司 · 36 证据 · 14 商机      [导出 CSV/Excel ▾] [合规审计包] [+ 新建运行] │
│ ▸ 工作台  ├──────────────────┬────────────────────────────────────┬──────────────────────┤
│ ▸ 商机    │ ICP Brief        │ 商机 14 家        [筛选 chips ×]   │ 证据与理由          × │
│   运行    │ 制造业扩产与 …    │ ┌────────────────────────────────┐ │ 浙江精工制造有限公司  │
│   周期任务│ 制造业 · 扩产     │ │[ ] 浙江精工制造  C34           │ │ jinggong-mfg.com      │
│   工具    │ ──────────────── │ │    ●89  Fit 92 · Trig 86       │ │ 89 / 100   [Decision] │
│   拉黑    │ 分数 ≥ [──●──] 70 │ │   [Decision] 招聘 扩产 招标     │ │ 推荐角度：能效改造…   │
│   合规    │                   │ │   ● 陈明 · 生产总监             │ │ ── 六维评分 ──        │
│           │ Buying Stage      │ │   c.ming@…  ● 3 来源            │ │ 行业匹配 ████████ 25  │
│           │ ☑ Trigger   (4)  │ ├────────────────────────────────┤ │ 痛点信号 ██████   20  │
│           │ ☑ Research  (7)  │ │[ ] 苏州汇创精密  C35           │ │ …（缺失维度灰显）     │
│           │ ☑ Decision  (2)  │ │    ●82  Fit 85 · Trig 78       │ │ ── 公开联系人 ──     │
│           │ ☐ Unknown   (1)  │ │   [Research] 技术栈 招标 招聘    │ │ 陈明 · 生产总监      │
│           │                   │ │ …                              │ │ 公开邮箱 · 来源公告   │
│           │ 信号类型           │ │                                │ │ 来源 公告 · 2026-12  │
│           │ ☑ 招聘 (8) ☑ 扩产 │ │                                │ │ ── 证据 ──           │
│           │ ☑ 招标 (5) …      │ │                                │ │ [E1] 巨潮资讯 · 12-15 │
│           │                   │ │                                │ │ “拟在绍兴新建数字化… │
│           │ 时间窗 30 天       │ │                                │ │ hash 8f2c… · 已抓取   │
│           │                   │ │                                │ │ [E2] 招聘公告 …       │
│           │ ◉ 拉黑生效 3 条   │ │                                │ │ ── 合规 ──           │
│           │   已从结果排除     │ │                                │ │ 3 条证据 · 已查拉黑   │
└───────────┴──────────────────┴────────────────────────────────────┴──────────────────────┘
~~~

**左栏（280px，sticky）**

1. ICP Brief 卡：名称、Offer 一句话、关键词 chips、行业筛选（scheme + 码 + 中文名）、信号类型、时间窗、富化开关（website_health / sitemap 开/关小字）；右上「编辑 Brief」→ 运行详情。
2. 筛选器：
   - 分数滑杆（min_score）：当前 list API 不支持，先拉全量后客户端过滤；阶段 3 可下沉到后端。
   - Buying Stage 多选，带真实计数（来自 facets；无 facets 时不显示计数）。
   - Signal 类型多选 chips（带计数）。
   - 时间窗显示（只读，来自 ICP）。
3. 底部：Suppression 状态条「拉黑生效 · N 条已从结果排除」+ 链接到 /suppressions。

**中间列表**

- 头部：标题「商机 · N 家」；激活中的筛选 chips（可单个 ×）；排序下拉（总分/Fit/Trigger/置信度/阶段）。
- 行（64–72px，可点击、可键盘 Enter 选中）：
  - 复选框仅在有真实批量动作（批量导出）时展示，否则不出现假交互；
  - 公司块：公司名（15/600）+ 域名（ink3，小）+ 行业码 chip（如 C34 通用设备制造业，需后端补 industry 字段）；
  - 分数胶囊（按 §4.5）+ 下方 Fit · Trigger 小字；
  - 阶段徽章 + 最多 3 个信号 chips（多出显示 +n）；
  - 联系人摘要：有 → 「陈明 · 生产总监」「公开邮箱/公开电话」「N 来源 · 日期」；无 → 灰字「未找到公开联系人」；
  - 反馈状态小点（有反馈时）。
- 选中行：左侧 3px 品牌色竖条 + brand-soft 背景；右栏加载。
- 加载：骨架行（shimmer）；空态：无运行 → 引导「新建运行」；有运行无结果 → 说明「本轮没有足够证据的商机」+ 筛选放宽建议；错误：红色 inline 卡片 + 重试。
- 分页：底部「显示 1–10 / 共 N」+ 上一页/下一页（cursor）。

**右栏（≥1180 常驻 420px；更窄为 overlay 抽屉）**

从 /opportunities/detail?id= 拉取，内容顺序即叙事顺序：

1. 头部：公司名（18/650）+ 域名；分数徽章 + 阶段徽章；关闭 ×。
2. 「推荐切入角度」= rationale 原文（文字；不改写）。
3. 六维评分：每维一条水平条（score/max）+ 名称；缺失维度灰显且标「数据缺失」；点开 reasons 列表。
4. 公开联系人卡：姓名 · 职务；verification 徽章；各 contact point：kind 图标 + value + scope + 来源链接；is_stale 时灰显「可能已过期」；按钮：拉黑该点（危险次级）。无联系人 → 「未找到经核验的公开业务联系方式」。
5. 信号与证据：按时间倒序的卡片；signal chip 与对应 evidence 卡关联；evidence 卡包含：编号 [E1]、来源标题（如「巨潮资讯 · 官方公告」，没有则显示 source_url 域名）、日期、摘录原文（带 quote 命中高亮）、footer：provenance / verification / content_hash 前 8 位（点击复制）/ fetched_at / 打开原文 ↗。
6. 合规摘要条：N 条证据 · 拉黑检查通过 · 审计包下载 /「下一步行动」= recommended_next_action。
7. 底部操作：反馈（相关/不相关/已联系 chips + 备注）、拉黑域名（确认）。

**「证据质量」面板（Clay Quality analysis 的转译）**

放右栏收起后的默认态或列表页底部横向条，展示真实可算的指标（来源：facets 新端点）：

- **六维可用率**：各维度 available 的商机占比（数据缺失突出的维度 → 提示 ICP Brief 需要补充来源）；
- **阶段分布**：Trigger / Research / Decision / Unknown 计数（环形图，纯 CSS conic-gradient 或 SVG，不引图表库）；
- **部分分占比**：partial_score 为 true 的商机比例、confidence 中位数；
- **证据规模**：证据-信号绑定数 / evidences 数。
- 脚注文案（对 Clay 那句警示语的转译）：「更多字段不代表更高质量 —— 每条结论都能点回原文，才是可信。」
- 不展示任何「准确率 / accuracy」数字，除非将来有标注数据可诚实计算。

### 6.2 /opportunities/detail —— 深链详情页（保留并升级）

- 布局：两列（主区 1fr + 右栏 360 评分与联系人 sticky）。
- 顶：面包屑 ← 返回商机；公司名 + 域名 + 阶段徽章 + 总分 ring（总分 / 100，小环）。
- 主区叙事：
  1. 为什么是这个分：总分大数字 + Fit/Trigger/Confidence 三列解释 + partial_score 徽章 + score_version 小字；六维条（与抽屉同组件）。
  2. 推荐下一步 = recommended_next_action。
  3. 公司时间线（/companies/{id}/timeline）：signals 与 evidences 按日期倒序入列，每条信号配对应证据引用 [E#]。
  4. 证据清单（展开态 EvidenceCard，raw_excerpt 全文可折叠）。
  5. 联系人（分组卡）。
- 底部 sticky action bar：反馈、拉黑、导出合规包。
- 移动端：右栏内容并入主区顺序流。

### 6.3 /（工作台：新建搜索）

- 两列：左表单（四张卡，每卡小号大写序号标签）：
  1. **业务**：名称、Offer（一句话价值）。
  2. **找谁**：关键词（tag 输入，回车成 chip）、行业标准码选择器（可搜索下拉，显示「GB/T 4754-2017 XG1 · C34 通用设备制造业」标准码 chip；支持 include 多码）。
  3. **看什么信号**：signal_type toggle chips（中文名 + 一句描述）+ 时间窗（30/60/90 天）。
  4. **怎么跑**：模式分段控件（演示 fixture / 真实搜索，fixture 用琥珀提示）+ 富化开关（官网健康检查 / sitemap，各附一句说明）+ 种子公司 CSV 上传（可折叠）。
- 提交：单一墨绿主按钮「开始运行」（busy 时 spinner + 禁用）。提交后跳 /runs/detail?id=。
- 右列：「本次运行将做什么」摘要（关键词数、行业码、信号类型、模式）+「最近运行」列表（StatusBadge、counts、时间、进入运行详情 / 查看商机）。

### 6.4 /runs/detail —— 运行详情（Clay 步骤条）

~~~text
Run #124 · 制造业扩产与能效改造线索            ● 已完成      [查看 14 个商机 →]
├─ 1 检索 ──── 2 抓取 ──── 3 抽信号 ──── 4 证据 ──── 5 评分 ──── 6 产出 ─┤
              实心=当前步骤   对勾=已完成   灰=未开始
计数卡： 92 公司 · 36 证据 · 14 商机 · 8 未解决线索
来源状态表：provider / 状态 / 警告（warnings 逐条列出，琥珀卡）
~~~

- 步骤完成度来自 run.stage / run.progress / SSE events（stage_changed）。当前后端 stage 主要取值 collect / scored：前端映射 collect → 步骤 1–5 进行中，scored → 全部完成；建议后端后续补细粒度 stage（见 §8，非阻塞）。
- 运行中：步骤条脉冲动画 + 骨架；失败：红色警示 + error_code 与 warnings；provider_status 渲染为小表。

### 6.5 其他页面（统一外观，不改流程）

- /runs（新增列表页）：最近 20 条，行：Run #、mode 徽章（演示/真实）、状态、ICP 名、计数、时间。
- /schedules：卡片式表格（名称、cron/interval、下一次运行、上次运行、enabled 开关、立即运行/删除）。状态用统一 StatusBadge。
- /suppressions：类型标签（domain/email/phone）+ 值 + 原因 + 删除；新增表单同风格。
- /compliance：长文排版（prose 样式），右侧目录；保持内容原文。
- /tools/health、/tools/sitemap：改为与主风格一致的结果卡（分数环、检查项分节、sitemap 分类计数条）；保留 JSON 折叠。

---

## 7. 组件库与文件结构

**CSS 策略**：保留全局 tokens 与基础类（重写 globals.css 为 token 引入 + base），其余用 Next 内置 **CSS Modules**（零新依赖）。不引入 Tailwind / UI 库 / 图表库；图标用 app/components/icons.tsx 内联 SVG（1.5px 线性，20px，currentColor）。

~~~text
apps/web/app/
  styles/tokens.css            (新增：§4 变量)
  globals.css                  (重写：reset + base + 少量通用 utility)
  layout.tsx                   (改造：AppShell)
  components/
    AppShell.tsx, Sidebar.tsx, TopBar.tsx, GlobalSearch.tsx
    ScorePill.tsx, StageBadge.tsx, SignalChip.tsx, ContactSummary.tsx,
    EvidenceCard.tsx, EvidenceDrawer.tsx, DimensionBars.tsx, QualityPanel.tsx,
    RunContextBar.tsx, RunStepper.tsx, FeedbackBar.tsx, EmptyState.tsx,
    Skeleton.tsx, icons.tsx, SourceBadge.tsx
    ui/Button.tsx, Badge.tsx, Card.tsx, Toggle.tsx, FilterChip.tsx, Select.tsx
    (保留且改造：StatusBadge.tsx, LangSwitch.tsx；ScoreBar.tsx 逐步淘汰)
  opportunities/page.tsx        (重写为三栏工作台)
  opportunities/detail/page.tsx (重构)
  page.tsx                      (重构)
  runs/page.tsx                 (新增列表)
  runs/detail/page.tsx          (改造：步骤条)
  lib/api.ts                    (新增类型 / facets)
  lib/i18n.tsx                  (新增文案 keys)
  lib/format.ts                 (分数档位、日期、hash 截断、locale 数字)
~~~

**关键组件契约**

| 组件 | props（摘要） | 状态 |
|---|---|---|
| ScorePill | value, size(sm/md) | 四档颜色 + null 灰 |
| StageBadge | stage | trigger/research/decision/unknown |
| SignalChip | type, count? | 图标 + 中文名；可点筛选 |
| EvidenceCard | evidence, index, highlight? | 折叠/展开摘要；复制 hash；打开来源 |
| DimensionBars | dimensions, compact | 有条 / 缺失灰显 / 展开 reasons |
| EvidenceDrawer | opportunityId, onClose | loading 骨架 / error / 内容 |
| RunStepper | stage, events | 进行中脉冲 / 完成对勾 / 失败 |
| QualityPanel | facets | 环图 + 图例 + 脚注 |
| FilterRail | facets, value, onChange | 计数为 0 禁用；有激活则可重置 |

---

## 8. 数据映射与最小后端增量

**纯前端可完成的映射（第一阶段零后端改动）**

| UI 元素 | 字段 | 说明 |
|---|---|---|
| 公司块 | company_name, domain | 行业 chip 需 industry 字段（P1） |
| 分数胶囊 | total_score | 色档在 format.ts 计算 |
| Fit · Trigger 小字 | fit_score, trigger_score | 整数或一位小数 |
| 阶段徽章 | buying_stage | i18n：触发/调研/决策/未知 |
| 信号 chips（详情） | signals[].signal_type | 列表行的 chips 需后端补 signal_types（P1） |
| 分数拆解 | scores.*, dimension_scores | 缺失维度 available=false 灰显 |
| 推荐角度 / 下一步 | rationale, recommended_next_action | 原文展示 |
| 证据卡 | evidences[] | 全字段已有 |
| 联系人 | contacts[] | 只渲染 points 中真实存在的值 |
| run 上下文 | runs/{id}: mode, status, stage, counts, warnings, timestamps | 已有 |
| 公司时间线 | /companies/{id}/timeline | 已有 |

**后端最小增量（P1，均为只读、不改表结构）**

1. GET /api/v1/opportunities 列表项新增：signal_types（去重数组）、evidence_count、industry{scheme,version,code,name}。→ 列表行显示 chips、证据数、行业码。
2. 新增 GET /api/v1/opportunities/facets?run_id=：返回 total、by_stage{...}、by_signal{...}、avg_dimension_available{dimension: 0..1}、partial_score_count、confidence_median、evidence_count。→ 左栏计数与 QualityPanel。
3. SearchRun 公开结构增加 icp_name（ICPProfile.name）以及 keywords / industry_filter（只读摘要），供 Run 上下文条与运行页标题；从现有 icp_profile 读取，无迁移。
4. （可选、非阻塞）run.stage 细粒度枚举：collect / fetch / signals / evidence / scoring / scored，用于 RunStepper 精确步进；未实现前前端按 collect → 前 5 步中、scored → 全部完成映射。

**不做的**：不改评分规则；不新增数据库表；不给前端新增可写字段。

---

## 9. 交互细节与可访问性

- 键盘：Ctrl/⌘+K 聚焦全局搜索；列表行 tabbable + Enter 选中 + Esc 关右栏；筛选 chips 有 aria-pressed；抽屉 role=dialog aria-modal 并管理焦点。
- 对比度：正文 ink/ink2 对白底 ≥ 7:1；徽章 ink-on-soft ≥ 4.5:1；品牌钮白字对 #0B6E63 ≥ 4.5:1。
- 数字与日期：Intl.NumberFormat / Intl.DateTimeFormat 按语言；时间显示相对（2 分钟前）+ title 绝对时间；hash 截 8 位 + 复制完整。
- 加载/失败：所有区块有 skeleton、错误 inline、重试按钮；空态有具体下一步。
- 动效：≤160ms，prefers-reduced-motion 时禁用。
- i18n：全部新文案入字典（zh/en），signal 类型名/阶段名/验证值都有两语；不新增硬编码中文。
- 响应式：≥1440 三栏；1180–1440 收紧；<1180 右栏 overlay；<900 侧栏折叠。

---

## 10. 分阶段实施与验收

**阶段 0 · 设计系统底座（约 0.5–1 天）**
- 新增 styles/tokens.css、重写 globals.css；icons.tsx；ui/Button、Badge、Card、Toggle；AppShell（Sidebar + TopBar + 全局搜索）。
- 验收：既有页面全部可用；typecheck / vitest / playwright 现有流程仍过；对比度达标。

**阶段 1 · 商机工作台（核心，约 1.5–2 天）**
- 后端 P1：列表项扩展字段 + /opportunities/facets（含测试）。
- 前端：/opportunities 三栏；FilterRail（客户端分数滑杆 + 阶段/信号多选）；OpportunityRow + ScorePill/StageBadge/SignalChip；EvidenceDrawer 接 detail；骨架/空态/错误；URL 状态。
- 验收：选中一行 → 右栏展示分数、六维、联系人、证据；筛选与搜索可组合；无联系人/无分数/缺失维度都优雅展示；离线 fixture 全流程 e2e 通过（更新 flow.spec.ts 断言新元素）。

**阶段 2 · 详情页、首页与运行页（约 1–1.5 天）**
- /opportunities/detail 重构；/ 工作台重构（行业码选择器、分段模式、富化开关）；/runs 列表 + /runs/detail 步骤条（SSE 保留）；/schedules、/suppressions、/compliance、/tools 统一外观；i18n 补全。
- 验收：Playwright 全流程（建 run → 运行页 → 商机列表 → 抽屉 → 导出 → 合规包）通过；新增步骤条/抽屉视觉断言。

**阶段 3 · 质量分析与打磨（约 0.5–1 天）**
- QualityPanel（环图用纯 SVG/CSS conic-gradient，不引图表库）；微交互；对比度/键盘走查；空态文案。
- 验收：facets 数据与列表一致；本地静态导出版 a11y 走查；视觉回归截图存档。

**每阶段守则**：不打包（AGENTS.md）；不新增运行时 npm 依赖；提交前跑 apps/api ruff+pytest、apps/web typecheck/vitest/build、契约与 types 同步（若加端点）；新增文案双语。

---

## 11. 明确不做（Non-goals）

- 不做 Clay 式「邮箱查找/补全」与任何准确率数字；不展示私人手机号/私人邮箱；不造 Verified。
- 不做多用户/头像/团队/通知中心的假壳。
- 不做深色模式首发（tokens 预留，后续可加）。
- 不引入 Tailwind、组件库、图表库、图标包（应用体积与静态导出保持轻）。
- 不在开发期间打包桌面程序（用户指令，AGENTS.md）。