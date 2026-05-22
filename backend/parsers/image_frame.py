from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass
from pathlib import Path

from pptx.enum.shapes import MSO_SHAPE_TYPE
from pptx.oxml.ns import qn

from backend.parsers.image_fit import apply_artwork_with_template_fit
from backend.parsers.shape_walk import iter_all_shapes

_PIC_TAG = qn("p:pic")
_SPPR_TAG = qn("p:spPr")
_LN_TAG = qn("a:ln")


@dataclass
class FrameStyle:
    left: int
    top: int
    width: int
    height: int
    blip_fill_element: object | None = None
    sp_pr_element: object | None = None
    tree_index: int | None = None


def _element_ln(el) -> object | None:
    sp_pr = el.find(_SPPR_TAG)
    if sp_pr is None:
        return None
    return sp_pr.find(_LN_TAG)


def _ln_has_visible_stroke(ln_element) -> bool:
    if ln_element is None:
        return False
    w = ln_element.get("w")
    if w is None:
        return True
    try:
        return int(w) > 0
    except (TypeError, ValueError):
        return True


def _apply_ln_to_sp_pr(sp_pr, ln_element: object | None) -> None:
    if sp_pr is None or ln_element is None:
        return
    old = sp_pr.find(_LN_TAG)
    if old is not None:
        sp_pr.remove(old)
    sp_pr.append(deepcopy(ln_element))


def _border_ln_from_cell_mates(picture_shape, slide) -> object | None:
    pic_l = int(picture_shape.left)
    pic_t = int(picture_shape.top)
    pic_r = pic_l + int(picture_shape.width)
    pic_b = pic_t + int(picture_shape.height)
    pic_cx = (pic_l + pic_r) / 2
    pic_cy = (pic_t + pic_b) / 2

    best_ln = None
    best_score = None

    for mate in iter_all_shapes(slide.shapes):
        if mate is picture_shape:
            continue
        if mate.shape_type not in (
            MSO_SHAPE_TYPE.AUTO_SHAPE,
            MSO_SHAPE_TYPE.FREEFORM,
        ):
            continue
        ln = _element_ln(mate._element)
        if not _ln_has_visible_stroke(ln):
            continue
        sl, st = int(mate.left), int(mate.top)
        sr, sb = sl + int(mate.width), st + int(mate.height)
        if sr < pic_l - 120000 or sl > pic_r + 120000:
            continue
        if sb < pic_t - 120000 or st > pic_b + 120000:
            continue
        score = abs((sl + sr) / 2 - pic_cx) + abs((st + sb) / 2 - pic_cy)
        if best_score is None or score < best_score:
            best_score = score
            best_ln = ln

    return deepcopy(best_ln) if best_ln is not None else None


def _find_border_rect_mate(picture_shape, slide):
    pic_l = int(picture_shape.left)
    pic_t = int(picture_shape.top)
    pic_r = pic_l + int(picture_shape.width)
    pic_b = pic_t + int(picture_shape.height)

    best = None
    best_score = None
    for mate in iter_all_shapes(slide.shapes):
        if mate is picture_shape:
            continue
        if mate.shape_type not in (
            MSO_SHAPE_TYPE.AUTO_SHAPE,
            MSO_SHAPE_TYPE.FREEFORM,
        ):
            continue
        if not _ln_has_visible_stroke(_element_ln(mate._element)):
            continue
        sl, st = int(mate.left), int(mate.top)
        sr, sb = sl + int(mate.width), st + int(mate.height)
        if sr < pic_l - 200000 or sl > pic_r + 200000:
            continue
        if sb < pic_t - 200000 or st > pic_b + 200000:
            continue
        score = abs(sl - pic_l) + abs(st - pic_t) + abs(sr - pic_r) + abs(sb - pic_b)
        if best_score is None or score < best_score:
            best_score = score
            best = mate
    return best


