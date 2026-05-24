from __future__ import annotations

from pathlib import Path

from backend.fillers.keynote_summary import fill_keynote_summary_slides
from backend.fillers.pptx_summary import fill_pptx_summary_slides
from backend.models import FillResult
from backend.parsers.summary_layout import SummaryCell


def add_summary_pages(
    working_path: Path,
    pages: list[list[SummaryCell]],
    *,
    storyboard_slide_count: int,
    existing_summary_slides: int = 0,
) -> FillResult:
    suffix = working_path.suffix.lower()
    if suffix == ".key":
        return fill_keynote_summary_slides(
            working_path,
            pages,
            storyboard_slide_count=storyboard_slide_count,
            existing_summary_slides=existing_summary_slides,
        )
    if suffix == ".pptx":
        return fill_pptx_summary_slides(
            working_path,
            pages,
            storyboard_slide_count=storyboard_slide_count,
            existing_summary_slides=existing_summary_slides,
        )
    return FillResult(
        warnings=[f"不支持的模版格式: {suffix}"],
        filled_image_count=0,
    )
