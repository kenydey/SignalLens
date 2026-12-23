# SignalLens 设置中心（Settings）实施方案 v1.0

> 输入：用户需求「为软件增加设置功能，具备配置搜索引擎、信息源、LLM 大模型等软件搜索与解析需要的所有工具的配置均在此体现」。
> **实施状态（2026-12-22）**：已按本方案 P1–P3 完成实施——`app_settings` 表 + 迁移 `cccf834f4e56`、`settings_service.py`、GET/PUT /settings、POST /settings/reset、POST /settings/test、`/settings` 设置页；`_run_providers` 读取 `search_source_order` 并按 source_policy 过滤；LLM 解释接入 `explain_or_fallback`（默认 `llm_enabled=off`，开启后引用校验失败自动回退规则）；新增 SerperProvider / SerpApiProvider；`search_max_results_per_query` 接入全局预算。
>
> 本文基于对当前后端配置体系（apps/api/src/signallens）与前端代码的逐文件 review，给出实施设计与分阶段计划。当前为**方案**，未改代码。

---

## 0. 一页结论

1. 新增「设置」模块：数据库持久化的设置覆盖层 + 设置 API（读取/保存/恢复默认/测试连接）+ 前端 /settings 设置中心页（侧栏新增「设置」入口），沿用现有设计系统（sl-card / sl-field / sl-toggle / sl-seg）。
2. **Review 发现 5 个关键问题：现有 config.Settings 有相当一部分字段「配了不生效」或「没有界面」**——这是本次必须一起修的核心，否则设置页只是摆设：
   - **LLM 配置未接入主流程**：pipeline 只调用 rule_explanation（pipeline.py:17,129），LlmRouter / explain_or_fallback / validate_explanation 已实现但无调用方；只有未接线的 company_profile.py:100 引用 DeepSeekClient；llm_enabled 全仓无人读取。
   - **search_provider_order 是死配置**：pipeline._run_providers（pipeline.py:229-238）把来源顺序写死为 cninfo,google_news,sec_edgar,ccgp,china_media,tavily,brave,exa；duckduckgo_html 不在计划中；search_provider_order 从未被读取。
   - serper_api_key / serpapi_api_key 有配置项，但**没有对应 Provider 实现**，也没有 source_policy 条目。
   - search_max_results_per_query 只在 china_media.py:55 使用，全局预算 max_results 写死 64（pipeline.py:323）。
   - webhook_* 真实生效（webhook.deliver_webhook 在 pipeline.py:141-143 每个商机同步调用），但没有任何 UI 入口；且密钥类配置目前只能写 .env。
3. 配置生效方式：**默认值 < .env/环境变量（基础 Settings） < 设置页保存的覆盖值（DB）**；保存后对同一进程内 app.state.settings **就地更新**，worker/scheduler 持有的同一对象引用立即看到新值（下一轮 run 起生效）。基础设施类字段只读展示。
4. 密钥永不回读：GET 只返回 configured + 末 4 位提示；保存语义：省略=保持，null=清除，非空字符串=设置。写操作走本地 Token（_require_write），不回写 .env。

---

## 1. 代码 Review：配置现状

### 1.1 配置载体与加载

- apps/api/src/signallens/config.py:8-57：pydantic-settings 的 Settings（BaseSettings，env_file=.env，自动读环境变量；字段名大写即环境变量名）。
- config.py:60-65 get_settings() 带 lru_cache；仅 main.py:18 在 create_app() 无参时使用。
- main.py:17-54：create_app(settings) 持有该 settings 对象；main.py:39-40 LocalWorker(settings)、LocalScheduler(settings) 持有同一个引用；main.py:82-86 写入 app.state.settings。
- 路由通过 _state(request).settings 每次读取 app.state（routes.py），worker 通过 self.settings（worker.py:22,83）传给 execute_run，scheduler 同理（scheduler.py:17-18）。
- 无任何持久化设置表、无设置 API、无前端设置页；.env.example 存在但仓库无 .env。
- 前端 apps/web/app/components/AppShell.tsx 的 NAV 只有 7 项（工作台/商机/运行记录/周期任务/工具/拉黑名单/合规说明），没有设置页。

### 1.2 字段 → 生效位置 → 可设置性（Review 结论）

