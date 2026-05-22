from __future__ import annotations

"""
收集每页分镜格：(画稿, 该格全部描述文本框)。
常见 Mobil 模版：8 张画稿 + 8 个纯 VO 框 + 8 个 Shot/描述框（分两行排列）。
"""

from dataclasses import dataclass

from backend.parsers.image_frame import shape_has_image_content
from backend.parsers.shape_sort import grid_sort_key, sort_shapes_grid
from backend.parsers.shape_walk import iter_all_shapes
from backend.parsers.shot_text import template_cell_is_vo_only

# 画稿下方约 2.5 英寸内的文本框视为同一格
MAX_BELOW_EMU = 2_400_000
HORIZ_FACTOR = 1.8


@dataclass
class CellUnit:
    picture: object
    text_shapes: list
    sort_key: tuple


def _read_text(shape) -> str:
    if not getattr(shape, "has_text_frame", False):
        return ""
    try:
        return shape.text_frame.text or ""
    except Exception:
        return ""


def _center_x(shape) -> float:
    return shape.left + shape.width / 2


def _is_text_shape(shape) -> bool:
    return bool(getattr(shape, "has_text_frame", False)) and not shape_has_image_content(
        shape
    )


def _slide_pictures_and_texts(slide) -> tuple[list, list]:
    all_shapes = list(iter_all_shapes(slide.shapes))
    pics = [s for s in all_shapes if shape_has_image_content(s)]
    texts = [s for s in all_shapes if _is_text_shape(s)]
    return pics, texts


def _nearby_texts_for_picture(
    picture, all_texts: list, used: set[int]
) -> list:
    pic_cx = _center_x(picture)
    pic_top = int(picture.top)
    pic_bottom = int(picture.top) + int(picture.height)
    half_w = int(picture.width) / 2 * HORIZ_FACTOR

    candidates: list[tuple[float, float, object]] = []
    for t in all_texts:
        if id(t) in used:
            continue
        tcx = _center_x(t)
        if abs(tcx - pic_cx) > half_w:
            continue
        t_top = int(t.top)
        t_bottom = t_top + int(t.height)
        if t_bottom < pic_top - 150000:
            continue
        if t_top > pic_bottom + MAX_BELOW_EMU:
            continue
        vdist = max(0, t_top - pic_bottom)
        hdist = abs(tcx - pic_cx)
        candidates.append((vdist, hdist, t))

    candidates.sort(key=lambda c: (c[0], c[1]))
    result = []
    for _, _, t in candidates:
        result.append(t)
        used.add(id(t))
    return result


def _assign_vo_shot_bands(pictures: list, text_shapes: list) -> list[CellUnit] | None:
    """
    VO 行 + Shot 行（各 8 个）按网格序与画稿一一对应，避免 2*i 误配相邻 VO。
    """
    vo_boxes = [t for t in text_shapes if template_cell_is_vo_only(_read_text(t))]
    shot_boxes = [
        t for t in text_shapes if not template_cell_is_vo_only(_read_text(t))
    ]

    if len(vo_boxes) + len(shot_boxes) != len(text_shapes):
        return None

    n = len(pictures)
    if len(shot_boxes) != n:
        return None
    if vo_boxes and len(vo_boxes) != n:
        return None

    used_vo: set[int] = set()
    used_shot: set[int] = set()
    units: list[CellUnit] = []
    for pic in pictures:
        cell_texts: list = []
        vo = _nearest_by_center_x(pic, vo_boxes, used_vo)
        if vo is not None:
            cell_texts.append(vo)
        shot = _nearest_by_center_x(pic, shot_boxes, used_shot)
        if shot is not None:
            cell_texts.append(shot)
        units.append(CellUnit(pic, cell_texts, grid_sort_key(pic)))
    return units


def _nearest_by_center_x(
    picture, pool: list, used: set[int]
) -> object | None:
    """按水平中心与画稿对齐，避免 VO/Shot 行与画稿列索引 zip 错位。"""
    pcx = _center_x(picture)
    best = None
    best_dist = None
    for shape in pool:
        sid = id(shape)
        if sid in used:
            continue
        dist = abs(_center_x(shape) - pcx)
        if best_dist is None or dist < best_dist:
            best_dist = dist
            best = shape
    if best is not None:
        used.add(id(best))
    return best


def _assign_one_to_one(pictures: list, text_shapes: list) -> list[CellUnit] | None:
    if len(text_shapes) != len(pictures):
        return None
    texts = sort_shapes_grid(text_shapes)
    return [
        CellUnit(pic, [txt], grid_sort_key(pic))
        for pic, txt in zip(pictures, texts)
    ]


def _assign_by_proximity(pictures: list, text_shapes: list) -> list[CellUnit]:
    used: set[int] = set()
    units: list[CellUnit] = []
    for pic in pictures:
        cell_texts = _nearby_texts_for_picture(pic, text_shapes, used)
        units.append(CellUnit(pic, cell_texts, grid_sort_key(pic)))
    units.sort(key=lambda u: u.sort_key)
    return units


def collect_slide_cell_units(slide) -> list[CellUnit]:
    pics, texts = _slide_pictures_and_texts(slide)
    if not pics:
        return []

    pics_sorted = sort_shapes_grid(pics)
    if not texts:
        return [CellUnit(p, [], grid_sort_key(p)) for p in pics_sorted]

    units = _assign_vo_shot_bands(pics_sorted, texts)
    if units is not None:
        return units

    units = _assign_one_to_one(pics_sorted, texts)
    if units is not None:
        return units

    return _assign_by_proximity(pics_sorted, texts)
