"""
已弃用：主流程不再将 .key 导出为 PPTX（会破坏 Mobil 模版画框与比例）。
保留本模块仅供本地调试；应用代码请勿调用 export_key_to_pptx。
"""
from __future__ import annotations

import hashlib
import multiprocessing as mp
import shutil
import subprocess
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
CACHE_DIR = PROJECT_ROOT / "cache" / "key_to_pptx"


def _file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def cached_pptx_for_key(key_path: Path) -> Path:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    digest = _file_sha256(key_path)
    return CACHE_DIR / f"{digest}.pptx"


def _kill_keynote() -> None:
    try:
        subprocess.run(
            ["osascript", "-e", 'tell application "Keynote" to quit'],
            capture_output=True,
            timeout=8,
        )
    except Exception:
        pass
    try:
        subprocess.run(["pkill", "-x", "Keynote"], capture_output=True, timeout=5)
    except Exception:
        pass


def _export_worker(key_str: str, pptx_str: str, q: mp.Queue) -> None:
    from backend.fillers.keynote import _export_keynote_to_pptx

    warnings = _export_keynote_to_pptx(Path(key_str), Path(pptx_str))
    ok = Path(pptx_str).exists()
    q.put((ok, warnings))


def export_key_to_pptx(key_path: Path, pptx_path: Path, timeout: int = 75) -> list[str]:
    """
    将 .key 转为 .pptx。使用全局缓存 + 独立进程硬超时，避免 Keynote 弹窗拖死请求。
    """
    key_path = key_path.resolve()
    pptx_path = pptx_path.resolve()
    pptx_path.parent.mkdir(parents=True, exist_ok=True)

    cached = cached_pptx_for_key(key_path)
    if cached.exists() and cached.stat().st_size > 0:
        shutil.copy2(cached, pptx_path)
        return [f"已使用缓存的 PPTX 模版（{cached.name[:8]}…）"]

    ctx = mp.get_context("spawn")
    q: mp.Queue = ctx.Queue()
    proc = ctx.Process(
        target=_export_worker,
        args=(str(key_path), str(pptx_path), q),
        daemon=True,
    )
    proc.start()
    proc.join(timeout)

    if proc.is_alive():
        proc.terminate()
        proc.join(5)
        if proc.is_alive():
            proc.kill()
            proc.join(2)
        _kill_keynote()
        return [
            f"Keynote 导出 PPTX 超时（{timeout}s）。"
            "请关闭 Keynote 后重试，或在页面同时上传已导出的 .pptx 模版以跳过此步骤。"
        ]

    if not q.empty():
        ok, warnings = q.get_nowait()
        if ok and pptx_path.exists():
            try:
                shutil.copy2(pptx_path, cached)
            except Exception:
                pass
            return list(warnings)
        return list(warnings) + ["Keynote 未生成 PPTX 文件"]

    _kill_keynote()
    return ["Keynote 导出进程异常结束，请重试或改用 .pptx 模版"]
