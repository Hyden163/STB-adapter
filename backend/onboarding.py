"""首次启动引导完成状态。"""
from __future__ import annotations

import json
from pathlib import Path

from backend.paths import ONBOARDING_FILE


def is_onboarding_complete() -> bool:
    if not ONBOARDING_FILE.exists():
        return False
    try:
        data = json.loads(ONBOARDING_FILE.read_text(encoding="utf-8"))
        return bool(data.get("complete"))
    except (json.JSONDecodeError, OSError):
        return False


def mark_onboarding_complete() -> None:
    ONBOARDING_FILE.parent.mkdir(parents=True, exist_ok=True)
    ONBOARDING_FILE.write_text(
        json.dumps({"complete": True}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def onboarding_status() -> dict:
    return {"complete": is_onboarding_complete()}
