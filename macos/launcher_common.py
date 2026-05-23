"""启动器共用逻辑（菜单栏 / Dock 窗口模式）。"""
from __future__ import annotations

import subprocess
import webbrowser

from macos.constants import APP_URL, WELCOME_URL
from macos.server_manager import start_server


def workspace_url() -> str:
    from backend.onboarding import is_onboarding_complete

    return APP_URL if is_onboarding_complete() else WELCOME_URL


def ensure_server_started() -> tuple[bool, str]:
    return start_server()


def open_workspace() -> tuple[bool, str]:
    ok, msg = ensure_server_started()
    if ok:
        webbrowser.open(workspace_url())
    return ok, msg


def open_welcome() -> tuple[bool, str]:
    ok, msg = ensure_server_started()
    if ok:
        webbrowser.open(WELCOME_URL)
    return ok, msg


def open_output_folder() -> None:
    from backend.paths import OUTPUT_ROOT

    OUTPUT_ROOT.mkdir(parents=True, exist_ok=True)
    subprocess.run(["open", str(OUTPUT_ROOT)], check=False)


def open_automation_settings() -> None:
    subprocess.run(
        [
            "open",
            "x-apple.systempreferences:com.apple.preference.security?Privacy_Automation",
        ],
        check=False,
    )


def show_error(title: str, message: str) -> None:
    try:
        import rumps

        rumps.alert(title, message, ok=True)
        return
    except ImportError:
        pass
    try:
        import tkinter as tk
        from tkinter import messagebox

        root = tk.Tk()
        root.withdraw()
        messagebox.showerror(title, message, parent=root)
        root.destroy()
    except Exception:
        print(f"{title}: {message}", flush=True)
