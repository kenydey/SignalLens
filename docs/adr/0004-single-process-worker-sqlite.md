# ADR-0004：本地单进程 worker + SQLite 调度与单写者队列

状态：Accepted  
日期：2026-12-19

## 背景
本地单用户应用不需要独立 broker；SQLite 并发需要明确的写策略。

## 决策
- 应用内运行一个后台 worker 与一个 30 秒 tick 的调度线程。
- SQLite WAL：写操作收口单写者队列/短事务并配置充足 `busy_timeout`，读请求使用独立只读连接。
- `RunEvent.seq` 在同一写事务内原子分配；worker 以 lease/heartbeat 原子领取 queued run。
- 单实例锁防止同机多开重复执行。

## 后果
- 无外部服务依赖；崩溃后按租约恢复；任务硬截止 60 分钟。