| 分组 | 字段（config.py 行号） | 实际生效位置 | Review 结论 |
|---|---|---|---|
| LLM | deepseek_api_key/base_url/model（19-21），ollama_base_url/model（25-26），llm_provider_order（24），llm_request_timeout_seconds（23） | llm.py LlmRouter（185,196,216）；explain_or_fallback（295） | **已实现但未接入 pipeline**；company_profile.py:100 是唯一调用方且该模块未被管线调用 |
| LLM | llm_enabled（22） | 无 | 死配置，需赋予语义（auto/off） |
| 商业搜索 | tavily_api_key / brave_search_api_key / exa_api_key（30-32） | providers/search_providers.py（23,59,94） | 已实现，受 source_policy allowed（source_policy.py:51-59）门禁，默认无 key 不生效 |
| 商业搜索 | serper_api_key / serpapi_api_key（33-34） | 无 | **无 Provider 实现**；source_policy 也无条目 |
| 来源顺序 | search_provider_order（29） | 无 | 死配置；pipeline.py:232 写死顺序 |
| 搜索预算 | search_max_queries_per_run（35） | pipeline.py:233 → build_query_plan | 生效 |
| 搜索预算 | search_max_results_per_query（36） | 仅 china_media.py:55 | 未全局生效（ProviderBudget max_results=64 写死，pipeline.py:323） |
| 来源策略 | allow_unreviewed_tier1（48） | source_policy.py:57-58、ccgp.py:35 | 生效；合规敏感开关 |
| 抓取 | robots_unknown_policy（49）、http_cache_ttl_seconds（50）、http_min_interval_seconds（51） | pipeline.py:245-250、各 provider 的 HttpFetcher | 生效 |
| SEC | sec_user_agent（39） | sec_edgar.py:25 | 生效（SEC fair access 要求声明联系方式） |
| Webhook | webhook_url / webhook_secret / webhook_timeout_seconds / webhook_max_attempts（42-45） | webhook.py:29-51；pipeline.py:141-143 每个商机同步投递 | 生效但无 UI |
| 运行/导出 | run_hard_timeout_seconds（54）、export_max_rows（55） | pipeline.py:317,335；routes.py:887-985 | 生效 |
| 基础设施（只读） | app_env/app_host/app_port/data_dir/database_url/log_level/static_dir/start_background_workers（11-16,56-57） | 启动时构建 engine/uvicorn/静态目录 | **不应在运行时改**，仅只读展示 |

### 1.3 缺失能力（本次要建）

- 持久化：无设置表；改配置只能编辑 .env 并重启。
- 运行时热更新：Settings 只在进程启动时构造一次。
- 密钥管理：无掩码读取、无「已配置/未配置」状态接口。
- 界面：无 /settings 路由与侧栏入口。
- 测试连接：无验证 Key/模型是否可用的端点。

---

## 2. 目标与非目标

**目标**
1. /settings 设置中心覆盖：LLM、搜索引擎、信息源（来源策略）、抓取/网络、运行与导出、Webhook、系统信息（只读）。
2. 「配置即生效」：保存后下一轮 run 使用新配置；重启后仍保留（DB 覆盖持久化）。
3. 密钥安全：不回显、不日志、不写入 .env；写操作需本地 Token。
4. 同时补齐 review 发现的生效链路缺口（LLM 接入解释生成且人工引用校验 + 失败回退规则；可配置来源顺序；补齐 serper/serpapi 或明确隐藏）。

**非目标**
- 不改变合规基线：terms_status 是内置只读策略，不允许在 UI 修改；仅允许 show + 总开关 allow_unreviewed_tier1（带确认与说明）。
- 不做用户账号/多租户级配置；不做主题/语言（语言切换保留在侧栏）。
- 不把基础设施字段（数据库 URL、端口、数据目录）暴露为可写。
- 不打包（沿用用户既有约定：实现完成后按需再打包）。

---

## 3. 总体设计

### 3.1 持久化：app_settings 单行表（新增）

models.py 新增：

~~~python
class AppSetting(Base):
    __tablename__ = "app_settings"
    id: Mapped[int] = mapped_column(primary_key=True)  # 固定 1
    values: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)  # 仅存「覆盖值」
    updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
~~~

- 只存用户在设置页保存过的字段（overrides），不存默认值；密钥也存此 JSON（位于本地 data/ SQLite，与连接密钥同等保护级别；文档注明不要备份/分享 data 目录）。
- Alembic 新迁移：add app_settings 表（autogenerate，版本随 3252db9e7f76→…→新 revision）。
- 首次启动/旧库升级：表为空即无覆盖，行为与原版完全一致。

