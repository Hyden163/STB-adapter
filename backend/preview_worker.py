from __future__ import annotations

import json
import threading
import traceback
from pathlib import Path
from typing import Any

from backend.job_store import job_dir
from backend.models import StoryboardHeader
from backend.pipeline import run_preview_job

_lock = threading.Lock()
_threads: dict[str, threading.Thread] = {}

PROGRESS_FILE = "progress.json"


def _progress_path(job_id: str) -> Path:
    return job_dir(job_id) / PROGRESS_FILE


def write_progress(job_id: str, **fields: Any) -> None:
    path = _progress_path(job_id)
    path.parent.mkdir(parents=True, exist_ok=True)
    data: dict[str, Any] = {"job_id": job_id}
    if path.exists():
        try:
            data.update(json.loads(path.read_text(encoding="utf-8")))
        except Exception:
            pass
    data.update(fields)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def get_progress(job_id: str) -> dict[str, Any] | None:
    path = _progress_path(job_id)
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None


def _run(
    job_id: str,
    artwork_dir: Path,
    template_path: Path,
    description_path: Path,
    uploaded_artwork_dir: Path | None,
    header: StoryboardHeader | None = None,
) -> None:
    def on_progress(step: str, message: str) -> None:
        write_progress(job_id, status="processing", step=step, message=message)

    try:
        on_progress("start", "开始处理…")
        result = run_preview_job(
            artwork_dir=artwork_dir,
            template_path=template_path,
            description_path=description_path,
            uploaded_artwork_dir=uploaded_artwork_dir,
            job_id=job_id,
            progress_callback=on_progress,
            header=header,
        )
        html_url = (
            f"/output/{job_id}/index.html"
            if result.status == "awaiting_confirm"
            else None
        )
        write_progress(
            job_id,
            status=result.status,
            step="done",
            message="处理完成",
            ok=result.status == "awaiting_confirm" and result.filled_image_count > 0,
            preview_images=[img.to_dict() for img in result.preview_images],
            shot_count=result.shot_count,
            filled_image_count=result.filled_image_count,
            filled_text_count=result.filled_text_count,
            warnings=result.warnings,
            preview_export_ok=bool(result.preview_images),
            html_storyboard_url=html_url,
            error=None
            if result.filled_image_count > 0
            else "未能将画稿填入模版，请查看下方提示",
        )
    except Exception as e:
        traceback.print_exc()
        write_progress(
            job_id,
            status="failed",
            step="error",
            message=str(e),
            ok=False,
            error=str(e),
            warnings=[str(e)],
        )


def start_preview_task(
    job_id: str,
    artwork_dir: Path,
    template_path: Path,
    description_path: Path,
    uploaded_artwork_dir: Path | None = None,
    header: StoryboardHeader | None = None,
) -> None:
    write_progress(
        job_id,
        status="processing",
        step="queued",
        message="任务已排队…",
        ok=False,
        preview_images=[],
        warnings=[],
    )
    thread = threading.Thread(
        target=_run,
        args=(
            job_id,
            artwork_dir,
            template_path,
            description_path,
            uploaded_artwork_dir,
            header,
        ),
        daemon=True,
    )
    with _lock:
        _threads[job_id] = thread
    thread.start()
