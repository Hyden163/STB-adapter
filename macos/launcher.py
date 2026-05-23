#!/usr/bin/env python3
"""分镜适配 — macOS 启动器（优先菜单栏 rumps，否则 Dock 小窗口）。"""
from __future__ import annotations

import os
import sys
from pathlib import Path

_DEV_ROOT = Path(__file__).resolve().parent.parent
if not getattr(sys, "frozen", False) and str(_DEV_ROOT) not in sys.path:
    sys.path.insert(0, str(_DEV_ROOT))

from macos.server_manager import get_repo_root  # noqa: E402

os.environ.setdefault("STB_ROOT", str(get_repo_root()))


def _run_rumps():
    import rumps

    from macos.constants import APP_NAME, WELCOME_URL
    from macos.launcher_common import (
        open_automation_settings,
        open_output_folder,
        open_welcome,
        open_workspace,
        show_error,
    )
    from macos.server_manager import stop_server

    class STBAdapterApp(rumps.App):
        def __init__(self):
            super().__init__(APP_NAME, quit_button=None)
            self.menu = [
                rumps.MenuItem("打开工作台", callback=self.on_open_workspace),
                rumps.MenuItem("使用说明", callback=self.on_open_welcome),
                None,
                rumps.MenuItem("在 Finder 中打开输出文件夹", callback=self.on_open_output),
                rumps.MenuItem("打开自动化设置", callback=self.on_open_automation),
                None,
                rumps.MenuItem("退出", callback=self.on_quit),
            ]
            ok, msg = open_workspace()
            if not ok:
                show_error(APP_NAME, msg)

        @rumps.clicked("打开工作台")
        def on_open_workspace(self, _=None):
            ok, msg = open_workspace()
            if not ok:
                show_error(APP_NAME, msg)

        @rumps.clicked("使用说明")
        def on_open_welcome(self, _=None):
            ok, msg = open_welcome()
            if not ok:
                show_error(APP_NAME, msg)

        @rumps.clicked("在 Finder 中打开输出文件夹")
        def on_open_output(self, _=None):
            open_output_folder()

        @rumps.clicked("打开自动化设置")
        def on_open_automation(self, _=None):
            open_automation_settings()

        @rumps.clicked("退出")
        def on_quit(self, _=None):
            stop_server()
            rumps.quit_application()

    STBAdapterApp().run()


def main():
    if sys.platform != "darwin":
        print("分镜适配启动器仅支持 macOS", file=sys.stderr)
        sys.exit(1)
    try:
        import rumps  # noqa: F401

        _run_rumps()
    except ImportError:
        from macos.launcher_dock import run_dock_ui

        run_dock_ui()


if __name__ == "__main__":
    main()