def snapshot_frame(shape, slide=None) -> FrameStyle:
    el = shape._element
    parent = el.getparent()
    index = list(parent).index(el) if parent is not None else None

    blip_fill = None
    sp_pr = None
    try:
        blip_fill = deepcopy(shape._pic.blipFill)
        sp_pr = deepcopy(el.find(_SPPR_TAG))
    except Exception:
        pass

    if sp_pr is not None and _element_ln(el) is None and slide is not None:
        mate_ln = _border_ln_from_cell_mates(shape, slide)
        if mate_ln is not None:
            _apply_ln_to_sp_pr(sp_pr, mate_ln)

    return FrameStyle(
        left=int(shape.left),
        top=int(shape.top),
        width=int(shape.width),
        height=int(shape.height),
        blip_fill_element=blip_fill,
        sp_pr_element=sp_pr,
        tree_index=index,
    )


def restore_frame(shape, frame: FrameStyle) -> None:
    shape.left = frame.left
    shape.top = frame.top
    shape.width = frame.width
    shape.height = frame.height


def _restore_sp_pr(el, sp_pr_copy: object | None) -> None:
    if sp_pr_copy is None:
        return
    old = el.find(_SPPR_TAG)
    if old is not None:
        el.remove(old)
    el.append(deepcopy(sp_pr_copy))


def _align_border_rect(slide, picture_shape, frame: FrameStyle) -> None:
    """将同格描边矩形与画稿框对齐，避免边框错位或消失。"""
    mate = _find_border_rect_mate(picture_shape, slide)
    if mate is None:
        return
    mate.left = frame.left
    mate.top = frame.top
    mate.width = frame.width
    mate.height = frame.height


def _finalize_picture(shape, frame: FrameStyle, slide) -> None:
    restore_frame(shape, frame)
    _restore_sp_pr(shape._element, frame.sp_pr_element)
    _align_border_rect(slide, shape, frame)


def shape_has_image_content(shape) -> bool:
    if shape.shape_type == MSO_SHAPE_TYPE.GROUP:
        return False
    if shape.shape_type in (
        MSO_SHAPE_TYPE.PICTURE,
        MSO_SHAPE_TYPE.PLACEHOLDER,
        MSO_SHAPE_TYPE.LINKED_PICTURE,
        MSO_SHAPE_TYPE.MEDIA,
    ):
        return True
    el = shape._element
    if el.tag == _PIC_TAG:
        return True
    if el.findall(f".//{qn('a:blip')}"):
        return True
    try:
        shape.image  # noqa: B018
        return True
    except Exception:
        return False


def _replace_in_place(shape, art_path: Path, frame: FrameStyle) -> bool:
    if not hasattr(shape, "_pic") or frame.blip_fill_element is None:
        return False
    try:
        apply_artwork_with_template_fit(
            shape,
            art_path,
            (frame.width, frame.height),
            frame.blip_fill_element,
        )
        return True
    except Exception:
        return False


def _replace_rebuild(
    slide, shape, art_path: Path, frame: FrameStyle, slide_ref
) -> bool:
    old_el = shape._element
    parent = old_el.getparent()
    if parent is None:
        return False
    index = (
        frame.tree_index
        if frame.tree_index is not None
        else list(parent).index(old_el)
    )
    parent.remove(old_el)

    new_shape = slide.shapes.add_picture(
        str(art_path.resolve()),
        frame.left,
        frame.top,
        width=frame.width,
        height=frame.height,
    )

    if frame.blip_fill_element is not None:
        try:
            apply_artwork_with_template_fit(
                new_shape,
                art_path,
                (frame.width, frame.height),
                frame.blip_fill_element,
            )
        except Exception:
            pass

    _finalize_picture(new_shape, frame, slide_ref)

    new_el = new_shape._element
    if new_el.getparent() is not None:
        new_el.getparent().remove(new_el)
    parent.insert(index, new_el)
    return True


def replace_cell_image(
    slide,
    shape,
    art_path: Path,
    cache_dir: Path | None = None,
) -> bool:
    """
    仅替换画稿位图并按模版占位方式等比适配；完整保留 spPr 描边与同格边框矩形。
    """
    del cache_dir
    frame = snapshot_frame(shape, slide)

    if _replace_in_place(shape, art_path, frame):
        _finalize_picture(shape, frame, slide)
        return True

    if _replace_rebuild(slide, shape, art_path, frame, slide):
        return True

    return False
