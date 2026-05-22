"""Keynote 填充：描述固定 14pt、镜号/正文黑色、VO 绛红。"""
from __future__ import annotations

from backend.parsers.text_style import (
    DESC_CHAR_SPACING_DELTA_PT,
    DESC_FONT_SIZE_PT,
    TemplateTextStyle,
    _normalize_body_style,
    _normalize_shot_style,
    build_keynote_cell_text,
    keynote_template_style_indices,
)
from backend.style.cinema_fill import CINEMA_VO_TEXT_KEYNOTE

# Keynote 支持颜色名 black；绛红用 RGB
KEYNOTE_TEXT_COLOR = '"black"'

_KEYNOTE_REGULAR_FONT_HANDLER = """
    on regularFontName(fn)
        if fn is missing value then return ""
        set fn to fn as text
        if fn is "" then return fn
        set findList to {" SemiBold", " Semibold", " DemiBold", " Demibold", " Bold", " bold", "-Bold", "-bold", " Medium", " Heavy", " Black"}
        repeat with token in findList
            if fn contains token then
                set AppleScript's text item delimiters to token
                set parts to text items of fn
                set AppleScript's text item delimiters to ""
                set fn to parts as string
            end if
        end repeat
        return fn
    end regularFontName

    on isVoParagraph(p)
        set p to p as text
        if p is "" then return false
        if (p contains "VO") and (p does not contain "Shot") then return true
        return false
    end isVoParagraph
"""


def keynote_regular_font_handler_applescript() -> str:
    return _KEYNOTE_REGULAR_FONT_HANDLER


def _keynote_object_text_for_applescript(full_text: str) -> str:
    return full_text.replace("\r\n", "\r").replace("\n", "\r")


def _keynote_apply_theme_styling_lines() -> list[str]:
    """
    先按段落上色（黑字 / 绛红 VO），再对非 VO 段设置字体与 14pt。
    颜色与字号分两步，避免 set font 后颜色被主题样式覆盖。
    """
    vo = CINEMA_VO_TEXT_KEYNOTE
    white = KEYNOTE_TEXT_COLOR
    return [
        "                    set charOffset to 1",
        "                    set AppleScript's text item delimiters to return",
        "                    set paraList to paragraphs of (object text as text)",
        "                    set AppleScript's text item delimiters to \"\"",
        "                    repeat with paraText in paraList",
        "                        set p to paraText as text",
        "                        if p is not \"\" then",
        "                            set paraLen to length of p",
        "                            if my isVoParagraph(p) then",
        "                                repeat with ci from charOffset to charOffset + paraLen - 1",
        f"                                    set the color of character ci of object text to {vo}",
        "                                end repeat",
        "                            else",
        "                                repeat with ci from charOffset to charOffset + paraLen - 1",
        "                                    set font of character ci of object text to descFn",
        f"                                    set size of character ci of object text to {DESC_FONT_SIZE_PT}",
        "                                    try",
        "                                        set character spacing of character ci of object text to descKern",
        "                                    end try",
        "                                end repeat",
        "                                repeat with ci from charOffset to charOffset + paraLen - 1",
        f"                                    set the color of character ci of object text to {white}",
        "                                end repeat",
        "                            end if",
        "                            set charOffset to charOffset + paraLen + 1",
        "                        else",
        "                            set charOffset to charOffset + 1",
        "                        end if",
        "                    end repeat",
    ]


def keynote_text_fill_applescript(
    target: str,
    fill_text: str,
    shot_num: int,
    template_text: str,
    escape_fn,
) -> list[str]:
    shot_style = _normalize_shot_style(TemplateTextStyle())
    desc_style = _normalize_body_style(TemplateTextStyle())
    full_text, _ranges = build_keynote_cell_text(
        fill_text,
        shot_num,
        template_text,
        shot_style,
        desc_style,
    )
    keynote_text = _keynote_object_text_for_applescript(full_text)
    escaped = escape_fn(keynote_text)
    idx = keynote_template_style_indices(template_text)

    lines = [
        f"            tell {target}",
        f"                    set descSz to {DESC_FONT_SIZE_PT}",
        "                    set descFn to \"PingFang SC\"",
        "                    set descKern to 0",
        "                    try",
        f"                        set descIdx to {idx.desc_char}",
        "                        set descFn to font of character descIdx of object text",
        "                        set descFn to my regularFontName(descFn)",
        "                        try",
        "                            set descKern to character spacing of character descIdx of object text",
        "                        end try",
        "                    end try",
        f"                    set descKern to descKern + ({DESC_CHAR_SPACING_DELTA_PT})",
        f'                    set object text to "{escaped}"',
    ]
    lines.extend(_keynote_apply_theme_styling_lines())
    lines.append("            end tell")
    return lines


def _style_range_lines(
    fn_var: str,
    sz_var: str,
    start: int,
    end: int,
    *,
    kern_var: str | None = None,
) -> list[str]:
    lines = [
        f"                    repeat with ci from {start} to {end}",
        "                        try",
        f"                            set font of character ci of object text to {fn_var}",
        f"                            set size of character ci of object text to {sz_var}",
    ]
    if kern_var:
        lines.extend(
            [
                "                            try",
                f"                                set character spacing of character ci of object text to {kern_var}",
                "                            end try",
            ]
        )
    lines.extend(["                        end try", "                    end repeat"])
    return lines
