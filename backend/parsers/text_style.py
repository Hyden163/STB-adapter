from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, List, Optional, Tuple

from pptx.dml.color import RGBColor
from pptx.util import Length, Pt

from backend.parsers.shot_text import description_body_only, format_shot_label
from backend.style.cinema_fill import (
    CINEMA_DESC_TEXT_RGB,
    CINEMA_SHOT_TEXT_RGB,
    CINEMA_VO_TEXT_RGB,
)

# 分镜描述排版
DESC_FONT_SIZE_PT = 14
DESC_CHAR_SPACING_DELTA_PT = -1  # Keynote 字符间距步进；PPTX rPr @spc 为 1/100 磅

VO_MARK_RE = re.compile(r"VO", re.IGNORECASE)
SHOT_PREFIX_RE = re.compile(r"^\s*shot\s*\d+", re.IGNORECASE)
SHOT_HEADER_RE = re.compile(r"^\s*(shot\s*\d+)(.*)$", re.IGNORECASE | re.DOTALL)


@dataclass
class TemplateTextStyle:
    font_name: Optional[str] = None
    font_size: Optional[Length] = None
    bold: Optional[bool] = None
    italic: Optional[bool] = None
    underline: Optional[bool] = None
    alignment: Any = None
    char_spacing: Optional[int] = None  # a:rPr @spc，单位 1/100 磅
    rgb: Optional[RGBColor] = None


def _read_char_spacing_hundredths(rPr) -> Optional[int]:
    val = rPr.get("spc")
    if val is None:
        return None
    try:
        return int(val)
    except (TypeError, ValueError):
        return None


def desc_font_size() -> Length:
    return Pt(DESC_FONT_SIZE_PT)


def _adjust_desc_char_spacing(hundredths: Optional[int]) -> int:
    base = hundredths if hundredths is not None else 0
    return base + int(DESC_CHAR_SPACING_DELTA_PT * 100)


def _para_text(paragraph) -> str:
    return "".join(run.text for run in paragraph.runs)


def _snapshot_font(font) -> TemplateTextStyle:
    rgb = None
    try:
        if font.color.type is not None and font.color.rgb is not None:
            rgb = font.color.rgb
    except Exception:
        pass
    return TemplateTextStyle(
        font_name=font.name,
        font_size=font.size,
        bold=font.bold,
        italic=font.italic,
        underline=font.underline,
        char_spacing=_read_char_spacing_hundredths(font._element),
        rgb=rgb,
    )


def _snapshot_paragraph(paragraph) -> TemplateTextStyle:
    style = TemplateTextStyle(alignment=paragraph.alignment)
    for run in paragraph.runs:
        if run.text.strip():
            snap = _snapshot_font(run.font)
            style.font_name = snap.font_name
            style.font_size = snap.font_size
            style.bold = snap.bold
            style.italic = snap.italic
            style.underline = snap.underline
            return style
    if paragraph.runs:
        snap = _snapshot_font(paragraph.runs[0].font)
        style.font_name = snap.font_name
        style.font_size = snap.font_size
        style.bold = snap.bold
        style.italic = snap.italic
        style.underline = snap.underline
    return style


def _paragraph_role(text: str) -> str:
    stripped = text.strip()
    if not stripped:
        return "empty"
    if VO_MARK_RE.search(stripped) and not SHOT_PREFIX_RE.match(stripped):
        return "vo"
    if SHOT_PREFIX_RE.match(stripped):
        return "shot"
    return "desc"


def _font_size_key(style: TemplateTextStyle) -> float:
    if style.font_size is None:
        return 1e9
    try:
        return float(style.font_size)
    except Exception:
        return 1e9


