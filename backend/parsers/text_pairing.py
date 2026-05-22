from __future__ import annotations

from backend.parsers.shape_sort import sort_shapes_grid

# 文本优先在图片下方；若几何匹配失败则按网格顺序 1:1 配对
BELOW_FRACTION = 0.3
ABOVE_PENALTY = 10_000_000


def _center_x(shape) -> float:
    return shape.left + shape.width / 2


def _bottom(shape) -> float:
    return shape.top + shape.height


def _pair_score(pic, text) -> float:
    """分数越小越适合作为该图的描述框。"""
    pic_bottom = _bottom(pic)
    pic_cx = _center_x(pic)
    tcx = _center_x(text)
    below_penalty = 0 if text.top >= pic.top + pic.height * BELOW_FRACTION else ABOVE_PENALTY
    return below_penalty + abs(tcx - pic_cx) + abs(text.top - pic_bottom) * 0.001


def pair_texts_for_pictures(pictures: list, text_shapes: list) -> list:
    """
    为每张占位图匹配描述文本框（4×2 网格，上→下、左→右）。
    优先按网格顺序 1:1；数量不一致时用几何得分贪心配对。
    """
    pics = list(pictures)
    if not pics:
        return []

    texts = sort_shapes_grid([t for t in text_shapes if getattr(t, "has_text_frame", False)])
    if not texts:
        return [None] * len(pics)

    # 数量一致时直接按网格序配对（最符合分镜模版）
    if len(texts) == len(pics):
        return texts

    paired: list = []
    available = list(texts)
    for pic in pics:
        if not available:
            paired.append(None)
            continue
        best = min(available, key=lambda t: _pair_score(pic, t))
        paired.append(best)
        available.remove(best)
    return paired


def pair_text_below_pictures(pictures: list, text_shapes: list) -> list:
    """兼容旧名。"""
    return pair_texts_for_pictures(pictures, text_shapes)
