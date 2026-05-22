from __future__ import annotations

import math

COLS = 4
ROWS = 2
PER_PAGE = COLS * ROWS


def shot_to_page(shot_number: int) -> int:
    """全局镜号 -> 1-based 模版页码。"""
    if shot_number < 1:
        return 1
    return (shot_number - 1) // PER_PAGE + 1


def shot_to_cell_index(shot_number: int) -> int:
    """全局镜号 -> 页内格位索引 0..7（左→右，上→下）。"""
    if shot_number < 1:
        return 0
    return (shot_number - 1) % PER_PAGE


def page_shot_range(page: int) -> range:
    """1-based 页码 -> 该页负责的 shot 编号 range。"""
    if page < 1:
        page = 1
    start = (page - 1) * PER_PAGE + 1
    end = page * PER_PAGE
    return range(start, end + 1)


def required_pages(artwork_count: int) -> int:
    if artwork_count <= 0:
        return 0
    return math.ceil(artwork_count / PER_PAGE)


def _shot_range_token(shots: list[int]) -> str:
    if not shots:
        return ""
    if len(shots) == 1:
        return f"SHOT{shots[0]:02d}"
    return f"SHOT{shots[0]:02d}–{shots[-1]:02d}"


def page_preview_label(page: int, artwork_count: int) -> str:
    """预览卡片标注，如「第1页 · SHOT01–08」。"""
    parts = page_preview_label_parts(page, artwork_count)
    if parts["shots"]:
        return f"{parts['page']} · {parts['shots']}"
    return parts["page"]


def page_preview_label_parts(page: int, artwork_count: int) -> dict[str, str]:
    """拆分为页码与镜号段，供预览 UI 分色展示。"""
    shots = list(page_shot_range(page))
    page_text = f"第{page}页"
    if artwork_count > 0:
        last = min(shots[-1], artwork_count)
        shots = [s for s in shots if s <= artwork_count]
        if not shots:
            return {"page": page_text, "shots": ""}
        if len(shots) == 1:
            return {"page": page_text, "shots": f"SHOT{shots[0]:02d}"}
        return {"page": page_text, "shots": f"SHOT{shots[0]:02d}–{last:02d}"}
    return {"page": page_text, "shots": _shot_range_token(shots)}