def regular_font_name(font_name: str | None) -> str | None:
    """将 Bold/Semibold 等字重名转为常用常规体名称。"""
    if not font_name:
        return font_name
    name = font_name.strip()
    if not name:
        return font_name
    for token in (
        " SemiBold",
        " Semibold",
        " semi bold",
        " DemiBold",
        " Demibold",
        " Bold",
        " bold",
        "-Bold",
        "-bold",
        " Medium",
        " Heavy",
        " Black",
    ):
        if token in name:
            name = name.replace(token, "")
    name = re.sub(r"\s+", " ", name).strip()
    return name or font_name


def _normalize_body_style(style: TemplateTextStyle) -> TemplateTextStyle:
    """分镜描述：常规字体、固定 14 点、字距减 1，影院主题色，一律不加粗。"""
    return TemplateTextStyle(
        font_name=regular_font_name(style.font_name),
        font_size=desc_font_size(),
        bold=False,
        italic=style.italic,
        underline=style.underline,
        alignment=style.alignment,
        char_spacing=_adjust_desc_char_spacing(style.char_spacing),
        rgb=CINEMA_DESC_TEXT_RGB,
    )


def _normalize_shot_style(style: TemplateTextStyle) -> TemplateTextStyle:
    """镜号行：保留模版字号/字重，使用主题黑色。"""
    size = style.font_size if style.font_size is not None else desc_font_size()
    return TemplateTextStyle(
        font_name=regular_font_name(style.font_name),
        font_size=size,
        bold=style.bold,
        italic=style.italic,
        underline=style.underline,
        alignment=style.alignment,
        char_spacing=style.char_spacing,
        rgb=CINEMA_SHOT_TEXT_RGB,
    )


def _normalize_vo_style(style: TemplateTextStyle) -> TemplateTextStyle:
    """VO 行：保留模版字号，使用绛红色。"""
    return TemplateTextStyle(
        font_name=style.font_name,
        font_size=style.font_size,
        bold=style.bold,
        italic=style.italic,
        underline=style.underline,
        alignment=style.alignment,
        char_spacing=style.char_spacing,
        rgb=CINEMA_VO_TEXT_RGB,
    )


def merge_desc_style(styles: List[TemplateTextStyle]) -> TemplateTextStyle:
    if not styles:
        return TemplateTextStyle()
    return _normalize_body_style(min(styles, key=_font_size_key))


def _collect_frame_paragraph_styles(
    text_frame,
) -> Tuple[List[TemplateTextStyle], List[TemplateTextStyle]]:
    shot_styles: List[TemplateTextStyle] = []
    desc_styles: List[TemplateTextStyle] = []

    for para in text_frame.paragraphs:
        raw = _para_text(para)
        role = _paragraph_role(raw)
        if role == "vo":
            continue
        if role == "shot":
            shot_styles.append(_snapshot_paragraph(para))
            _, rest = _split_shot_line(raw)
            if rest.strip():
                for run in para.runs:
                    part = run.text.strip()
                    if part and not SHOT_PREFIX_RE.match(part):
                        desc_styles.append(_snapshot_font(run.font))
            continue
        if role == "desc":
            desc_styles.append(_snapshot_paragraph(para))

    return shot_styles, desc_styles


def capture_role_styles(text_frame) -> Tuple[TemplateTextStyle, TemplateTextStyle]:
    shot_styles, desc_styles = _collect_frame_paragraph_styles(text_frame)
    shot_raw = shot_styles[0] if shot_styles else TemplateTextStyle()
    shot_style = _normalize_shot_style(shot_raw)
    desc_style = merge_desc_style(desc_styles) if desc_styles else _normalize_body_style(shot_raw)
    return shot_style, desc_style


def split_description_text(
    text: str, shot_num: int, template_text: str = ""
) -> Tuple[str, str]:
    header = format_shot_label(shot_num, template_text)
    body = description_body_only(text)
    return header, body


