from __future__ import annotations

from pathlib import Path

from pptx import Presentation
from pptx.util import Pt

from backend.models import FillResult
from backend.parsers.summary_layout import SummaryCell


def _blank_layout(prs: Presentation):
    for layout in prs.slide_layouts:
        name = (layout.name or "").lower()
        if "blank" in name or "空白" in name:
            return layout
    return prs.slide_layouts[-1]


def _clear_slide(slide) -> None:
    for shape in list(slide.shapes):
        try:
            sp = shape.element
            sp.getparent().remove(sp)
        except Exception:
            pass


def fill_pptx_summary_slides(
    working_path: Path,
    pages: list[list[SummaryCell]],
    *,
    storyboard_slide_count: int,
    existing_summary_slides: int = 0,
) -> FillResult:
    warnings: list[str] = []
    if not pages:
        return FillResult(warnings=["归总页布局为空"], filled_image_count=0)

    prs = Presentation(str(working_path))
    base = max(0, int(storyboard_slide_count))
    del existing_summary_slides  # pipeline 已按文档实际页数校正 base
    while len(prs.slides) > base:
        r_id = prs.slides._sldIdLst[-1].rId
        prs.part.drop_rel(r_id)
        del prs.slides._sldIdLst[-1]

    layout = _blank_layout(prs)
    filled = 0
    for page_cells in pages:
        slide = prs.slides.add_slide(layout)
        _clear_slide(slide)
        for cell in page_cells:
            if not cell.image_path.is_file():
                warnings.append(f"shot{cell.shot_number:02d}: 画稿文件不存在")
                continue
            slide.shapes.add_picture(
                str(cell.image_path.resolve()),
                Pt(cell.image_x),
                Pt(cell.image_y),
                width=Pt(cell.image_w),
                height=Pt(cell.image_h),
            )
            tb = slide.shapes.add_textbox(
                Pt(cell.label_x),
                Pt(cell.label_y),
                Pt(cell.label_w),
                Pt(cell.label_h),
            )
            tb.text_frame.text = cell.label
            filled += 1

    prs.save(str(working_path))
    warnings.append(
        f"已替换归总页：保留前 {base} 页分镜，追加 {len(pages)} 页归总画稿（共 {filled} 格）。"
    )
    return FillResult(
        warnings=warnings,
        filled_image_count=filled,
        filled_text_count=len(pages),
    )
