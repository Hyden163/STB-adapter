from __future__ import annotations

from pathlib import Path

from backend.models import FillResult, Shot, StoryboardHeader


def fill_template(
    template_path: Path,
    shots: list[Shot],
    artwork_index: dict[int, Path],
    output_path: Path,
    header: StoryboardHeader | None = None,
) -> FillResult:
    header = header or StoryboardHeader()
    suffix = template_path.suffix.lower()
    if suffix == ".pptx":
        from .pptx import fill_pptx

        return fill_pptx(template_path, shots, artwork_index, output_path, header)
    if suffix == ".key":
        from .keynote import fill_keynote

        return fill_keynote(template_path, shots, artwork_index, output_path, header)
    return FillResult(warnings=[f"不支持的模版格式: {suffix}"])