def capture_slide_canonical_styles(text_shapes: list) -> Tuple[TemplateTextStyle, TemplateTextStyle]:
    shot_styles: List[TemplateTextStyle] = []
    desc_styles: List[TemplateTextStyle] = []

    for shape in text_shapes:
        if shape is None or not getattr(shape, "has_text_frame", False):
            continue
        if not shape.has_text_frame:
            continue
        s_list, d_list = _collect_frame_paragraph_styles(shape.text_frame)
        shot_styles.extend(s_list)
        desc_styles.extend(d_list)

    shot_raw = shot_styles[0] if shot_styles else TemplateTextStyle()
    shot_style = _normalize_shot_style(shot_raw)
    desc_style = merge_desc_style(desc_styles)
    if desc_style.font_size is None and shot_raw.font_size is not None:
        desc_style = _normalize_body_style(shot_raw)
    return shot_style, desc_style


def capture_deck_canonical_styles(prs) -> Tuple[TemplateTextStyle, TemplateTextStyle]:
    """整份模版取第一页采样，保证各页正文字号一致。"""
    from backend.parsers.cell_collect import collect_slide_cell_units

    for slide in prs.slides:
        units = collect_slide_cell_units(slide)
        if not units:
            continue
        texts = []
        for unit in units:
            texts.extend(unit.text_shapes)
        if texts:
            return capture_slide_canonical_styles(texts)
    return TemplateTextStyle(), TemplateTextStyle()


def _split_shot_line(text: str) -> Tuple[str, str]:
    m = SHOT_HEADER_RE.match(text.strip())
    if not m:
        return text.strip(), ""
    return m.group(1).strip(), m.group(2)


def _inline_separator(rest: str) -> str:
    if not rest:
        return ": "
    if rest.startswith(":"):
        return ":"
    if rest.startswith("："):
        return "："
    if rest.startswith(" "):
        return " "
    if rest.startswith("."):
        return "."
    return ": "


def _set_char_spacing_hundredths(font, hundredths: int) -> None:
    font._element.set("spc", str(hundredths))


def _apply_font_style(font, style: TemplateTextStyle, *, force_regular: bool = False) -> None:
    if style.font_name:
        font.name = style.font_name
    if style.font_size is not None:
        font.size = style.font_size
    if force_regular:
        font.bold = False
    elif style.bold is not None:
        font.bold = style.bold
    if style.italic is not None:
        font.italic = style.italic
    if style.underline is not None:
        font.underline = style.underline
    if style.rgb is not None:
        try:
            from pptx.enum.dml import MSO_COLOR_TYPE

            font.color.type = MSO_COLOR_TYPE.RGB
        except Exception:
            pass
        font.color.rgb = style.rgb
    if force_regular and style.char_spacing is not None:
        _set_char_spacing_hundredths(font, style.char_spacing)


def _apply_vo_paragraph_colors(text_frame) -> None:
    """VO 行应用绛红色（保留原文与字号）。"""
    for para in text_frame.paragraphs:
        raw = _para_text(para)
        if _paragraph_role(raw) != "vo":
            continue
        vo_style = TemplateTextStyle()
        for run in para.runs:
            if run.text.strip():
                vo_style = _snapshot_font(run.font)
                break
        themed = _normalize_vo_style(vo_style)
        for run in para.runs:
            if run.text.strip():
                _apply_font_style(run.font, themed)


def _write_paragraph_single(
    paragraph, text: str, style: TemplateTextStyle, *, force_regular: bool = False
) -> None:
    alignment = paragraph.alignment
    paragraph.clear()
    run = paragraph.add_run()
    run.text = text
    _apply_font_style(run.font, style, force_regular=force_regular)
    if style.alignment is not None:
        paragraph.alignment = style.alignment
    elif alignment is not None:
        paragraph.alignment = alignment


def _write_paragraph_shot_inline(
    paragraph,
    header: str,
    body: str,
    header_style: TemplateTextStyle,
    body_style: TemplateTextStyle,
    separator: str,
) -> None:
    alignment = paragraph.alignment
    paragraph.clear()
    r1 = paragraph.add_run()
    r1.text = header
    _apply_font_style(r1.font, header_style, force_regular=True)
    if body:
        r2 = paragraph.add_run()
        r2.text = f"{separator}{body}"
        _apply_font_style(r2.font, body_style, force_regular=True)
    if header_style.alignment is not None:
        paragraph.alignment = header_style.alignment
    elif alignment is not None:
        paragraph.alignment = alignment


