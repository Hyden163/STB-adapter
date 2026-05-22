from __future__ import annotations

"""按 4×2 网格顺序（上→下、左→右）对 shape 排序。"""


def _center(shape) -> tuple[int, int]:
    return (
        int(shape.left) + int(shape.width) // 2,
        int(shape.top) + int(shape.height) // 2,
    )


def _row_merge_threshold(shapes: list) -> int:
    """同一行内允许的中心 Y 偏差（与画稿高度相关）。"""
    heights = [int(s.height) for s in shapes if int(getattr(s, "height", 0) or 0) > 0]
    avg_h = sum(heights) / len(heights) if heights else 400000
    return max(120000, int(avg_h * 0.55))


def grid_sort_key(shape) -> tuple:
    cx, cy = _center(shape)
    return (cy, cx)


def sort_shapes_grid(shapes: list) -> list:
    """
    先按中心 Y 聚类为行，行内按中心 X 从左到右。
    避免 Keynote 导出后相邻格 top 差几百 EMU 导致 1/2、9/10 对调。
    """
    if len(shapes) <= 1:
        return list(shapes)

    items = [(s, *_center(s)) for s in shapes]
    items.sort(key=lambda it: (it[2], it[1]))

    threshold = _row_merge_threshold(shapes)
    rows: list[list] = []
    current = [items[0]]

    for item in items[1:]:
        row_mean_y = sum(it[2] for it in current) / len(current)
        if abs(item[2] - row_mean_y) <= threshold:
            current.append(item)
        else:
            rows.append(current)
            current = [item]
    rows.append(current)

    ordered: list = []
    for row in rows:
        row.sort(key=lambda it: it[1])
        ordered.extend(it[0] for it in row)
    return ordered
