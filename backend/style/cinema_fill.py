"""分镜模版填充 — 分镜格文字色（镜号/描述黑、VO 绛红）与幻灯片底色。"""
from __future__ import annotations

from pptx.dml.color import RGBColor
from pptx.enum.dml import MSO_FILL
from pptx.enum.shapes import MSO_SHAPE_TYPE

from backend.parsers.shape_walk import iter_all_shapes

# 与 frontend/styles.css 同源
CINEMA_SLIDE_BG_HEX = "#000000"
CINEMA_TEXT_HEX = "#000000"  # 镜号 + 描述正文
CINEMA_VO_TEXT_HEX = "#8C2145"  # VO 绛红

# 兼容旧命名
CINEMA_DESC_TEXT_HEX = CINEMA_TEXT_HEX
CINEMA_SHOT_TEXT_HEX = CINEMA_TEXT_HEX


def _hex_rgb(hex_color: str) -> RGBColor:
    h = hex_color.lstrip("#")
    return RGBColor(int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


CINEMA_SLIDE_BG_RGB = _hex_rgb(CINEMA_SLIDE_BG_HEX)
CINEMA_DESC_TEXT_RGB = _hex_rgb(CINEMA_TEXT_HEX)
CINEMA_SHOT_TEXT_RGB = _hex_rgb(CINEMA_TEXT_HEX)
CINEMA_VO_TEXT_RGB = _hex_rgb(CINEMA_VO_TEXT_HEX)


def keynote_rgb_triple(hex_color: str) -> str:
    """Keynote AppleScript 颜色分量 0–65535。"""
    c = _hex_rgb(hex_color)
    return f"{{{c[0] * 257}, {c[1] * 257}, {c[2] * 257}}}"


CINEMA_SLIDE_BG_KEYNOTE = keynote_rgb_triple(CINEMA_SLIDE_BG_HEX)
CINEMA_DESC_TEXT_KEYNOTE = keynote_rgb_triple(CINEMA_TEXT_HEX)
CINEMA_SHOT_TEXT_KEYNOTE = keynote_rgb_triple(CINEMA_TEXT_HEX)
CINEMA_VO_TEXT_KEYNOTE = keynote_rgb_triple(CINEMA_VO_TEXT_HEX)


def _is_near_white(rgb: RGBColor, threshold: int = 210) -> bool:
    return rgb[0] >= threshold and rgb[1] >= threshold and rgb[2] >= threshold


def apply_pptx_slide_cinema_background(slide) -> None:
    """幻灯片底层铺纯黑。"""
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = CINEMA_SLIDE_BG_RGB


def _pptx_shape_fill_black(shape) -> None:
    fill = shape.fill
    fill.solid()
    fill.fore_color.rgb = CINEMA_SLIDE_BG_RGB


def apply_pptx_cinema_surfaces(slide) -> None:
    """
    将模版里的浅色底（白/浅灰矩形、文本框）改为黑色（PPTX）。
    跳过图片与页眉表格，避免破坏画稿与表头结构。
    """
    apply_pptx_slide_cinema_background(slide)
    for shape in iter_all_shapes(slide.shapes):
        if shape.shape_type == MSO_SHAPE_TYPE.PICTURE:
            continue
        if getattr(shape, "has_table", False) and shape.has_table:
            continue
        try:
            fill = shape.fill
        except (ValueError, AttributeError):
            continue
        try:
            if fill.type == MSO_FILL.SOLID:
                rgb = fill.fore_color.rgb
                if rgb is not None and _is_near_white(rgb):
                    _pptx_shape_fill_black(shape)
            elif shape.has_text_frame:
                _pptx_shape_fill_black(shape)
        except Exception:
            continue
