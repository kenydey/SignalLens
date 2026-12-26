# 运行失败排查与修复计划：run #5 的 provider_warning 重复 seq

> 触发：用户用 SignalLens.exe 实测「涂装表面前处理 #5」失败（stage=抓取，error_code=pipeline_error，来源警告显示 UNIQUE constraint failed: run_events.run_id, run_events.seq）。
> 数据来自对 `%LOCALAPPDATA%\SignalLens\signallens.db` 的只读检查与源码复核；本文不含任何密钥。状态：**待实施**。

## 1. 证据（read-only 检查用户库 + 本地复现）

- run #5：mode=live，icp=2「涂装表面前处理」，6 个关键词；status=failed，stage=collect，error_code=pipeline_error，counts={}；04:41:44 → 04:42:38（约 54s，搜索阶段已跑完）。
- run_events(run_id=5)：seq=1 stage_changed(created)，seq=2 stage_changed(collect)，seq=3 failed；没有 provider_warning 事件落库。
- run.warnings 存的是 SQLAlchemy 异常文本：`(sqlite3.IntegrityError) UNIQUE constraint failed: run_events.run_id, run_events.seq ... [parameters: (5, 3, 'provider_warning', '{"provider": "cninfo", "reason": "预算耗尽…"}')]`。
- run #3、#4：同一 ICP，mode=live，在 30ms 内失败，warnings 为 `["'serpapi'"]`（KeyError），stage=collect。
- 用户设置：`search_source_order` 为默认 9 个来源（不含 serper/serpapi）；`allow_unreviewed_tier1=true`、`robots_unknown_policy=allow`；搜索预算为默认 8 次/轮、8 条/次。
- 隔离复现：使用真实 `build_session_factory`（autoflush=False）连续两次 `append_event(session, 1, "provider_warning", ..., flush=False)` 后 `commit()` → 同样的 IntegrityError。

## 2. 根因

### 2.1 直接故障（run #5）：事件序号在同一事务内重复分配

调用链：

1. `pipeline.execute_run` 搜索完成后，对 `ctx.warnings` 逐条 `append_event(session, run_id, "provider_warning", warning, flush=False)`（pipeline.py:389-390），最后才 `session.commit()`（pipeline.py:410）。
2. `append_event` 用 `SELECT MAX(seq) ...` 算下一个序号后 add，`flush=False` 时不 flush（events.py:16-26）。
3. 但 `build_session_factory` 是 `autoflush=False`（db.py:18）。于是第一条 warning 只是在 session 里 pending，第二次 `SELECT MAX(seq)` 看不到它，仍然算出同一个 seq=3 → 第三条也 seq=3。
4. commit 时批量 flush → `UNIQUE(run_id, seq)` 冲突；被 `except Exception` 捕获，run 被标记 failed / pipeline_error，并把异常原文塞进 `run.warnings`；新 session 里补写 seq=3 的 failed 事件成功。这就是界面上「来源警告」的一大段 SQL 文本，也是「预算耗尽」只出现在参数里的原因。

**为什么这次出现多条 warning**：`_run_providers` 传入的预算 `max_results = search_max_results_per_query × search_max_queries_per_run = 8×8 = 64`；cninfo 每页固定 `pageSize=30`（cninfo.py:34）且没有按“每次查询最多结果数”截断：两次查询用掉 60，第三次被 `cap_results` 截到 4 条后 used_results=64；后面剩 5 个查询步骤进入 `run_search` → `budget.can_query()` 为 false → 每条都 `ctx.warn(provider, "预算耗尽：本轮不再发起查询")`。ctx.warnings 有 5 条 → 触发上面的重复 seq。

要点：**「预算耗尽」是正常的配额提示，不是崩溃原因；任何一次 run 只要在同一个 session 里追加 ≥2 条 warning（降级、预算耗尽、单条抓取失败降级等）都会触发同一个 bug。**

### 2.2 伴随故障（run #3/#4）：serper/serpapi 缺 source_policy 条目

