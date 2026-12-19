# 见微 / SignalLens

Signal-first 的 B2B 商机发现引擎：从公开且允许的来源检索信号，生成带证据、评分和解释的潜在商机。

> 当前为 v1 开发阶段（计划见 `docs/DEVELOPMENT_PLAN.md`，架构决策见 `docs/adr/`）。

## 本地开发（无 Docker）

要求：Python 3.12+（<3.15）、Node 22 LTS。

- Windows：`powershell -ExecutionPolicy Bypass -File scripts/dev.ps1`
- macOS / Linux：`bash scripts/dev.sh`

脚本会：创建 `apps/api/.venv` 并安装后端依赖 → 安装前端依赖 → 启动 API（127.0.0.1:8000）→ 启动 Next.js 开发服务器。

验证：

- 健康检查：<http://127.0.0.1:8000/healthz>
- 就绪检查：<http://127.0.0.1:8000/readyz>
- 前端页面：<http://127.0.0.1:3000>（开发服务器会把 `/api` 代理到 8000）

## 测试

```bash
cd apps/api && pytest          # 后端（含 SQLite smoke）
cd apps/web && npm run typecheck && npm run build   # 前端静态导出构建
```

## 数据与隐私

- 本地数据保存在 `data/`（已 gitignore），只绑定 `127.0.0.1`。
- 数据目录应设置为仅当前用户可读写（Windows ACL / macOS 权限）。
- 不在仓库中保存任何真实密钥；可选配置见 `.env.example`。
