import sys
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.models import JobMeta
from backend.pipeline import _resolve_storyboard_base_slides


def test_caps_template_slides_to_required_pages():
    """模版 6 页预览、28 张画稿只需 4 页分镜时，归总替换截止应为 4。"""
    meta = JobMeta(
        job_id="j1",
        status="awaiting_confirm",
        template_suffix=".key",
        working_path="working.key",
        storyboard_slide_count=6,
        summary_slide_count=2,
    )
    work = Path("/tmp/working.key")
    with patch("backend.pipeline._working_slide_count", return_value=8):
        base, warnings = _resolve_storyboard_base_slides(
            meta, work, artwork_count=28
        )
    assert base == 4
    assert any("4" in w and "6" in w for w in warnings)


def test_first_summary_uses_capped_pin():
    meta = JobMeta(
        job_id="j2",
        status="awaiting_confirm",
        template_suffix=".key",
        working_path="working.key",
        storyboard_slide_count=6,
        summary_slide_count=0,
    )
    work = Path("/tmp/working.key")
    with patch("backend.pipeline._working_slide_count", return_value=6):
        base, _ = _resolve_storyboard_base_slides(meta, work, artwork_count=28)
    assert base == 4