- 上一轮把 SerperProvider / SerpApiProvider 加进了 `providers/registry.py`，但 `providers/source_policy.py` 的 `DEFAULT_POLICIES` 里没有 `serper` / `serpapi` 条目（上次替换因换行符未命中，测试也没覆盖）。
- 设置页的 `providers_view` 遇到无 policy 的来源会走 fallback：`requires_key=True`、`key_field=""` → 显示「需要 Key / 当前不可用」，**不渲染该来源的 API Key 输入框**，但复选框仍可以勾选并写入 `search_source_order`。
- `SourcePolicyRegistry.allowed()` 直接 `self.policies[name]` → 一旦 search_source_order 含 serpapi/serper，`_run_providers` 抛 KeyError("serpapi") → 立即 failed，warnings=`["'serpapi'"]`。这解释了 run #3/#4。

### 2.3 促成因素与隐患（review 补充）

- **每次查询结果上限形同虚设**：`search_max_results_per_query` 没有按单次查询截断 provider 返回；cninfo 一次 30 条。预算很快耗尽 → warning 噪声 → 高概率踩中 2.1。设置项语义与实现不一致。
- **并发写 run_events 的竞态**：worker 线程与 API 线程（取消运行 run、retry、新建 run）都会 append_event；先 `SELECT MAX` 再 INSERT 不是原子的，也没有锁；`run_state.next_seq` 还有一份同样的逻辑（两处漂移）。
- **SQLite 配置与注释不符**：db.py 写着「WAL 在迁移/启动阶段启用」，但全仓没有 PRAGMA journal_mode/WAL、busy_timeout 设置。长事务期间 cancel 写库可能 database is locked。
- **失败信息不友好**：exception 原文（含 SQL、参数）写进 run.warnings 并显示在「来源警告」卡片；应把技术细节放日志/事件，界面显示可读摘要。
- **测试缺口**：现有 test_run_state 只直接插 RunEvent，未覆盖「同 session 多条 append_event + autoflush=False」；budget 测试只调 run_search（不经过 pipeline 警告写库）；没有「REGISTRY 每个来源必须有 source_policy」的不变量测试；settings wiring 测试未覆盖 serper/serpapi。

## 3. 修复计划

### P0 — 立即修崩溃（必须，改动小）

1. **events.py `append_event` 修正**
   - 计算 max 之前 `session.flush()`（把同一 session 里已 pending 的 RunEvent 落下去），add 之后也无条件 `session.flush()`（不再依赖调用方传 flush=True；保留参数签名以兼容调用方）。
   - 这样同一事务内连续 append 的 seq 依次递增；commit 仍由调用方控制，原子性不变（flush 不提交）。
   - 顺带把 `run_state.next_seq` 收敛为调用同一实现（或删除这份重复逻辑并修其测试），避免两套序号算法漂移。
2. **pipeline 警告写入**
   - 写 warning 事件前合并重复：按 (provider, reason) 去重并计数（payload 增加 `count`），减少无意义事件与写库次数。
   - 「预算耗尽」不再为每个剩余步骤重复 warn（见 P1 预算修复，二者一起解决）。
3. **异常处理兜底**
   - 若在写事件本身失败，不要再让失败处理再抛异常：failed 事件写失败时只更新 run 状态与 warnings；不把 SQL 原文原样放到 UI（见 P1 可读摘要）。
4. **回归测试**
   - `test_events_sequence_with_autoflush_disabled`：autoflush=False 的 session 连续 append 3 条 → commit 成功，seq=[1,2,3]。
   - `test_execute_run_with_multiple_provider_warnings`：monkeypatch 搜索产生 ≥3 条 ctx.warnings → run completed（不再 failed）；run_events 中出现 provider_warning 且 seq 连续（含 completed），无 IntegrityError。

### P1 — 消除根因与假配置（同一批）

1. **补齐 source_policy**：给 `serper` / `serpapi` 增加 `SourcePolicy(tier="optional", requires_key=True, key_field="serper_api_key" / "serpapi_api_key", terms_url=...)`；settings 页因此会正确显示 API Key 输入框与 allowed 状态。
   - 加不变量测试：`set(REGISTRY) - {"company_site"} == set(DEFAULT_POLICIES)`，每个 requires_key 的 policy 有 key_field。
   - `providers_view` 遇到缺 policy 的来源不再静默 fallback 成「可用候选」：标记 `policy_missing=True` / 前端禁用复选框；避免再次出现「UI 能勾选但一跑就 KeyError」。
