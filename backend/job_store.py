from __future__ import annotations

import json
from pathlib import Path

from backend.models import JobMeta

PROJECT_ROOT = Path(__file__).resolve().parent.parent
OUTPUT_ROOT = PROJECT_ROOT / "output"

META_FILENAME = "job_meta.json"


def job_dir(job_id: str) -> Path:
    return OUTPUT_ROOT / job_id


def meta_path(job_id: str) -> Path:
    return job_dir(job_id) / META_FILENAME


def save_job_meta(meta: JobMeta) -> None:
    path = meta_path(meta.job_id)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(meta.to_dict(), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def load_job_meta(job_id: str) -> JobMeta | None:
    path = meta_path(job_id)
    if not path.exists():
        return None
    data = json.loads(path.read_text(encoding="utf-8"))
    return JobMeta.from_dict(data)


def delete_job(job_id: str) -> bool:
    import shutil

    d = job_dir(job_id)
    if d.exists():
        shutil.rmtree(d)
        return True
    return False
