"""macOS 原生文件夹选择（Finder + AppleScript，独立子进程弹出对话框）。"""
from __future__ import annotations

import os
import platform
import subprocess
import sys
import tempfile
from pathlib import Path

from backend.paths import PROJECT_ROOT


def _escape_applescript_string(s: str) -> str:
    return s.replace("\\", "\\\\").replace('"', '\\"')


def _validated_default_dir(default_path: str | None) -> str | None:
    if not default_path or not default_path.strip():
        return None
    p = Path(default_path.strip()).expanduser()
    try:
        p = p.resolve()
    except OSError:
        return None
    return str(p) if p.is_dir() else None


def _build_choose_folder_script(prompt: str, default_dir: str | None) -> str:
    prompt_esc = _escape_applescript_string(prompt)
    if default_dir:
        dir_esc = _escape_applescript_string(default_dir)
        choose_block = f'''
        try
            set defaultAlias to POSIX file "{dir_esc}" as alias
            set chosenFolder to choose folder with prompt "{prompt_esc}" default location defaultAlias
        on error
            set chosenFolder to choose folder with prompt "{prompt_esc}"
        end try
        '''
    else:
        choose_block = f'set chosenFolder to choose folder with prompt "{prompt_esc}"'

    return f'''
try
    tell application "Finder"
        activate
    end tell
    delay 0.2
    tell application "Finder"
        {choose_block.strip()}
        return POSIX path of (chosenFolder as alias)
    end tell
on error number -128
    return ""
end try
'''


def _run_osascript(script: str, *, timeout: int) -> subprocess.CompletedProcess[str]:
    with tempfile.NamedTemporaryFile(
        mode="w",
        suffix=".applescript",
        delete=False,
        encoding="utf-8",
    ) as tf:
        tf.write(script)
        script_path = tf.name
    try:
        return subprocess.run(
            ["/usr/bin/osascript", script_path],
            capture_output=True,
            text=True,
            timeout=timeout,
            start_new_session=True,
        )
    finally:
        Path(script_path).unlink(missing_ok=True)


def pick_folder_mac_in_process(
    prompt: str = "请选择文件夹",
    default_path: str | None = None,
    timeout: int = 300,
) -> tuple[str | None, bool, list[str]]:
    """
    在当前进程中弹出 Finder 选文件夹对话框。
    返回 (posix_path, cancelled, warnings)。
    """
    warnings: list[str] = []
    if platform.system() != "Darwin":
        return None, False, ["文件夹选择对话框仅支持 macOS"]

    default_dir = _validated_default_dir(default_path)
    if default_path and default_path.strip() and not default_dir:
        warnings.append("上次路径无效，已忽略默认位置")

    script = _build_choose_folder_script(prompt, default_dir)
    try:
        result = _run_osascript(script, timeout=timeout)
    except subprocess.TimeoutExpired:
        return None, False, ["选择文件夹超时，请重试"]
    except FileNotFoundError:
        return None, False, ["osascript 不可用"]

    if result.returncode != 0:
        err = (result.stderr or result.stdout or "").strip()
        hint = (
            "若反复失败：请在「系统设置 → 隐私与安全性 → 自动化」中允许 "
            "终端或「分镜适配」控制 Finder；也可手动粘贴文件夹路径。"
        )
        return None, False, [f"无法打开文件夹选择对话框: {err or '未知错误'}", hint]

    path = (result.stdout or "").strip()
    if not path:
        return None, True, warnings
    return path, False, warnings


def pick_folder_mac(
    prompt: str = "请选择文件夹",
    default_path: str | None = None,
    timeout: int = 300,
) -> tuple[str | None, bool, list[str]]:
    """
    在独立 Python 子进程中弹出对话框，避免 uvicorn 后台线程无法显示 GUI。
    """
    if platform.system() != "Darwin":
        return None, False, ["文件夹选择对话框仅支持 macOS"]

    cmd = [
        sys.executable,
        "-m",
        "backend.folder_picker_worker",
        prompt,
        default_path or "",
    ]
    root = str(PROJECT_ROOT)
    env = os.environ.copy()
    prev_path = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = root if not prev_path else f"{root}{os.pathsep}{prev_path}"
    env.setdefault("STB_ROOT", root)

    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout + 30,
            start_new_session=True,
            cwd=root,
            env=env,
        )
    except subprocess.TimeoutExpired:
        return None, False, ["选择文件夹超时，请重试"]
    except FileNotFoundError:
        return None, False, ["无法启动文件夹选择进程"]

    out = (result.stdout or "").strip()
    if out == "__CANCELLED__":
        return None, True, []
    if out.startswith("__ERROR__:"):
        msg = out[len("__ERROR__:") :].strip()
        return None, False, [msg] if msg else ["无法打开文件夹选择对话框"]
    if result.returncode != 0 and not out:
        err = (result.stderr or "").strip()
        if err:
            inline_path, inline_cancelled, inline_warnings = pick_folder_mac_in_process(
                prompt=prompt,
                default_path=default_path,
                timeout=timeout,
            )
            if inline_path or inline_cancelled:
                return inline_path, inline_cancelled, inline_warnings
        return None, False, [
            f"无法打开文件夹选择对话框: {err or '子进程异常退出'}",
            "也可在输入框中手动粘贴素材文件夹路径。",
        ]
    if not out:
        return None, True, []
    return out, False, []
