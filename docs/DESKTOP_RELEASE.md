# 见微 · SignalLens 0.1.0 — Windows 发布说明

## 交付物（release/）

| 文件 | 说明 |
|---|---|
| `SignalLens-Setup-0.1.0.exe` | Windows x64 安装程序（Inno Setup）。按用户安装到 `%LOCALAPPDATA%\Programs\SignalLens`，创建开始菜单/桌面快捷方式，自带卸载程序 |
| `SignalLens.exe` | 便携单文件版（PyInstaller onefile，约 37.6 MB）。无需安装，双击即用 |
| `SignalLens-0.1.0-win-x64-portable.zip` | 便携版压缩包（exe + 本说明） |
| `SHA256SUMS.txt` | 全部交付物的 SHA-256 校验值 |

## 运行方式

- 双击 `SignalLens.exe`（或安装后的开始菜单快捷方式）：启动内置 FastAPI/worker/scheduler，创建 pywebview 桌面窗口并加载本地前端（同源 127.0.0.1）。
- 数据目录：`%LOCALAPPDATA%\SignalLens\`（自动创建，首次启动自动建表并导入行业字典）；也可用环境变量 `SIGNALLENS_DATA_DIR` 指定。
- 无控制台窗口（windowed）。运行日志：`signallens-desktop.out.log`、崩溃堆栈 `signallens-desktop.log`（均在数据目录内）。
- 无窗口/自动化模式：`set SIGNALLENS_HEADLESS=1` 与可选 `SIGNALLENS_PORT=8131`，进程只启动本地服务直到被结束（用于本仓库的冒烟测试 / E2E）。
- 仅绑定 `127.0.0.1`；写操作与导出需要本地会话 Token（页面自动从 `/api/v1/bootstrap` 获取）。

## 本次打包验证（Windows 11 x64）

- 打包内容：最新前端静态导出（三栏工作台、证据抽屉、质量面板等）+ 后端（运行生命周期/反馈回读/时间线/facets 等全部当前功能）+ 全量行业字典（GB/T 4754-2017 1971 条、ISIC Rev.5 830 条）。
- 已完成验证：
  1. 单文件 exe 冷启动 → `/healthz` 200 → `/readyz` 全部 ok（database/worker/scheduler） → 首页 HTML 200。
  2. 在**打包后的 exe**（windowed，无控制台）上执行 Playwright 全流程 E2E：建 run → 运行页 → 商机列表 → 详情 → 导出 → 合规包 —— **1 passed**。
  3. API 冒烟：创建 fixture run → 完成（2 商机 / 2 证据）→ 详情、capabilities、timeline 正常。
  4. 安装程序：静默安装成功 → 安装后的 exe 启动健康、fixture run 完成 → 静默卸载成功且安装目录被清理。
- 修复的打包专属问题：`tldextract` 数据文件（tld_set_snapshot）未打进包导致运行失败 → 已在 PyInstaller spec 用 collect_data_files 收拢；windowed 模式下 `sys.stdout=None` 导致 uvicorn 日志初始化崩溃 → runner 将 stdout/stderr 重定向到数据目录日志文件。

## 注意事项

- 未做代码签名：首次运行 Windows SmartScreen 可能提示「未知发布者」，请选择「仍要运行」；正式对外分发前建议用企业代码签名证书签名安装程序与 exe。
- 当前仅构建了 Windows x64 安装包/可执行文件；macOS 打包脚本（`scripts/build_desktop.sh` + PyInstaller spec）已具备但未在本机（Windows）验证，签名/公证需在 macOS 上进行。
- 桌面窗口依赖系统 WebView 运行时：Windows 10/11 通常自带 WebView2；若缺失请安装 Microsoft Edge WebView2 Runtime。
- 卸载：通过「设置 → 应用」或安装目录的 `unins000.exe`；用户数据目录（`%LOCALAPPDATA%\SignalLens\`）不会被卸载程序删除，需要时手动清理。
- 重新打包：`powershell -ExecutionPolicy Bypass -File scripts/build_desktop.ps1`（前端构建 + PyInstaller），再用 Inno Setup 6 编译 `apps/desktop/installer_windows.iss`。
