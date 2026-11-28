#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""解析提取画稿的序号规格：3 / 1,3,5 / 12-38 / 1,3,10-12"""

from __future__ import annotations

import re
from typing import Optional

_TOKEN_RE = re.compile(
    r"^\s*(\d+)\s*(?:-\s*(\d+)\s*)?$"
)


def parse_index_spec(spec: str) -> Optional[list[int]]:
    """
    空字符串 / 空白 → None（表示全部）。
    否则返回排序去重后的正整数列表。
    """
    text = (spec or "").strip()
    if not text:
        return None

    # 支持中文逗号
    text = text.replace("，", ",").replace("－", "-").replace("—", "-")
    parts = [p.strip() for p in text.split(",") if p.strip()]
    if not parts:
        return None

    selected: set[int] = set()
    for part in parts:
        m = _TOKEN_RE.match(part)
        if not m:
            raise ValueError(
                f"序号格式无效：「{part}」。请使用如 3，或 1,3,5，或 12-38。"
            )
        start = int(m.group(1))
        end = int(m.group(2)) if m.group(2) else start
        if start < 1 or end < 1:
            raise ValueError("序号必须是 ≥ 1 的整数。")
        if end < start:
            raise ValueError(f"序号区间无效：「{part}」（起始不能大于结束）。")
        if end - start > 10000:
            raise ValueError(f"序号区间过大：「{part}」。")
        selected.update(range(start, end + 1))

    if not selected:
        raise ValueError("未解析到有效序号。")
    return sorted(selected)


def format_index_list(indices: list[int], limit: int = 20) -> str:
    if len(indices) <= limit:
        return ",".join(str(i) for i in indices)
    head = ",".join(str(i) for i in indices[:limit])
    return f"{head}…（共 {len(indices)} 个）"