### 3.2 分层解析与优先级

定一个模块 apps/api/src/signallens/settings_service.py：

- EDITABLE_SPEC：按 section 分组的字段白名单 + 校验范围（见 §5）。
- SECRET_FIELDS：deepseek_api_key, tavily_api_key, brave_search_api_key, exa_api_key, serper_api_key, serpapi_api_key, webhook_secret。
- READONLY_FIELDS：app_env, app_host, app_port, data_dir, database_url, log_level, static_dir, start_background_workers。
- load_overrides(session) → DB 中的 dict（无则 {}）。
- effective(base: Settings, overrides) → 用 base.model_copy(update=过滤后 overrides) 生成新 Settings 并做 pydantic 校验。
- apply_to_current(current: Settings, base: Settings, overrides)：就地 setattr 把 effective 的每个字段写回 current（同一对象被 app.state、worker、scheduler 共享，见 §1.1），使新配置对后续请求与下一轮 run 立即生效；同时保存 app.state.settings_base（env/默认快照）用于「恢复默认」。

启动流程（main.create_app）：
1. 构造 engine 后读取 app_settings 覆盖值（表不存在时兼容为空）。
2. 把覆盖值应用到传入的 settings 对象（就地），再创建 worker/scheduler（它们持有同一引用）。
3. 之后的 GET/PUT 都基于该对象。

生效时机说明：正在执行的 run 可能混用新旧值（worker 在每一步读取 settings 属性）——属于可接受行为，在设置页保存成功文案注明「下一轮运行起生效」；不打断在途 run。

环境变量优先级的取舍：本地桌面软件以「用户刚才在 UI 保存的」为最高优先；若部署者希望由 env 强制锁定，后续可加 SIGNALLENS_LOCK_ENV=1 跳过覆盖（列入 Phase 3 可选）。

### 3.3 Provider 状态聚合（信息源可见性）

新增 providers_view(settings)：遍历 providers/registry.py:63-74 REGISTRY + source_policy.DEFAULT_POLICIES（source_policy.py:18-41）：

每项返回 {name, kind: "search"|"source", tier, terms_status, terms_url, requires_key, key_field, key_configured, allowed, deny_reason, in_order}。

- allowed/deny_reason 直接复用 SourcePolicyRegistry.allowed / deny_reason（source_policy.py:51-68），与运行期门禁同源，不另写一套判断。
- terms_status 只读（approved / unreviewed），UI 以徽章展示 + 链接条款 URL。
- in_order 表示是否在生效的来源顺序中。

---

## 4. API 契约（新增，均挂 /api/v1）

### 4.1 GET /settings（只读，无需 token）

~~~json
{
  "values": {
    "llm_provider_order": "ollama,deepseek",
    "llm_enabled": "auto",
    "deepseek_base_url": "https://api.deepseek.com",
    "deepseek_model": "deepseek-chat",
    "ollama_base_url": "http://127.0.0.1:11434/v1",
    "ollama_model": "qwen2.5:7b",
    "llm_request_timeout_seconds": 60,
    "search_source_order": "cninfo,google_news,sec_edgar,ccgp,china_media,tavily,brave,exa,duckduckgo_html",
    "search_max_queries_per_run": 8,
    "search_max_results_per_query": 8,
    "allow_unreviewed_tier1": false,
    "robots_unknown_policy": "deny",
    "http_cache_ttl_seconds": 3600,
    "http_min_interval_seconds": 0.5,
    "sec_user_agent": "SignalLens/0.1 (contact: you@example.com)",
    "run_hard_timeout_seconds": 3600,
    "export_max_rows": 10000,
    "webhook_url": "",
    "webhook_timeout_seconds": 10,
    "webhook_max_attempts": 5
  },
  "secrets": {
    "deepseek_api_key": {"configured": true, "hint": "…a1b2"},
    "tavily_api_key": {"configured": false, "hint": ""},
    "brave_search_api_key": {"configured": false, "hint": ""},
    "exa_api_key": {"configured": false, "hint": ""},
    "serper_api_key": {"configured": false, "hint": ""},
    "serpapi_api_key": {"configured": false, "hint": ""},
    "webhook_secret": {"configured": false, "hint": ""}
  },
  "readonly": {"app_env": "dev", "app_host": "127.0.0.1", "app_port": 8000, "data_dir": "…", "database_url": "sqlite:///…", "static_dir": "", "start_background_workers": true},
  "providers": [ {"name": "cninfo", "tier": "tier0", "terms_status": "approved", "requires_key": false, "key_field": "", "key_configured": false, "allowed": true, "deny_reason": "unknown", "in_order": true}, {"name": "tavily", "tier": "optional", "requires_key": true, "key_field": "tavily_api_key", "key_configured": false, "allowed": false, "deny_reason": "未配置 API key", "in_order": true} ],
  "overridden": ["deepseek_model", "allow_unreviewed_tier1"],
  "version": 1
}
~~~

