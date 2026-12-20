# 给后续 AI 代理的仓库约定

- **打包禁令（2026-12-20 用户设定）**：后续升级开发期间，除非用户明确要求，否则不要执行任何打包操作（`scripts/build_desktop.ps1/.sh`、PyInstaller、Inno Setup、安装包/可执行文件构建）。仅做源码开发与测试；待全部开发升级工作完成后、由用户提出时再打包。
- 许可证红线：bricks 为 AGPL-3.0-only（已获用户确认直译复制部分，见 THIRD_PARTY_NOTICES.md 与 LICENSES/AGPL-3.0.txt）；opengtm / intent-engine 为 MIT（保留版权声明）。任何新复制必须先登记 NOTICE。
- 信号不变量：无 Evidence 不产出；证据必带 source_url/fetched_at/content_hash/raw_excerpt/provenance；禁止猜测邮箱/号码；只采公开业务联系方式；禁止自动外联；行业只用标准码表；评分 0.55/0.45 + available_signals；suppression 全链路。详见 docs/DEVELOPMENT_PLAN.md 与 docs/REFERENCE_REVIEW.md。
- 验证基线：apps/api 下 ruff check src tests 与 pytest 全绿；apps/web 下 typecheck / vitest / build 通过；敏感扫描通过；契约与 types 同步。
