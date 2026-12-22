"""SignalLens 桌面入口：pywebview 窗口 + 内置 FastAPI/worker/scheduler。

HEADLESS：设置 SIGNALLENS_HEADLESS=1 时不创建窗口（用于测试/CI）。
"""
from __future__ import annotations

import os
import sys
import threading
import time
from pathlib import Path

import uvicorn

FROZEN = getattr(sys, "frozen", False)
REPO_ROOT = Path(sys._MEIPASS) if FROZEN else Path(__file__).resolve().parents[2]
if not FROZEN and str(REPO_ROOT / "apps" / "api" / "src") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "apps" / "api" / "src"))


def _data_dir() -> Path:
    default = (
        Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "SignalLens"
        if FROZEN
        else REPO_ROOT / "data"
    )
    base = Path(os.environ.get("SIGNALLENS_DATA_DIR", default))
    base.mkdir(parents=True, exist_ok=True)
    return base


def _ensure_streams(data_dir: Path) -> None:
    """窗口模式（PyInstaller console=False）下 sys.stdout/stderr 为 None，uvicorn 日志会崩溃；重定向到数据目录日志文件。"""
    if sys.stdout is None:
        sys.stdout = open(data_dir / "signallens-desktop.out.log", "a", encoding="utf-8")
    if sys.stderr is None:
        sys.stderr = open(data_dir / "signallens-desktop.out.log", "a", encoding="utf-8")


def start_backend(settings, port: int) -> uvicorn.Server:
    """在守护线程中启动 uvicorn；返回 server 句柄（可 server.should_exit 停止）。"""
    from signallens.main import create_app

    app = create_app(settings)
    config = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning")
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, name="signal-lens-server", daemon=True)
    thread.start()
    return server


def wait_until_ready(port: int, timeout: float = 30.0) -> bool:
    import httpx

    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            response = httpx.get(f"http://127.0.0.1:{port}/healthz", timeout=1.0)
            if response.status_code == 200:
                return True
        except httpx.HTTPError:
            pass
        time.sleep(0.2)
    return False


def find_free_port(start: int = 8000) -> int:
    import socket

    for port in range(start, start + 20):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            try:
                sock.bind(("127.0.0.1", port))
                return port
            except OSError:
                continue
    raise RuntimeError("找不到可用端口")


def main() -> int:
    from signallens.config import Settings

    data_dir = _data_dir()
    _ensure_streams(data_dir)
    port = int(os.environ.get("SIGNALLENS_PORT", "0")) or find_free_port()
    static_out = REPO_ROOT / "out" if FROZEN else REPO_ROOT / "apps" / "web" / "out"
    settings = Settings(
        data_dir=data_dir,
        database_url="sqlite:///" + (data_dir / "signallens.db").as_posix(),
        static_dir=str(static_out) if static_out.is_dir() else "",
        start_background_workers=True,
    )
    server = start_backend(settings, port)
    if not wait_until_ready(port):
        print("后端启动超时", file=sys.stderr)
        server.should_exit = True
        return 1
    url = f"http://127.0.0.1:{port}"
    print(f"SignalLens: {url}", flush=True)
    if os.environ.get("SIGNALLENS_HEADLESS") == "1":
        try:
            while not server.should_exit:
                time.sleep(1)
        except KeyboardInterrupt:
            pass
        server.should_exit = True
        return 0
    import webview

    window = webview.create_window("见微 / SignalLens", url, width=1280, height=800, min_size=(960, 600))
    webview.start()
    server.should_exit = True
    return 0


def _run_guarded() -> int:
    try:
        return main()
    except Exception:
        import traceback

        try:
            (_data_dir() / "signallens-desktop.log").write_text(traceback.format_exc(), encoding="utf-8")
        except Exception:
            pass
        raise


if __name__ == "__main__":
    raise SystemExit(_run_guarded())