- 密钥 hint：若值长度 ≥ 8 取末 4 位（…a1b2）；否则只返回 configured，hint 空。
- 永远不返回密钥原文。

### 4.2 PUT /settings（写操作，需 X-SignalLens-Token + 既有 Origin 校验，走 _require_write）

请求体（局部更新，缺省字段不变）：

~~~json
{
  "values": {"deepseek_model": "deepseek-chat", "llm_provider_order": "deepseek,ollama", "allow_unreviewed_tier1": false},
  "secrets": {"deepseek_api_key": "sk-…", "tavily_api_key": null}
}
~~~

语义：
- values 只接受 EDITABLE_SPEC 中非密钥字段；未知字段或只读字段/类型错误/超范围 → 422，detail 列出字段与原因（Pydantic 校验模型）。
- secrets：省略该键=不变；值为 null=清除覆盖（回落到 env/默认）；非空字符串=设置；空字符串按 422（提示用 null 清除），避免误清。
- 保存前合并 existing overrides + patch → 构造新 Settings 验证（例如 llm_provider_order 必须是 {deepseek,ollama} 的逗号子集；base_url 必须 http/https；数值范围见 §5）→ 通过后写 AppSetting(id=1) 并 apply_to_current；返回 200 + 与 GET 相同的视图。
- 未配置任何可改字段的 PUT = 幂等成功。
- 可选：ETag/If-Match 防并发（本地单用户，Phase 3 可选）。

### 4.3 POST /settings/reset（写操作）

请求 {"section": "llm"|"search"|"sources"|"network"|"runtime"|"webhook"|"all"} → 删除对应分组的 overrides（含该组密钥），apply_to_current(base)，返回最新 GET 视图。默认对「恢复默认」需前端二次确认。

### 4.4 POST /settings/test（写操作 —— 会发起外部请求）

请求 {"kind": "llm" | "search", "provider": "deepseek" | "ollama" | "tavily" | "brave" | "exa" | "serper" | "serpapi"}。
- 使用当前生效设置做一次最小调用（LLM：chat/completions 一条 ping 消息，max_tokens 小；search：provider.search("SignalLens connectivity test", ctx, settings)）；15s 超时。
- 返回 {"ok": true/false, "latency_ms": 123, "detail": "…"}；detail 不包含密钥，错误信息经截断/脱敏（复用 providers/redact.py）。
- 不改变任何持久化状态；不写缓存。

---

## 5. 可配置项清单（分组 · 校验 · 生效）