2. **按次查询结果上限真正生效**：`ProviderBudget` 增加 `max_results_per_query`，`cap_results(hits, per_query_limit)` 先截断到 min(每次上限, 全局剩余)；总预算 = max_queries × max_results_per_query（上限 500）。run_search 把 settings.search_max_results_per_query 传进去（或 budget 字段）。这样 cninfo 30 → 只留 8，8 个查询刚好用满 64，不再在默认配置下产生预算耗尽 warning。
   - 更新 providers/test_tier1_and_budget.py：max_results_per_query=8 时 cninfo 只返回 8 条 / 或按测试预算断言。加「8 次查询 × 8 条恰好不触发预算耗尽」与「超过才 warn 且只 warn 一次」的测试。
3. **失败信息可读化**：pipeline except 中 `run.warnings` 只追加 `f"{type(exc).__name__}: {str(exc).splitlines()[0][:160]}"`（或统一中文摘要），完整堆栈写日志/服务端；事件 payload 可带短 detail。测试断言不含 `sqlite3.IntegrityError` 原文也不含 SQL 参数。
4. **设置页/提示**：当 `search_source_order` 含有政策缺失来源时保存直接 422（后端校验），不要等运行才炸。

### P2 — 并发与 SQLite 稳健性（建议同批/紧随）

1. **seq 分配对并发写入安全**：至少把「计算 seq → 插入 → flush」放进进程级互斥（worker 与 API 同进程单 worker）；或改用单语句原子分配（SQLite `INSERT ... SELECT COALESCE(MAX(seq),0)+1` / 独立 counter 表 UPSERT RETURNING），唯一约束冲突时 savepoint 重试。推荐先做进程级 `threading.Lock`（简单，本地单进程），并在 commit/rollback 时释放。
2. **SQLite PRAGMA**：connect 事件里设置 `PRAGMA busy_timeout=5000`（或更大）与 `journal_mode=WAL`；让注释与实现一致；缓解 cancel API 与 worker 的写锁冲突。新增「运行中 cancel 与 worker 同时写事件」的并发测试（thread 模拟）。
3. **缩短写事务**：pipeline 在每处理完一个 document 后 commit（释放写锁），而不是整段抓取/LLM 解释都占着 SQLite 写事务；让取消/心跳及时落库。这一条如改动大，排 P2 最后。

## 4. 验收标准

- [ ] 默认配置（8 次/轮 × 8 条/次、6 个关键词、cninfo 返回 30 条）的 live run 不再出现 UNIQUE 约束错误；产生预算耗尽时 run 仍 completed 并留下去重后的 warning 事件。
- [ ] run_events 的 seq 在任意 warning 数下严格连续 1..N；run.warnings 是可读摘要。
- [ ] 在设置页勾选 serpapi / serper 可以正常保存、显示 Key 输入框并进入下一轮查询计划（或明确不可用），不再 KeyError。
- [ ] `search_max_results_per_query` 真正限制每次 provider 返回；预算不再提前耗尽/刷警告。
- [ ] 新增加固定回归测试通过；全量 pytest / vitest / e2e 通过；重新打包后的 exe 用真实（live）配置验证一次（或可复现的 mock live harness）。

## 5. 修复前可用的临时规避（给用户）

- 在 设置 → 搜索引擎与信息源顺序：若把 `serpapi` / `serper` 勾进了顺序，先取消（当前会 KeyError）。
- 暂时把「每次查询最多结果数」调大到 30（总预算 8×30=240，等价于现在 cninfo 的真实返回量），或减少关键词/查询次数，避免触发「预算耗尽」多条 warning → 可绕过本次事件 seq 崩溃。此规避不能避免其他多条 warning 的情况。
- 失败 run #5 无半成品商机（counts={}，未产生 opportunities），数据无损坏；修复后对该 ICP 点「重试」即可。

## 6. 实施顺序与工作量估计

1. P0 events 修复 + 回归测试（最小热修）：0.5 小时。
2. P0/P1 同批：source_policy 补齐、budget per-query、warning 去重、错误摘要、不变量测试：2–3 小时。
3. P2 并发/SQLite PRAGMA：1–2 小时。
4. 全量测试 + 重新打包 exe/安装包 + 打包后验证：约半天（取决于 CI 排队）。
