from __future__ import annotations

from pptx.enum.shapes import MSO_SHAPE_TYPE


def iter_all_shapes(shapes) -> list:
    """递归遍历幻灯片中的全部 shape（含分组内）。"""
    result = []
    for shape in shapes:
        if shape.shape_type == MSO_SHAPE_TYPE.GROUP:
            result.extend(iter_all_shapes(shape.shapes))
        else:
            result.append(shape)
    return result
