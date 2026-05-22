from __future__ import annotations

import re
from typing import Iterable

from backend.models import Shot

# 镜01 / Shot 2 / 3. / 3、
SHOT_NUMBER_PATTERNS = [
    re.compile(r"镜\s*0*(\d+)", re.IGNORECASE),
    re.compile(r"shot\s*0*(\d+)", re.IGNORECASE),
    re.compile(r"^(\d+)\s*[\.、．:：]\s*", re.IGNORECASE),
    re.compile(r"^(\d+)\s+"),
]


def extract_shot_number(line: str) -> int | None:
    line = line.strip()
    if not line:
        return None
    for pattern in SHOT_NUMBER_PATTERNS:
        m = pattern.search(line)
        if m:
            return int(m.group(1))
    return None


def parse_shots_from_lines(lines: Iterable[str]) -> tuple[list[Shot], list[str]]:
    warnings: list[str] = []
    shots: list[Shot] = []
    current_num: int | None = None
    current_parts: list[str] = []

    def flush():
        nonlocal current_num, current_parts
        if current_num is not None:
            text = "\n".join(current_parts).strip()
            if text:
                shots.append(Shot(shot_number=current_num, text=text))
        current_num = None
        current_parts = []

    for raw in lines:
        line = raw.rstrip()
        num = extract_shot_number(line)
        if num is not None:
            flush()
            current_num = num
            # 去掉行首编号，保留描述正文
            rest = line
            for pattern in SHOT_NUMBER_PATTERNS:
                rest = pattern.sub("", rest, count=1).strip()
            if rest:
                current_parts.append(rest)
        elif current_num is not None:
            if line.strip():
                current_parts.append(line.strip())
        elif line.strip():
            stripped = line.strip()
            if len(stripped) > 40 or "\t" in stripped:
                warnings.append(f"跳过无编号行: {stripped[:60]}...")

    flush()

    # 去重：同一镜号保留最后一条
    by_num: dict[int, Shot] = {}
    for s in shots:
        if s.shot_number in by_num:
            warnings.append(f"镜号 {s.shot_number} 重复，使用最后一条")
        by_num[s.shot_number] = s

    result = sorted(by_num.values(), key=lambda x: x.shot_number)
    if not result:
        warnings.append("未解析到任何带编号的分镜描述")
        return result, warnings

    from backend.parsers.shot_text import normalize_shots

    return normalize_shots(result), warnings


def parse_description_text(text: str) -> tuple[list[Shot], list[str]]:
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    return parse_shots_from_lines(lines)
