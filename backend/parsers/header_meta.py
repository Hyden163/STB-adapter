"""模版页眉表格：Client / Title / Spot / Date 右侧单元格写入项目信息。"""
from __future__ import annotations

import re
from datetime import datetime

from backend.models import StoryboardHeader

_HEADER_LABELS = frozenset({"client", "title", "spot", "date"})


def _normalize_header_label(text: str) -> str | None:
    t = (text or "").strip().rstrip(":").strip()
    key = re.sub(r"[^a-z]", "", t.lower())
    if key in _HEADER_LABELS:
        return key
    return None


def fill_pptx_slide_header(slide, header: StoryboardHeader) -> int:
    """返回本页写入的字段数（0–4）。"""
    values = {
        "client": header.client,
        "title": header.title,
        "spot": header.spot,
        "date": header.date,
    }
    filled = 0
    for shape in slide.shapes:
        if not getattr(shape, "has_table", False) or not shape.has_table:
            continue
        table = shape.table
        for row in table.rows:
            cells = row.cells
            ncol = len(cells)
            for c in range(ncol - 1):
                label_key = _normalize_header_label(cells[c].text)
                if label_key is None:
                    continue
                cells[c + 1].text = values.get(label_key, "")
                filled += 1
    return filled


def keynote_header_handlers_applescript() -> str:
    return """
    on trimHeaderLabel(txt)
        set t to txt as text
        if (length of t) > 0 and (last character of t is ":") then
            set t to text 1 thru -2 of t
        end if
        return t
    end trimHeaderLabel

    on headerTagForLabel(txt)
        set t to my trimHeaderLabel(txt)
        if t is "Client" or t is "client" or t is "CLIENT" then return "client"
        if t is "Title" or t is "title" or t is "TITLE" then return "title"
        if t is "Spot" or t is "spot" or t is "SPOT" then return "spot"
        if t is "Date" or t is "date" or t is "DATE" then return "date"
        return ""
    end headerTagForLabel
"""


def keynote_header_value_lines(header: StoryboardHeader, escape_fn) -> list[str]:
    """在 tell docRef 内设置一次，供各页页眉表格复用。"""
    return [
        f'        set clientVal to "{escape_fn(header.client)}"',
        f'        set titleVal to "{escape_fn(header.title)}"',
        f'        set spotVal to "{escape_fn(header.spot)}"',
        f'        set dateVal to "{escape_fn(header.date)}"',
    ]


def keynote_fill_header_table_lines() -> list[str]:
    """在 tell slide N 内调用。"""
    return [
        "            repeat with tblRef in tables",
        "                tell tblRef",
        "                    repeat with r from 1 to (count of rows)",
        "                        tell row r",
        "                            set colCount to count of cells",
        "                            repeat with c from 1 to colCount",
        "                                try",
        "                                    set lbl to value of cell c",
        "                                    set tag to my headerTagForLabel(lbl)",
        "                                    if tag is not \"\" and c < colCount then",
        "                                        set nextCol to c + 1",
        "                                        if tag is \"client\" then",
        "                                            set value of cell nextCol to clientVal",
        "                                        else if tag is \"title\" then",
        "                                            set value of cell nextCol to titleVal",
        "                                        else if tag is \"spot\" then",
        "                                            set value of cell nextCol to spotVal",
        "                                        else if tag is \"date\" then",
        "                                            set value of cell nextCol to dateVal",
        "                                        end if",
        "                                    end if",
        "                                end try",
        "                            end repeat",
        "                        end tell",
        "                    end repeat",
        "                end tell",
        "            end repeat",
    ]


def default_header_date() -> str:
    return datetime.now().strftime("%Y/%m/%d")
