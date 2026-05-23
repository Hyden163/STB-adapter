"""在后台线程启动本地 uvicorn（开发与 .app 通用）。"""
from __future__ import annotations

import os
import sys
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

from macos.constants import HEALTH_URL, HOST, PORT

MACOS_DIR = Path(__file__).resolve().parent
REPO_ROOT = MACOS_DIR.parent

_server_thread: threading.Thread | None = None
_start_lock = threading.Lock()


def get_repo_root() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys._MEIPASS).resolve()
    return REPO_ROOT


def _http_ok(url: str, timeout: float = 1.0) -> bool:
    try:
        with urllib.request.urlopen(url, timeout=timeout) as resp:
            return resp.status == 200
    except (urllib.error.URLError, OSError, TimeoutError):
        return False


def is_server_healthy() -> bool:
    return _http_ok(HEALTH_URL)


def _run_uvicorn() -> None:
    os.environ.setdefault("STB_ROOT", str(get_repo_root()))
    if str(REPO_ROOT) not in sys.path and not getattr(sys, "frozen", False):
        sys.path.insert(0, str(REPO_ROOT))
    from backend.server import run_server

    run_server(host=HOST, port=PORT, reload=False)


def start_server() -> tuple[bool, str]:
    global _server_thread
    with _start_lock:
        if is_server_healthy():
            return True, "服务已在运行"

        if _server_thread is not None and _server_thread.is_alive():
            for _ in range(40):
                if is_server_healthy():
                    return True, "服务已在运行"
                time.sleep(0.15)

        os.environ.setdefault("STB_ROOT", str(get_repo_root()))
        _server_thread = threading.Thread(
            target=_run_uvicorn,
            name="stb-uvicorn",
            daemon=True,
        )
        _server_thread.start()

        for _ in range(80):
            if is_server_healthy():
                return True, "服务已启动"
            if _server_thread is not None and not _server_thread.is_alive():
                return False, "服务启动失败，请查看终端或 macos/logs"
            time.sleep(0.15)

        return False, "服务启动超时"


def stop_server() -> None:
    """uvicorn 在守护线程中运行，退出菜单栏应用时自动结束。"""
    pass