def set_text_with_template_style(
    shape,
    text: str,
    shot_num: int,
    template_text: str = "",
    shot_style: Optional[TemplateTextStyle] = None,
    desc_style: Optional[TemplateTextStyle] = None,
) -> bool:
    if not shape.has_text_frame:
        return False

    try:
        tf = shape.text_frame
        tpl = template_text
        if not tpl:
            tpl = "\n".join(_para_text(p) for p in tf.paragraphs)
        header, body = split_description_text(text, shot_num, tpl)
        if shot_style is None or desc_style is None:
            local_shot, local_desc = capture_role_styles(tf)
            shot_style = shot_style or local_shot
            desc_style = desc_style or local_desc
        else:
            shot_style = _normalize_shot_style(shot_style)
            desc_style = _normalize_body_style(desc_style)
        body_style = desc_style

        desc_filled = False
        for para in tf.paragraphs:
            raw = _para_text(para)
            role = _paragraph_role(raw)

            if role == "vo":
                continue

            if role == "shot":
                _, rest = _split_shot_line(raw)
                if rest.strip() and not desc_filled:
                    sep = _inline_separator(rest)
                    _write_paragraph_shot_inline(
                        para, header, body, shot_style, body_style, sep
                    )
                    desc_filled = True
                else:
                    _write_paragraph_single(para, header, shot_style)
                continue

            if role == "desc":
                if not desc_filled:
                    _write_paragraph_single(para, body, body_style, force_regular=True)
                    desc_filled = True
                else:
                    _write_paragraph_single(para, "", body_style, force_regular=True)

        if not desc_filled:
            for para in tf.paragraphs:
                if _paragraph_role(_para_text(para)) == "shot":
                    _, rest = _split_shot_line(_para_text(para))
                    sep = _inline_separator(rest)
                    _write_paragraph_shot_inline(
                        para, header, body, shot_style, body_style, sep
                    )
                    desc_filled = True
                    break

        if not desc_filled and tf.paragraphs:
            _write_paragraph_shot_inline(
                tf.paragraphs[0],
                header,
                body,
                shot_style,
                body_style,
                ": ",
            )
            desc_filled = True

        _apply_vo_paragraph_colors(tf)
        return desc_filled
    except Exception:
        try:
            shape.text_frame.text = text
            return True
        except Exception:
            return False


def capture_template_text_style(text_frame) -> TemplateTextStyle:
    _, desc = capture_role_styles(text_frame)
    return desc


@dataclass
class CharStyleRange:
    """Keynote 字符区间（1-based 含首尾），用于按段还原字体。"""

    start: int
    end: int
    style: TemplateTextStyle
    role: str = "desc"  # shot | desc


