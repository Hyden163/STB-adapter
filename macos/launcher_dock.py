"""无 rumps 时的 Dock 小窗口启动器（仅需系统自带 tkinter）。"""
from __future__ import annotations

import sys
import tkinter as tk
from tkinter import ttk

from macos.constants import APP_NAME
from macos.launcher_common import (
    open_automation_settings,
    open_output_folder,
    open_welcome,
    open_workspace,
    show_error,
)
from macos.server_manager import stop_server


def run_dock_ui() -> None:
    root = tk.Tk()
    root.title(APP_NAME)
    root.resizable(False, False)
    root.geometry("280x220")

    ttk.Label(root, text=APP_NAME, font=("", 14, "bold")).pack(pady=(12, 4))
    ttk.Label(root, text="本地服务运行中", foreground="#666").pack(pady=(0, 10))

    def _act(fn):
        def _wrapper():
            ok, msg = fn()
            if not ok:
                show_error(APP_NAME, msg)

        return _wrapper

    ttk.Button(root, text="打开工作台", command=_act(open_workspace)).pack(fill="x", padx=16, pady=3)
    ttk.Button(root, text="使用说明", command=_act(open_welcome)).pack(fill="x", padx=16, pady=3)
    ttk.Button(root, text="打开输出文件夹", command=open_output_folder).pack(fill="x", padx=16, pady=3)
    ttk.Button(root, text="自动化设置", command=open_automation_settings).pack(fill="x", padx=16, pady=3)
    ttk.Separator(root).pack(fill="x", padx=16, pady=8)

    def quit_app():
        stop_server()
        root.destroy()

    ttk.Button(root, text="退出", command=quit_app).pack(fill="x", padx=16, pady=(0, 12))

    ok, msg = open_workspace()
    if not ok:
        show_error(APP_NAME, msg)

    root.protocol("WM_DELETE_WINDOW", quit_app)
    root.mainloop()


def main():
    if sys.platform != "darwin":
        print("分镜适配启动器仅支持 macOS", file=sys.stderr)
        sys.exit(1)
    run_dock_ui()
