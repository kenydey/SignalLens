# ADR（架构决策记录）

| 编号 | 决策 | 状态 |
|---|---|---|
| 0001 | 本地原生运行，无 Docker/容器 | Accepted |
| 0002 | live 与 fixture 显式隔离 | Accepted |
| 0003 | 规则优先，LLM 仅做受约束解释与 ±5 重排 | Accepted |
| 0004 | 本地单进程 worker + SQLite 调度与单写者队列 | Accepted |
| 0005 | 首发来源分 Tier-0 必过 / Tier-1 可降级 | Accepted |
| 0006 | 本地会话 Token + 严格 Origin 防护 | Accepted |