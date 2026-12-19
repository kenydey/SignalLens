# ADR-0001：本地原生运行，无 Docker/容器

状态：Accepted  
日期：2026-12-19

## 背景
产品面向中国大陆市场，要求最终以 Windows/macOS 安装程序分发；当前宿主环境不希望依赖 Docker。

## 决策
- 后端采用 FastAPI + SQLite(WAL)，前端采用 Next.js App Router 静态导出，由 FastAPI 在 127.0.0.1 同源提供静态资源与 `/api`。
- 不使用 Docker/Compose、Redis、Celery/Beat、Postgres。
- 后续桌面壳优先 pywebview，打包 Windows/macOS 安装程序。

## 后果
- 本机单用户场景简单；未来多用户/服务器版需要另行评估 PostgreSQL 与外部任务系统。
- 定时任务只在应用运行时执行。