def build_keynote_cell_text(
    fill_text: str,
    shot_num: int,
    template_text: str,
    shot_style: TemplateTextStyle,
    desc_style: TemplateTextStyle,
) -> tuple[str, list[CharStyleRange]]:
    """
    按模版段落结构生成整段 object text，并标注 Shot/描述 各段的字体区间。
    VO 行原文保留且不写入样式区间（保持 Keynote 内原有格式）。
    """
    tpl = (template_text or "").replace("\r\n", "\n").replace("\r", "\n")
    tpl_lines = tpl.split("\n") if tpl else [""]
    header, body = split_description_text(fill_text, shot_num, template_text)
    body_style = desc_style
    parts: list[str] = []
    ranges: list[CharStyleRange] = []
    offset = 1
    desc_filled = False

    for line_i, line in enumerate(tpl_lines):
        role = _paragraph_role(line)
        seg = line

        if role == "vo":
            pass
        elif role == "shot":
            _, rest = _split_shot_line(line)
            if rest.strip() and not desc_filled:
                sep = _inline_separator(rest)
                seg = f"{header}{sep}{body}"
                hlen = len(header)
                ranges.append(
                    CharStyleRange(offset, offset + hlen - 1, shot_style, "shot")
                )
                desc_start = offset + hlen + len(sep)
                if body:
                    ranges.append(
                        CharStyleRange(
                            desc_start, desc_start + len(body) - 1, body_style, "desc"
                        )
                    )
                desc_filled = True
            else:
                seg = header
                ranges.append(
                    CharStyleRange(offset, offset + len(seg) - 1, shot_style, "shot")
                )
        elif role == "desc":
            if not desc_filled:
                seg = body
                if seg:
                    ranges.append(
                        CharStyleRange(
                            offset, offset + len(seg) - 1, body_style, "desc"
                        )
                    )
                desc_filled = True
            else:
                seg = ""
        elif role == "empty":
            seg = line

        if line_i < len(tpl_lines) - 1:
            seg += "\n"
        parts.append(seg)
        offset += len(seg)

    if not desc_filled:
        for line_i, line in enumerate(tpl_lines):
            if _paragraph_role(line) == "shot":
                _, rest = _split_shot_line(line)
                sep = _inline_separator(rest)
                seg = f"{header}{sep}{body}"
                parts = tpl_lines.copy()
                parts[line_i] = seg
                full = "\n".join(parts)
                ranges = []
                pos = 1
                for i, ln in enumerate(parts):
                    if i == line_i:
                        hlen = len(header)
                        ranges.append(
                            CharStyleRange(pos, pos + hlen - 1, shot_style, "shot")
                        )
                        d0 = pos + hlen + len(sep)
                        if body:
                            ranges.append(
                                CharStyleRange(d0, d0 + len(body) - 1, body_style, "desc")
                            )
                    pos += len(ln) + (1 if i < len(parts) - 1 else 0)
                return full, ranges

        seg = f"{header}: {body}" if body else header
        ranges = [
            CharStyleRange(1, len(header), shot_style, "shot"),
        ]
        if body:
            d0 = len(header) + 2
            ranges.append(CharStyleRange(d0, d0 + len(body) - 1, body_style, "desc"))
        return seg, ranges

    return "".join(parts), ranges


@dataclass
class KeynoteStyleSampleIndex:
    """填充前从模版 object text 采样的字符位置（1-based）。"""

    shot_char: int = 1
    desc_char: int = 1


def keynote_template_style_indices(template_text: str) -> KeynoteStyleSampleIndex:
    """定位镜号行与描述行在模版中的首字符，用于写入前读取字号/粗细。"""
    tpl = (template_text or "").replace("\r\n", "\n").replace("\r", "\n")
    if not tpl.strip():
        return KeynoteStyleSampleIndex(1, 1)

    lines = tpl.split("\n")
    offset = 1
    shot_char = 1
    desc_char = 1
    found_shot = False
    found_desc = False

    for line_i, line in enumerate(lines):
        role = _paragraph_role(line)
        nl = 1 if line_i < len(lines) - 1 else 0

        if role == "vo":
            offset += len(line) + nl
            continue
        if role == "shot":
            shot_char = offset
            found_shot = True
            _, rest = _split_shot_line(line)
            if rest.strip():
                colon = line.find(":")
                if colon < 0:
                    colon = line.find("：")
                if colon >= 0:
                    pos_after = colon + 1
                    while pos_after < len(line) and line[pos_after] in " ：:\t":
                        pos_after += 1
                    if pos_after < len(line):
                        desc_char = offset + pos_after
                        found_desc = True
            offset += len(line) + nl
            continue
        if role == "desc":
            desc_char = offset
            found_desc = True
            offset += len(line) + nl
            continue
        offset += len(line) + nl

    if not found_desc:
        desc_char = shot_char if found_shot else 1
    return KeynoteStyleSampleIndex(shot_char, desc_char)