| 分组 | 字段 | 控件 | 校验 | 生效位置（含本次修复） |
|---|---|---|---|---|
| LLM | llm_provider_order | 可排序复选（deepseek/ollama） | 逗号列表，元素∈{deepseek,ollama}，去重非空 | LlmRouter（llm.py:185） |
| LLM | deepseek_api_key（密钥） | 密码框（占位「已配置 ••••」+ 清除） | 字符串 ≤ 256 | llm.py:204 |
| LLM | deepseek_base_url | 文本框 | http/https URL | llm.py:196（PROVIDER_MAP 允许覆盖） |
| LLM | deepseek_model | 文本框 | 1..80 字符 | llm.py:216 |
| LLM | ollama_base_url / ollama_model | 文本框 | URL / 1..80 | llm.py:196,216 |
| LLM | llm_enabled | 分段：auto / off | Literal[auto,off] | **新增**：pipeline 解释生成；off=纯规则 |
| LLM | llm_request_timeout_seconds | 数字 | 5..300 | LlmRouter httpx timeout（核对后接入） |
| 搜索 | search_source_order（新增） | 来源列表拖动/上下移/启用开关 | 逗号列表，每个名字 ∈ REGISTRY；可空（=不用外部搜索，只靠 tier0？实际默认含 tier0） | **修复** pipeline._run_providers 使用 |
| 搜索 | tavily_api_key / brave_search_api_key / exa_api_key（密钥） | 密码框 | ≤256 | search_providers.py 各自 available()/headers |
| 搜索 | serper_api_key / serpapi_api_key（密钥） | 密码框（仅当实现 Provider 后启用） | ≤256 | **新增** SerperProvider / SerpApiProvider（见 §6.3） |
| 搜索 | search_max_queries_per_run | 数字 | 1..50 | pipeline.py:233 |
| 搜索 | search_max_results_per_query | 数字 | 1..50 | **修复**：ProviderBudget max_results = max_queries * max_results_per_query（上限 500），替代写死 64 |
| 来源 | allow_unreviewed_tier1 | 开关 + 琥珀警示 + 勾选确认 | bool | source_policy.py:57-58 / ccgp.py:35 |
| 网络 | robots_unknown_policy | 分段 deny/allow | Literal[deny,allow] | pipeline.py:247,250 及各 provider |
| 网络 | http_cache_ttl_seconds | 数字 | 0..86400 | pipeline.py:245 等 |
| 网络 | http_min_interval_seconds | 数字 | 0..10 | pipeline.py:246 等 |
| 网络 | sec_user_agent | 文本框 | 非空 ≤200，含联系邮箱更佳（提示） | sec_edgar.py:25 |
| 运行/导出 | run_hard_timeout_seconds | 数字 | 60..86400 | pipeline.py:317,335 |
| 运行/导出 | export_max_rows | 数字 | 100..1,000,000 | routes.py:887+ |
| Webhook | webhook_url | 文本框 | 空或 http/https | webhook.py:29 |
| Webhook | webhook_secret（密钥） | 密码框 | ≤256 | webhook.py:38 |
| Webhook | webhook_timeout_seconds / webhook_max_attempts | 数字 | 1..60 / 1..10 | webhook.py:41,48-50 |
| 系统（只读） | app_env, app_host, app_port, data_dir, database_url, log_level, static_dir, start_background_workers | 只读展示 | — | 启动期 → 修改需编辑 .env 并重启 |

说明：来源的 terms_status / tier 不在可编辑范围（内置合规基线，由 source_policy.py 决定）。duckduckgo_html 属 tier1+unreviewed：默认因总开关 false 被拒；开启总开关后可用。

---

## 6. 后端实施步骤

### 6.1 数据层与设置服务

1. models.py：新增 AppSetting（id=1 单行，values JSON，updated_at）；alembic revision --autogenerate 生成迁移（apps/api/alembic/versions/xxxx_app_settings.py）。
2. 新增 apps/api/src/signallens/settings_service.py：
   - EDITABLE_SPEC / SECRET_FIELDS / READONLY_FIELDS / SECTION_FIELDS 常量；
   - SettingsPatch / SettingsTestRequest 等 Pydantic 模型（或放 schemas_settings.py）；
   - load_overrides、save_overrides、mask_secret、public_view、providers_view、apply_to_current、reset_section、effective；
   - 依赖：仅 sqlalchemy、pydantic、source_policy、registry（只读 imports）。
3. main.py：在 create_app 内加载覆盖并应用（在 worker/scheduler 创建之前）；把 base settings 快照存 app.state.settings_base。
4. routes.py：新增 GET/PUT /settings、POST /settings/reset、POST /settings/test（写接口 _require_write）。

### 6.2 让既有配置真正生效（与设置页同批交付，否则是假开关）

1. **pipeline._run_providers 改为读配置**（pipeline.py:229-238）：
   - 读取 settings.search_source_order（新增字段；config.py 保留 search_provider_order 作为旧别名并在解析时兼容）；
   - 过滤：仅保留在 REGISTRY 中且 SourcePolicyRegistry().allowed(name, settings) 为真的来源，再传给 build_query_plan(provider_order=…)（被策略拒绝的来源不占查询预算、不产生 warning 噪音；如需提示，可在 run 开始的 provider_status 记录）；
   - 默认值保持现有行为等价：默认顺序 "cninfo,google_news,sec_edgar,ccgp,china_media,tavily,brave,exa,duckduckgo_html"；默认下 ccgp 为 tier1/unreviewed，会被过滤掉——与现状一致；tavily/brave/exa 无 key 被过滤——与现状一致；duckduckgo_html 默认被过滤。
