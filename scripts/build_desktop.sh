#!/usr/bin/env bash
# SignalLens 桌面打包（macOS/Linux）：前端静态导出 + PyInstaller .app
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
cd "$root"
echo "1/3 构建前端静态导出"
(cd apps/web && npm run build)
echo "2/3 安装桌面依赖"
apps/api/.venv/bin/python -m pip install -q pywebview pyinstaller
echo "3/3 PyInstaller"
cd apps/desktop
../api/.venv/bin/python -m PyInstaller --noconfirm --clean signallens.spec
echo "输出: apps/desktop/dist/SignalLens"
