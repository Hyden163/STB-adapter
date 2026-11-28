#!/usr/bin/env python3
"""解析分镜描述编号列表，供 replace_keynote_images.applescript 调用。

支持 textutil 转出的纯文本格式，例如：
  1. 俯视大全景…
  4A. 中近景…
  4B. 引擎盖内浓烟…

每条编号单独保留（4A、4B 不合并），与模版 Shot 4A / Shot 4B 一一对应。
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

# 编号：纯数字或数字+字母（4A、4B）
LABEL_RE = re.compile(r"(?m)^\s*(\d+[A-Za-z]?)\.\s*(.+?)\s*$")


def parse_numbered_descriptions(text: str) -> list[tuple[str, str]]:
    """返回 [(标签, 文案), ...]，按文件中出现顺序；同标签只保留第一次。"""
    items: list[tuple[str, str]] = []
    seen: set[str] = set()
    for match in LABEL_RE.finditer(text):
        label = match.group(1)
        key = label.upper()
        if key in seen:
            continue
        seen.add(key)
        items.append((label, match.group(2).strip()))
    return items


def main() -> None:
    if len(sys.argv) != 3:
        print(
            "用法: parse_descriptions.py <输入.txt> <输出.txt>",
            file=sys.stderr,
        )
        raise SystemExit(2)
    text = Path(sys.argv[1]).read_text(encoding="utf-8", errors="replace")
    items = parse_numbered_descriptions(text)
    lines = [f"{label}\t{body}" for label, body in items]
    Path(sys.argv[2]).write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    main()