2. **LLM 接入解释生成**（pipeline.py:128-137）：
   - 新增 EXPLANATION_SYSTEM_PROMPT 常量（要求输出 JSON {rationale, recommended_next_action, citations:[{evidence_id, quote}]}；引文必须逐字摘自 raw_excerpt）；
   - process_document 中：若 settings.llm_enabled != "off" 且 LlmRouter(settings).available()，用 asyncio.run(explain_or_fallback(client, prompt, user_payload, evidence_by_id, company.name, drafts, stage))；evidence_by_id 用当前落库 Evidence（至少包含本次 evidence.id 对应 raw_excerpt；如需覆盖多个证据，可查 OpportunityEvidence 关联）；
   - 校验不过/超时/全 provider 失败自动回落 rule_explanation（llm.py:295-313 已实现）；
   - Opportunity.generated_by 写 explanation["generated_by"]（"llm" 或 "rules"），而不是现在的硬编码 "rules"（pipeline.py:135）；
   - llm_enabled=off 时跳过 LLM 直接规则；auto=有可用 provider 才尝试。修复后 /settings 的 LLM 配置才真正影响搜索结果。
   - 测试要点：respx 模拟 deepseek 返回合法/伪造引用 JSON → generated_by 分别为 llm / rules；llm_enabled=off 不发起请求；无 key 不发起请求。
3. **Serper / SerpApi Provider（Phase 2，可选但推荐）**：
   - providers/search_providers.py 追加 SerperProvider（POST https://google.serper.dev/search，X-API-KEY 头，q/gl/hl/num）、SerpApiProvider（GET https://serpapi.com/search.json?engine=google&q=…&api_key=…，取 organic_results）；
   - source_policy.DEFAULT_POLICIES 增加 serper/serpapi（tier optional，requires_key，key_field）；
   - registry.REGISTRY 注册；
   - 若决定暂不实现：设置页对 serper/serpapi 标注「未实现适配器，暂不可用」并不展示输入框；不能让它看起来可用。
4. search_max_results_per_query 接入 ProviderBudget（execute_run：max_results = max(1, search_max_results_per_query * search_max_queries_per_run)，上限 500）。
5. llm_request_timeout_seconds 接入 LlmRouter 的 httpx.AsyncClient timeout（当前 inspect：若已是常量则改读 settings）。

### 6.3 其他

- 测试连接端点复用：LLM 走 LlmRouter.explain(prompt="reply ok", …) 或直接 httpx POST /chat/completions；search 走 REGISTRY[provider].search(...)；不落库、不写缓存；secret 不进日志（redact.redact_secrets）。
- OpenAPI 契约：运行 scripts/export_openapi.py → 前端 npm run gen:types → types:check。

---

## 7. 前端实施步骤

### 7.1 路由与导航

- AppShell NAV 增加「设置」入口（新增 GearIcon，href=/settings）；面包屑 CRUMBS 加 settings。
- 新增 apps/web/app/settings/page.tsx（client 组件，Suspense 不需要参数）。
- lib/api.ts 新增类型：SettingsView、SettingsPutBody、ProviderView、SettingsTestResult。

### 7.2 页面布局（沿用设计系统 tokens）

