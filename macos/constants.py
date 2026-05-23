"""macOS 启动器常量。"""
from __future__ import annotations

APP_NAME = "分镜适配"
BUNDLE_ID = "com.hyden.stb-adapter"
HOST = "127.0.0.1"
PORT = 8765
APP_URL = f"http://{HOST}:{PORT}/"
WELCOME_URL = f"http://{HOST}:{PORT}/welcome"
HEALTH_URL = f"http://{HOST}:{PORT}/api/health"
