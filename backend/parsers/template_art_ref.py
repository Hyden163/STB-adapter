from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

# 无模版信息时的回退（宽屏画稿框）
DEFAULT_FRAME_H_OVER_W = 9 / 16
DEFAULT_FIT_MODE = "cover"


@dataclass(frozen=True)
class TemplateArtRef:
    """与分镜模版画稿框一致：高/宽比例 + cover/contain 裁切方式。"""

    frame_height_over_width: float
    fit_mode: str


def _default_ref() -> TemplateArtRef:
    return TemplateArtRef(DEFAULT_FRAME_H_OVER_W, DEFAULT_FIT_MODE)


def _from_pptx(template_path: Path, page_index: int) -> TemplateArtRef:
    from pptx import Presentation

    from backend.parsers.cell_collect import collect_slide_cell_units
    from backend.parsers.image_fit import template_fit_mode

    prs = Presentation(str(template_path))
    if page_index < 0 or page_index >= len(prs.slides):
        return _default_ref()
    units = collect_slide_cell_units(prs.slides[page_index])
    if not units:
        return _default_ref()
    pic = units[0].picture
    w, h = int(pic.width), int(pic.height)
    if w <= 0:
        return _default_ref()
    return TemplateArtRef(h / w, template_fit_mode(pic))


def _from_keynote_scan(template_path: Path, page: int) -> TemplateArtRef:
    from backend.fillers.keynote import _scan_keynote_layout

    images, _, _ = _scan_keynote_layout(template_path, page)
    refs = images.get(page, [])
    if not refs:
        return _default_ref()
    sized = [r for r in refs if r.width and r.height and r.width > 0]
    if not sized:
        return _default_ref()
    aw = sum(float(r.width) for r in sized) / len(sized)
    ah = sum(float(r.height) for r in sized) / len(sized)
    aspect = ah / aw

    fit_mode = DEFAULT_FIT_MODE
    pptx_sidecar = template_path.with_suffix(".pptx")
    if pptx_sidecar.is_file():
        fit_mode = _from_pptx(pptx_sidecar, page - 1).fit_mode

    return TemplateArtRef(aspect, fit_mode)


def load_template_art_ref(
    template_path: Path,
    *,
    page: int = 1,
) -> tuple[TemplateArtRef, list[str]]:
    """
    从分镜模版读取画稿框比例与裁切方式（与主流程填充一致）。
 优先 .pptx；.key 则扫描占位框尺寸，裁切方式尽量从同目录 .pptx 读取。
    """
    warnings: list[str] = []
    path = template_path.resolve()
    if not path.is_file():
        warnings.append(f"模版不存在，归总页使用默认画稿比例: {path}")
        return _default_ref(), warnings

    suffix = path.suffix.lower()
    try:
        if suffix == ".pptx":
            ref = _from_pptx(path, page - 1)
            warnings.append(
                f"归总页画稿与分镜一致：{'裁切填满' if ref.fit_mode == 'cover' else '完整适配'} "
                f"（框高宽比 {ref.frame_height_over_width:.3f}）"
            )
            return ref, warnings
        if suffix == ".key":
            ref = _from_keynote_scan(path, page)
            warnings.append(
                f"归总页画稿与分镜一致（Keynote 框扫描，高宽比 {ref.frame_height_over_width:.3f}）；"
                f"{'裁切填满' if ref.fit_mode == 'cover' else '完整适配'}"
            )
            return ref, warnings
    except Exception as e:
        warnings.append(f"读取模版画稿参数失败: {e}")

    warnings.append("未知模版格式，归总页使用默认画稿比例")
    return _default_ref(), warnings


def load_template_art_ref_for_job(
    job_dir: Path,
    template_suffix: str,
) -> tuple[TemplateArtRef, list[str]]:
    """优先 job incoming 模版，否则 working 文件。"""
    incoming = job_dir / "incoming" / f"template{template_suffix}"
    if incoming.is_file():
        return load_template_art_ref(incoming, page=1)
    working_key = job_dir / "working.key"
    working_pptx = job_dir / "working.pptx"
    if template_suffix == ".key" and working_key.is_file():
        return load_template_art_ref(working_key, page=1)
    if working_pptx.is_file():
        return load_template_art_ref(working_pptx, page=1)
    return _default_ref(), ["未找到模版文件，归总页使用默认画稿比例"]
