from __future__ import annotations

from pathlib import Path

from pptx import Presentation

from backend.models import FillResult, Shot, StoryboardHeader
from backend.parsers.header_meta import fill_pptx_slide_header
from backend.parsers.cell_collect import collect_slide_cell_units
from backend.parsers.grid_layout import PER_PAGE
from backend.parsers.image_frame import replace_cell_image, shape_has_image_content
from backend.parsers.shot_text import apply_text_to_template_cell, template_cell_is_vo_only
from backend.parsers.text_style import (
    capture_deck_canonical_styles,
    set_text_with_template_style,
)
from backend.style.cinema_fill import apply_pptx_cinema_surfaces


def _read_shape_text(shape) -> str:
    if not shape.has_text_frame:
        return ""
    try:
        return shape.text_frame.text or ""
    except Exception:
        return ""


def fill_pptx(
    template_path: Path,
    shots: list[Shot],
    artwork_index: dict[int, Path],
    output_path: Path,
    header: StoryboardHeader | None = None,
) -> FillResult:
    header = header or StoryboardHeader()
    warnings: list[str] = []
    filled_images = 0
    filled_texts = 0
    filled_header_fields = 0
    prs = Presentation(str(template_path))
    slide_count = len(prs.slides)
    shot_map = {s.shot_number: s for s in shots}

    if slide_count == 0:
        return FillResult(warnings=["模版没有幻灯片"], filled_image_count=0)

    cache_dir = output_path.parent / "_cache"
    cache_dir.mkdir(parents=True, exist_ok=True)

    deck_shot_style, deck_desc_style = capture_deck_canonical_styles(prs)

    for page_idx in range(slide_count):
        page_num = page_idx + 1
        slide = prs.slides[page_idx]
        apply_pptx_cinema_surfaces(slide)
        filled_header_fields += fill_pptx_slide_header(slide, header)
        units = collect_slide_cell_units(slide)

        if len(units) < PER_PAGE:
            warnings.append(
                f"第 {page_num} 页画稿格仅 {len(units)} 个，期望 {PER_PAGE} 个（4×2）"
            )

        for cell_i, unit in enumerate(units[:PER_PAGE]):
            shot_num = (page_num - 1) * PER_PAGE + cell_i + 1
            art_path = artwork_index.get(shot_num)

            if not art_path:
                warnings.append(f"shot{shot_num:02d}: 无画稿且无占位图")
            elif replace_cell_image(
                slide, unit.picture, art_path, cache_dir=cache_dir
            ):
                filled_images += 1
            else:
                warnings.append(f"shot{shot_num:02d}: 图片替换失败")

            if not unit.text_shapes:
                warnings.append(f"shot{shot_num:02d}: 未找到描述文本框")
                continue

            cell_filled = False
            # 先填 Shot/描述框，避免仅 VO 框被遍历后误判为未写入
            ordered_shapes = sorted(
                unit.text_shapes,
                key=lambda s: template_cell_is_vo_only(_read_shape_text(s)),
            )
            for text_shape in ordered_shapes:
                template_text = _read_shape_text(text_shape)
                if template_cell_is_vo_only(template_text):
                    continue
                fill_text = apply_text_to_template_cell(
                    shot_num, shot_map, template_text
                )
                if fill_text is None:
                    continue
                if set_text_with_template_style(
                    text_shape,
                    fill_text,
                    shot_num,
                    template_text=template_text,
                    shot_style=deck_shot_style,
                    desc_style=deck_desc_style,
                ):
                    cell_filled = True
            if cell_filled:
                filled_texts += 1
            elif unit.text_shapes:
                warnings.append(f"shot{shot_num:02d}: 描述文本未写入")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(output_path))
    if filled_header_fields == 0 and slide_count > 0:
        warnings.append("未在模版中找到页眉表格（Client/Title/Spot/Date）")

    return FillResult(
        warnings=warnings,
        filled_image_count=filled_images,
        filled_text_count=filled_texts,
        filled_header_fields=filled_header_fields,
    )
