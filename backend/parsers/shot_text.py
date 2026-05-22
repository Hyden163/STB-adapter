from __future__ import annotations

import re

from backend.models import Shot
from backend.parsers.grid_layout import PER_PAGE, required_pages

SHOT_PREFIX_RE = re.compile(r"^\s*shot\s*\d+", re.IGNORECASE)
SHOT_LABEL_RE = re.compile(r"shot\s*0*(\d+)", re.IGNORECASE)
VO_MARK_RE = re.compile(r"VO", re.IGNORECASE)


def template_has_shot_line(template_text: str) -> bool:
    """文本框内是否包含 Shot 镜号行（支持多行）。"""
    for line in template_text.replace("\r\n", "\n").split("\n"):
        if SHOT_PREFIX_RE.match(line.strip()):
            return True
    return False


def template_cell_is_vo_only(template_text: str) -> bool:
    """仅 VO、无 Shot 行时整格保留（Shot+VO+描述 同框仍会填充）。"""
    if not template_text or not VO_MARK_RE.search(template_text):
        return False
    return not template_has_shot_line(template_text)


def has_shot_prefix(text: str) -> bool:
    return bool(SHOT_PREFIX_RE.match(text.strip()))


def format_shot_label(shot_num: int, template_text: str = "") -> str:
    """
    按模版里的 Shot 编号格式生成镜号（如 Shot 01 / Shot 1），
    始终使用当前格子的全局镜号，不沿用模版页内复制的 1–8。
    """
    sample = template_text or ""
    m = re.search(r"(Shot\s*)(0*)(\d+)", sample, re.IGNORECASE)
    if m:
        zero_pad = len(m.group(2)) >= 1 or len(m.group(3)) >= 2
        if zero_pad:
            return f"Shot {shot_num:02d}"
        return f"Shot {shot_num}"
    return f"Shot {shot_num:02d}"


def description_body_only(text: str) -> str:
    """分镜文件正文（去掉 Shot 行，镜号由格子位置决定）。"""
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    body_lines: list[str] = []
    for line in lines:
        if SHOT_PREFIX_RE.match(line.strip()):
            continue
        body_lines.append(line)
    return "\n".join(body_lines).strip() or "blank"


def ensure_shot_prefix(shot: Shot) -> Shot:
    """若描述正文前没有 Shot N，则自动加上。"""
    body = shot.text.strip()
    if not body:
        return Shot(shot.shot_number, f"Shot {shot.shot_number}")
    if has_shot_prefix(body):
        return Shot(shot.shot_number, body)
    return Shot(shot.shot_number, f"Shot {shot.shot_number}\n{body}")


def normalize_shots(shots: list[Shot]) -> list[Shot]:
    return [ensure_shot_prefix(s) for s in shots]


def apply_text_to_template_cell(
    shot_num: int,
    shot_map: dict[int, Shot],
    template_text: str,
) -> str | None:
    """
    生成要写入的文字。
    None 仅当模版格为纯 VO（无 Shot 行）；同框 VO 段在填充时按段保留。
    """
    if template_cell_is_vo_only(template_text):
        return None

    shot = shot_map.get(shot_num)
    if shot:
        return ensure_shot_prefix(shot).text
    return f"Shot {shot_num}\nblank"


def shot_text_for_cell(
    shot_num: int,
    shot_map: dict[int, Shot],
    template_text: str = "",
) -> str | None:
    if template_text:
        return apply_text_to_template_cell(shot_num, shot_map, template_text)
    shot = shot_map.get(shot_num)
    if shot:
        return ensure_shot_prefix(shot).text
    return f"Shot {shot_num}\nblank"


def compute_template_slot_count(
    slide_count: int | None,
    shots: list[Shot],
    real_art_count: int,
) -> int:
    max_desc = max((s.shot_number for s in shots), default=0)
    need = max(real_art_count, max_desc)
    pages = slide_count if slide_count and slide_count > 0 else required_pages(need)
    return pages * PER_PAGE
