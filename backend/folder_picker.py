"""macOS 原生文件夹选择（AppleScript choose folder）。"""
from __future__ import annotations

import platform
import subprocess


def _escape_applescript_string(s: str) -> str:
    return s.replace("\\", "\\\\").replace('"', '\\"')


def pick_folder_mac(
    prompt: str = "请选择导出文件夹",
    default_path: str | None = None,
    timeout: int = 300,
) -> tuple[str | None, bool, list[str]]:
    """
    弹出系统选文件夹对话框。
    返回 (posix_path, cancelled, warnings)。
    """
    warnings: list[str] = []
    if platform.system() != "Darwin":
        return None, False, ["文件夹选择对话框仅支持 macOS"]

    prompt_esc = _escape_applescript_string(prompt)
    default_clause = ""
    if default_path and default_path.strip():
        p = _escape_applescript_string(default_path.strip())
        default_clause = f' default location (POSIX file "{p}" as alias)'

    script = f'''
    try
        set chosen to choose folder with prompt "{prompt_esc}"{default_clause}
        return POSIX path of chosen
    on error number -128
        return ""
    end try
    '''
    try:
        result = subprocess.run(
            ["osascript", "-e", script],
            capture_output=True,
            text=True,
            timeout=timeout,
        )
    except subprocess.TimeoutExpired:
        return None, False, ["选择文件夹超时，请重试"]
    except FileNotFoundError:
        return None, False, ["osascript 不可用"]

    if result.returncode != 0:
        err = (result.stderr or result.stdout or "").strip()
        return None, False, [f"无法打开文件夹选择对话框: {err}"]

    path = (result.stdout or "").strip()
    if not path:
        return None, True, warnings
    return path, False, warnings
