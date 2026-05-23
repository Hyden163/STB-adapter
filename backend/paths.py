"""应用路径：开发目录、打包 Resources、可写 Application Support。"""
from __future__ import annotations

import os
import sys
from pathlib import Path

_APP_SUPPORT_NAME = "STB-Adapter"


def get_project_root() -> Path:
    """静态资源根（frontend、templates、backend 包）。"""
    if env := os.environ.get("STB_ROOT"):
        return Path(env).resolve()
    if getattr(sys, "frozen", False):
        return Path(sys._MEIPASS).resolve()
    return Path(__file__).resolve().parent.parent


def get_app_support_dir() -> Path:
    return Path.home() / "Library" / "Application Support" / _APP_SUPPORT_NAME


PROJECT_ROOT = get_project_root()
FRONTEND_DIR = PROJECT_ROOT / "frontend"
TEMPLATE_DIR = PROJECT_ROOT / "templates"
APP_SUPPORT_DIR = get_app_support_dir()


def get_output_root() -> Path:
    if os.environ.get("STB_USE_PROJECT_OUTPUT"):
        return get_project_root() / "output"
    return APP_SUPPORT_DIR / "output"


def get_cache_dir() -> Path:
    if os.environ.get("STB_USE_PROJECT_OUTPUT"):
        return get_project_root() / "cache" / "key_to_pptx"
    return APP_SUPPORT_DIR / "cache" / "key_to_pptx"


OUTPUT_ROOT = get_output_root()
CACHE_DIR = get_cache_dir()
PID_FILE = APP_SUPPORT_DIR / "stb-adapter.pid"
ONBOARDING_FILE = APP_SUPPORT_DIR / "onboarding.json"


def ensure_writable_dirs() -> None:
    OUTPUT_ROOT.mkdir(parents=True, exist_ok=True)
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    APP_SUPPORT_DIR.mkdir(parents=True, exist_ok=True)
