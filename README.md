# 见微 / SignalLens

Signal-first 的 B2B 商机发现引擎：从公开且允许的来源检索信号，生成带可核验证据、评分、buying_stage、联系人（邮箱/电话）与推荐下一步的商机。

## 当前状态

- v1 本地原生可运行版（阶段 0–8 已实现，见 `docs/DEVELOPMENT_PLAN.md` 与 `docs/adr/`）
- 无 Docker/Redis/Celery/Postgres；FastAPI + SQLite(WAL) + 内置 worker/调度 + Next.js 静态导出前端
- 桌面壳与安装程序在阶段 9（后续，不计入 v1）

## 架构

```mermaid
flowchart LR
    UI["Next.js 静态前端 / 后续 pywebview"] --> API["FastAPI 127.0.0.1"]
    API --> DB[("SQLite WAL")]
    API --> SCHED["内置调度 tick + 单后台 worker"]
    API --> AUTH["本地会话 Token + Origin 校验"]
    API --> PROVIDERS["Tier-0/Tier-1 来源 + 可选搜索/LLM"]
    SCHED --> DB
    PROVIDERS --> HTTP["HTTP 层：SSRF/robots/重试/限速/缓存"]
```

- 证据底线：无 Evidence 不生成商机；每条证据有 source_url / fetched_at / content_hash / raw_excerpt / provenance。
- live 与 fixture 显式隔离；缺 key 绝不静默 mock。
- 评分 = 0.55×fit + 0.45×trigger（±5 的 LLM 重排可选）；`available_signals` 掩码重归一化并标 partial_score。

## 快速开始（无 Docker）

要求：Python 3.12+（<3.15）、Node 22 LTS。

- Windows：`powershell -ExecutionPolicy Bypass -File scripts/dev.ps1`
- macOS / Linux：`bash scripts/dev.sh`

脚本会创建 `apps/api/.venv`、安装依赖、执行 `alembic upgrade head`、启动 API（127.0.0.1:8000）与 Next.js 开发服务器。

- 健康检查：<http://127.0.0.1:8000/healthz>
- 就绪检查：<http://127.0.0.1:8000/readyz>
- 前端：<http://127.0.0.1:3000>

首次打开前端会自动从 `/api/v1/bootstrap` 获取本地会话 Token；写操作、导出与 webhook 触发都需要它。数据目录 `data/` 建议设置为仅当前用户可读写。

## 测试

```bash
cd apps/api && pytest                          # 后端：84 个测试
python apps/api/scripts/run_golden_eval.py     # golden fixture 评估（7/7）
python apps/api/scripts/scan_secrets.py        # 敏感字段扫描
cd apps/web && npm run typecheck && npm run test && npm run build
cd apps/web && npm run gen:types && npm run types:check   # 契约一致性（CI 阻塞）
# E2E（需本机 Chrome 或安装 Playwright Chromium；先启动前后端）
cd apps/web && npx playwright test
```

## API 摘要（`/api/v1`）

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/bootstrap` | 获取本地会话 Token |
| POST | `/runs` | 创建 run（202 异步） |
| GET | `/runs/recent`、`/runs/{id}` | 最近运行 / 单次状态 |
| GET | `/runs/{id}/events` | SSE 进度（Last-Event-ID 重放） |
| GET/POST/PATCH/DELETE | `/schedules` | 周期任务；`/schedules/{id}/run-now` |
| GET | `/opportunities` | 统一商机列表（游标分页、筛选） |
| GET | `/opportunities/detail?id=` | 完整详情 |
| GET | `/companies/{id}/timeline` | 公司时间线 |
| POST | `/feedback`、`/suppressions` | 反馈 / 拉黑（DELETE `/suppressions/{id}`） |
| GET | `/opportunities.csv`、`/opportunities.xlsx` | 导出（EXPORT_MAX_ROWS） |
| GET | `/runs/{id}/compliance-pack` | 合规包 ZIP |
| GET | `/industry-codes` | 版本化行业字典 |

## 数据模型（核心）

`ICPProfile` `SearchRun` `SearchSchedule` `RunEvent` `Company` `IndustryCode(+Mapping)` `CompanyIndustry` `Evidence` `RunEvidence` `Signal` `SignalEvidence` `Opportunity` `OpportunityEvidence` `Contact` `ContactPoint` `Feedback` `Suppression` `WebhookDelivery` `ProviderAttempt` `UnresolvedLead` `CompanyMerge`

不变量：引文必须命中 raw_excerpt（归一化+偏移回填）；行业只用带 scheme/version 的标准代码；`(run_id,seq)` 与 `(schedule_id,scheduled_for)` 唯一；suppression 全链路过滤。

## 演示（fixture）

1. 打开首页，保持默认表单，模式选「Mock 演示」，点「开始运行」。
2. 运行页经 SSE 显示进度并完成；点「查看本运行产生的商机」。
3. 在商机列表排序/筛选，点行进详情查看证据、信号、评分拆解与联系人（buyer@example.com）。
4. 可提交反馈、拉黑域名/邮箱/电话、导出 CSV/XLSX 与合规审计包。

## 已知限制（如实）

- 定时任务只在应用运行时执行；关闭期间漏跑只补最近一次（要 24h 常驻需后续托盘/服务模式）。
- 行业字典当前为门类级+示例大类/中类的种子数据（`is_complete=false`）；全量官方数据待导入。
- live 搜索当前完成“检索+原文抓取+证据落库”，行业归属需来源给出（否则进入未解决线索，不产出商机）；真实 smoke：CNINFO 30 条命中成功，Google News 在本机网络返回 503（按来源逐站记录）。
- Tier-1 条款未审来源默认降级（CCGP、中文媒体 allowlist），不阻塞验收。
- GitHub Actions 工作流已就绪，但按约定不自动 push，远端 CI 留待推送后验证。

## 环境变量

见 `.env.example`（全部占位符）：`DEEPSEEK_API_KEY`、`TAVILY/BRAVE/EXA/SERPER/SERPAPI_API_KEY`、`SEC_USER_AGENT`、`WEBHOOK_URL/SECRET`、`RUN_HARD_TIMEOUT_SECONDS`、`EXPORT_MAX_ROWS`、`START_BACKGROUND_WORKERS`。

## 目录

```
apps/api/    FastAPI、模型、providers、worker、scheduler、alembic、scripts
apps/web/    Next.js（静态导出）+ Vitest + Playwright
apps/desktop/ 阶段9（pywebview，后续）
contracts/   OpenAPI 快照（SSOT）
fixtures/    脱敏录制 fixture（captured_at + 条款状态）
eval/        golden 评估报告
docs/        DEVELOPMENT_PLAN、ADR
scripts/     dev.ps1 / dev.sh 一键启动
data/        本地数据（不入库）
```
