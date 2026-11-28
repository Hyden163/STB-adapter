from __future__ import annotations

import os
import signal
import subprocess
import threading
from typing import Optional


class JobStopped(RuntimeError):
    """任务被用户点「停止」打断。"""

    def __init__(self) -> None:
        super().__init__("已停止")


_lock = threading.Lock()
_proc: Optional[subprocess.Popen] = None
_mode: Optional[str] = None
_stopped = False


def current_proc() -> Optional[subprocess.Popen]:
    return _proc


def current_mode() -> Optional[str]:
    return _mode


def run_cmd(cmd: list[str], mode: str, *, timeout: Optional[float] = None) -> str:
    """启动可取消子进程；被 stop 时抛 JobStopped。"""
    global _proc, _mode, _stopped
    with _lock:
        if _proc is not None and _proc.poll() is None:
            raise RuntimeError("已有任务在进行中，请先停止或等它结束。")
        _stopped = False
        _mode = mode
        _proc = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            start_new_session=True,
        )
        proc = _proc

    was_stopped = False
    try:
        stdout, stderr = proc.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        stop_current()
        raise
    finally:
        with _lock:
            if _proc is proc:
                _proc = None
                was_stopped = _stopped
                _mode = None
                _stopped = False
            else:
                was_stopped = _stopped

    # communicate 返回后：停止标志或负退出码（信号）→ JobStopped
    if was_stopped or (proc.returncode is not None and proc.returncode < 0):
        raise JobStopped()

    out = (stdout or "").strip()
    err = (stderr or "").strip()
    if proc.returncode != 0:
        raise RuntimeError(err or out or f"退出码 {proc.returncode}")
    return out


def stop_current() -> dict:
    """终止当前任务（含进程组）。无任务时仍 ok。"""
    global _proc, _stopped
    with _lock:
        proc = _proc
        if proc is None or proc.poll() is not None:
            _proc = None
            return {"ok": True, "message": "没有进行中的操作"}
        _stopped = True
    try:
        try:
            os.killpg(proc.pid, signal.SIGTERM)
        except ProcessLookupError:
            try:
                proc.terminate()
            except Exception:
                pass
        try:
            proc.wait(timeout=2)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                proc.kill()
            proc.wait(timeout=2)
    except Exception:  # noqa: BLE001
        pass
    return {"ok": True}
