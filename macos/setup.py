#!/usr/bin/env python3
"""py2app 配置：在项目根目录执行 python macos/setup.py py2app"""
from __future__ import annotations

import os
import sys
from pathlib import Path

from setuptools import setup

ROOT = Path(__file__).resolve().parent.parent
os.chdir(ROOT)
sys.path.insert(0, str(ROOT))

APP = [str(ROOT / "macos" / "launcher.py")]

frontend_files = [str(p) for p in (ROOT / "frontend").iterdir() if p.is_file()]
template_files = [str(p) for p in (ROOT / "templates").iterdir() if p.is_file()]

DATA_FILES = [
    ("frontend", frontend_files),
    ("templates", template_files),
]

PLIST = {
    "CFBundleName": "分镜适配",
    "CFBundleDisplayName": "分镜适配",
    "CFBundleIdentifier": "com.hyden.stb-adapter",
    "CFBundleVersion": "1.1.0",
    "CFBundleShortVersionString": "1.1.0",
    "LSMinimumSystemVersion": "10.15",
    "NSAppleEventsUsageDescription": "需要控制 Keynote 以自动填充分镜画稿与描述。",
    "NSHighResolutionCapable": True,
}

ICON_FILE = str(ROOT / "macos" / "AppIcon.icns")

OPTIONS = {
    "argv_emulation": False,
    # alias：体积小，依赖本机 venv；避免 Monterey 12.6 上 Tcl/Tk 触发 py2app standalone 崩溃
    "alias": True,
    "iconfile": ICON_FILE,
    "plist": PLIST,
    "packages": [
        "backend",
        "rumps",
        "fastapi",
        "uvicorn",
        "starlette",
        "pydantic",
        "pydantic_core",
        "jinja2",
        "pptx",
        "PIL",
        "lxml",
        "multipart",
        "httpx",
        "httpcore",
        "bs4",
        "anyio",
        "sniffio",
        "idna",
        "certifi",
        "h11",
        "click",
        "docx",
    ],
    "includes": [
        "uvicorn.logging",
        "uvicorn.loops",
        "uvicorn.loops.auto",
        "uvicorn.protocols",
        "uvicorn.protocols.http",
        "uvicorn.protocols.http.auto",
        "uvicorn.protocols.websockets",
        "uvicorn.protocols.websockets.auto",
        "uvicorn.lifespan",
        "uvicorn.lifespan.on",
    ],
    "excludes": [
        "matplotlib",
        "numpy",
        "pandas",
        "tkinter",
        "_tkinter",
    ],
}

setup(
    name="分镜适配",
    app=APP,
    data_files=DATA_FILES,
    options={"py2app": OPTIONS},
)