~~~text
设置                                            未保存更改 ●        [放弃] [保存设置]
┌─────────────────┬──────────────────────────────────────────────────────────────┐
│ 目录（sticky）   │ ┌ 01 大模型（LLM） ────────────────────────────────────────┐ │
│ 01 大模型        │ │ 供应商顺序： [deepseek ⠿] [ollama ⠿]  （上下移）          │ │
│ 02 搜索引擎       │ │ llm_enabled: [ auto | off ]                              │ │
│ 03 信息源         │ │ DeepSeek  API Key [已配置 ••••a1b2 ▾]  [清除] [测试连接]  │ │
│ 04 抓取与网络     │ │           Base URL [https://api.deepseek.com        ]    │ │
│ 05 运行与导出     │ │           Model    [deepseek-chat                   ]    │ │
│ 06 Webhook       │ │ Ollama    Base URL [http://127.0.0.1:11434/v1       ]    │ │
│ 07 系统信息       │ │           Model    [qwen2.5:7b                      ]    │ │
│                 │ └──────────────────────────────────────────────────────────┘ │
│ 本地数据 · 不上传 │ ┌ 02 搜索引擎 ─────────────────────────────────────────────┐ │
│                 │ │ 来源顺序（拖拽/上下移，勾选启用）                           │ │
│                 │ │ ☑ cninfo       tier0 · approved              无需 Key     │ │
│                 │ │ ☑ google_news  tier0 · approved              无需 Key     │ │
│                 │ │ ☐ ccgp         tier1 · 条款未审核   ⚠ 需开启未审核开关     │ │
│                 │ │ ☑ tavily       optional · 已配置 Key [••••]  [测试连接]   │ │
│                 │ │ ☐ serper       optional · 未实现适配器（暂不可用）          │ │
│                 │ │ 搜索预算  max_queries_per_run [8]  max_results_per_query [8]│ │
│                 │ └──────────────────────────────────────────────────────────┘ │
│                 │ ┌ 03 信息源 / 04 网络 / 05 运行 / 06 Webhook / 07 只读 ────┐ │
│                 │ └──────────────────────────────────────────────────────────┘ │
└─────────────────┴──────────────────────────────────────────────────────────────┘
~~~

### 7.3 组件与交互

- 新组件（app/components/settings/）：
  - SettingsSection（编号+标题卡）、Field / TextField / NumberField / SegmentedField / ToggleField；
  - SecretField：输入框 type=password；placeholder 根据 view.secrets[field].configured 显示「已配置 ••••hint（留空保持不变）」或「未配置」；附带「清除」按钮（置为 null 待保存）；永不回显原值；
  - ProviderList：渲染 view.providers：tier/terms_status 徽章（复用 sl-badge 语义色）、allowed 状态与 deny_reason、「条款」外链；顺序上下移按钮 + 启用 checkbox；未在 order 中的可添加；
  - TestButton：POST /settings/test，loading 旋转、成功绿色/失败红色 inline 文案 + latency；超时提示；
  - SaveBar（sticky bottom）：dirty 计数「未保存更改 N 项」、「保存设置」（PUT → 用返回视图重置表单 + 成功 toast 「已保存，下一轮运行生效」）、「放弃更改」、「恢复默认」（确认后 POST reset）。
- dirty tracking：本地 form state 与 initial view diff；保存前做前端轻校验（数字范围、URL），后端 422 时把 detail 映射到字段错误。
- 敏感开关：allow_unreviewed_tier1 与 webhook_url 的保存需二次确认（«这会允许抓取条款未审核的来源»）。
- i18n：全部新文案进字典（zh/en），不硬编码。
- 响应式：≤980px 目录变横向滚动 chips；表单单列。

### 7.4 测试

- Vitest：SecretField 占位/清除语义；ProviderList 渲染 allowed/deny 徽章；Settings 页面 dirty 计数逻辑（抽取纯函数）。
- Playwright E2E（本地，不访问真实网络）：
  1. 打开 /settings → 各分组渲染；把 deepseek_model 改为 test-model → 保存 → reload → 仍为 test-model；
  2. 设置 deepseek key → 保存 → 页面显示「已配置 ••••」且 GET /settings 响应不含明文（page.evaluate 断言）；
  3. 勾选「允许未审核 Tier-1」→ 确认 → provider ccgp allowed=true；取消后恢复；
  4. 测试连接指向不可达 ollama → 显示失败但 UI 不崩溃；
  5. 恢复默认 → 字段回到默认值。

---

## 8. 后端测试清单

1. settings_service 单元：白名单拒绝未知/只读字段；数值范围；URL 校验；llm_provider_order 子集校验；secrets 掩码 hint；敏感字段 clear 语义。
2. API（TestClient，复用 test_stage6 的 fixture client 模式）：
   - GET 初始：secrets 全部 configured=false、无明文；
   - PUT values+secret → 200；GET → 值生效、secret configured=true hint 末 4 位、响应体不含 key 明文；
   - PUT 未知字段/非法值 → 422；无 Token → 403；
   - 持久化：同一 sqlite 重开 app（新 TestClient）仍生效 → 证明落 DB；
   - reset section → 回到 env/默认（含密钥清除）；
   - 写权限与 Origin 校验沿用现有测试方式。
3. 生效链路：
   - _run_providers 使用 search_source_order（monkeypatch providers 收集调用列表，断言顺序与启用来源一致、被策略拒绝来源不出现）；
   - allow_unreviewed_tier1=true 时 duckduckgo_html/ccgp 进入计划；false 时被过滤；
   - search_max_results_per_query → budget.max_results；
   - LLM：respx mock DeepSeek 合法引用 JSON → Opportunity.generated_by=="llm" 且 rationale 为 LLM 文本；伪造引用 → generated_by=="rules" + 规则文案；llm_enabled="off" 或 ollama=unreachable+deepseek 无 key → 不发起请求/回退 rules；
   - 设置保存后同一进程内 app.state.settings 与 worker.settings 更新（断言属性）。
4. 迁移：alembic upgrade head/downgrade/upgrade 通过（现有 test_migrations 覆盖模式）。
5. 回归：现有 191+ 测试全绿；契约/types 同步。

---

## 9. 实施顺序与估算

| 阶段 | 内容 | 交付/验收 | 估算 |
|---|---|---|---|
| P1 核心（必须） | AppSetting 模型+迁移；settings_service；GET/PUT/reset；main 启动加载 + apply_to_current；前端 /settings 读写（LLM、搜索 key、来源策略总开关、网络、运行、webhook、只读系统信息）；i18n；测试 | 可在 UI 保存并持久化；密钥不回显；重启保留；后端新测试 + 前端 vitest + e2e 场景 1/2 | 1–1.5 天 |
| P2 生效链路（必须） | pipeline._run_providers 改配置来源顺序（含策略过滤）；search_max_results_per_query 接入预算；LLM 接入 explanation（prompt、asyncio.run、validate、generated_by）；llm_enabled 语义；respx 测试 | 「改配置真的影响下一轮」：来源顺序、LLM on/off、result generated_by 可从详情页看到 | 0.5–1 天 |
| P3 补齐与打磨（推荐） | Serper/SerpApi Provider（或 UI 明确不可用）；POST /settings/test（LLM+搜索）；「测试连接」按钮；恢复默认确认；可选 env 锁定 | 测试连接可用；来源覆盖完整 | 0.5–1 天 |

依赖：P1 不依赖 P2；P2 的 LLM/来源过滤需要 P1 的配置字段存在（settings_service 的 EDITABLE_SPEC 先定义 search_source_order / llm_enabled 等）。

---

## 10. 风险与缓解

| 风险 | 缓解 |
|---|---|
| 密钥进入 GET 响应/日志 | GET 只返回 configured/hint；测试/接口错误信息过 redact_secrets；单测断言响应字符串不含 key 原文 |
| 用户以为改完立即影响正在跑的 run | 保存 toast 写「下一轮运行生效」；在途 run 用旧值可接受；文档写明 |
| .env 与 UI 设置冲突 | 明确优先级 UI(DB)>env；GET 返回 overridden 列表；「恢复默认」回落到 env；文档与页面 hint |
| 打开 unreviewed Tier-1 带来合规风险 | 只允许总开关；UI 二次确认 + 琥珀警示 + 条款外链；不可改 terms_status |
| LLM 输出幻觉/超时拖慢 run | explain_or_fallback 已有引用校验 + 规则回退；llm_enabled=off 可全局关闭；超时用 llm_request_timeout_seconds |
| Serper/SerpApi 无实现却露输入框 → 假功能 | P3 实现 Provider；未实现前在 UI 标灰「暂不可用」且不展示输入；绝不显示为可用 |
| 覆盖值字段改名/升级导致旧 JSON 失效 | load_overrides 时用 EDITABLE_SPEC 过滤并忽略未知键；解析失败（非法值）回落基础值并给出受控告警 |
| Worker/Scheduler 引用旧 settings | 设计上就地 setattr 同一对象（已核实 worker.py:22/83、scheduler.py:17-18 持有引用），加测试断言保存后 worker.settings 值更新 |
| 迁移影响已有桌面安装 | Alembic 新迁移；老库自动升级；空表时行为完全不变 |

---

## 11. 验收清单

- [ ] 侧栏有「设置」入口；/settings 页覆盖 LLM、搜索引擎、信息源策略、抓取/网络、运行/导出、Webhook、只读系统信息。
- [ ] 保存后 GET 值与设置页一致；重启（同一 DB）仍保留；恢复默认可回退。
- [ ] 任何响应/界面均不出现密钥原文；未设置 Token 写不进去。
- [ ] 修改 search_source_order / allow_unreviewed_tier1 后下一轮 run 的 provider 计划确实变化。
- [ ] 配置 deepseek / ollama 后下一轮 run 的商机 generated_by=="llm"（引用有效时），失败时回退 rules 且不报错。
- [ ] 设置页中所有展示的搜索引擎要么真实可配置可用（tavily/brave/exa/serper/serpapi），要么明确标为不可用。
- [ ] ruff + 全量 pytest 通过；typecheck / vitest / build 通过；契约与类型同步；新增 e2e 通过。
- [ ] 不打包（实现完成后再按需另行打包）。
