#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""按镜头号读写分镜描述。镜头号支持 32、32A、32_1。"""

from __future__ import annotations

import re
import subprocess
import tempfile
from pathlib import Path

from parse_descriptions import parse_numbered_descriptions

LABEL_RE = re.compile(r"^(\d+)(?:_(\d+)|([A-Za-z]))?$")
LABEL_HINT = "镜头号请写成 32、32A 或 32_1 这种形式"


def canonical_label(raw: str) -> str:
    """32a → 32A，32_01 → 32_1。对不上格式就报错。"""
    text = (raw or "").strip().replace(" ", "")
    match = LABEL_RE.fullmatch(text)
    if not match:
        raise ValueError(LABEL_HINT)
    number = str(int(match.group(1)))
    if match.group(2) is not None:
        return f"{number}_{int(match.group(2))}"
    if match.group(3):
        return f"{number}{match.group(3).upper()}"
    return number


def label_sort_key(label: str) -> tuple:
    """排序：32，然后 32A、32B，然后 32_1、32_2，然后 33。"""
    match = LABEL_RE.fullmatch(canonical_label(label))
    if not match:
        raise ValueError(LABEL_HINT)
    number = int(match.group(1))
    if match.group(2) is not None:
        return (number, 2, int(match.group(2)), "")
    if match.group(3):
        return (number, 1, 0, match.group(3).upper())
    return (number, 0, 0, "")


def normalize_body(text: str) -> str:
    body = " ".join((text or "").replace("\r", "\n").split())
    if not body:
        raise ValueError("描述内容是空的，请先说出或填写文字")
    return body


def read_description_text(path: Path) -> str:
    if not path.is_file():
        raise FileNotFoundError(f"找不到分镜描述文件：{path}")
    if path.suffix.lower() == ".rtf":
        with tempfile.NamedTemporaryFile(suffix=".txt", delete=False) as tmp:
            tmp_path = Path(tmp.name)
        try:
            proc = subprocess.run(
                ["textutil", "-convert", "txt", "-output", str(tmp_path), str(path)],
                capture_output=True,
                text=True,
            )
            if proc.returncode != 0:
                err = (proc.stderr or proc.stdout or "").strip()
                raise RuntimeError(err or "textutil 转换 RTF 失败")
            return tmp_path.read_text(encoding="utf-8", errors="replace")
        finally:
            tmp_path.unlink(missing_ok=True)
    return path.read_text(encoding="utf-8", errors="replace")


def read_items(path: Path) -> list[tuple[str, str]]:
    return parse_numbered_descriptions(read_description_text(path))


def write_items(path: Path, items: list[tuple[str, str]]) -> None:
    text = "\n".join(f"{label}. {body}" for label, body in items)
    if text:
        text += "\n"
    if path.suffix.lower() == ".rtf":
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_dir = Path(tmpdir)
            tmp_txt = tmp_dir / "desc.txt"
            tmp_rtf = tmp_dir / "desc.rtf"
            tmp_txt.write_text(text, encoding="utf-8")
            proc = subprocess.run(
                ["textutil", "-convert", "rtf", "-output", str(tmp_rtf), str(tmp_txt)],
                capture_output=True,
                text=True,
            )
            if proc.returncode != 0:
                err = (proc.stderr or proc.stdout or "").strip()
                raise RuntimeError(err or "textutil 写成 RTF 失败")
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp_rtf.replace(path)
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _insert(items: list[tuple[str, str]], label: str, body: str) -> None:
    key = label_sort_key(label)
    for index, (original, _) in enumerate(items):
        try:
            if label_sort_key(original) > key:
                items.insert(index, (label, body))
                return
        except ValueError:
            continue
    items.append((label, body))


def write_updates(path: Path, updates: list[tuple[str, str]]) -> dict[str, str]:
    """按镜头号改文案。已有的改掉，没有的按顺序插进去。其它条目原样保留。"""
    if not path.is_file():
        raise FileNotFoundError(f"找不到分镜描述文件：{path}")
    update_map: dict[str, str] = {}
    for label, text in updates:
        canon = canonical_label(label)
        update_map[canon] = normalize_body(text)

    items = read_items(path)
    seen: set[str] = set()
    merged: list[tuple[str, str]] = []
    display: dict[str, str] = {}
    for original, body in items:
        try:
            canon = canonical_label(original)
        except ValueError:
            merged.append((original, body))
            continue
        seen.add(canon)
        if canon in update_map:
            merged.append((original, update_map[canon]))
            display[canon] = original
        else:
            merged.append((original, body))
    for canon, body in sorted(update_map.items(), key=lambda item: label_sort_key(item[0])):
        if canon in seen:
            continue
        _insert(merged, canon, body)
        display[canon] = canon

    write_items(path, merged)
    return display


def lookup_description(path: str | Path, label: str) -> dict:
    file_path = Path(path).expanduser()
    canon = canonical_label(label)
    for original, body in read_items(file_path):
        if canonical_label(original) == canon:
            return {"found": True, "label": original, "text": body}
    return {"found": False, "label": canon, "text": ""}


def update_description(path: str | Path, label: str, text: str) -> dict:
    file_path = Path(path).expanduser()
    canon = canonical_label(label)
    before = lookup_description(file_path, canon)
    display = write_updates(file_path, [(canon, text)])
    body = normalize_body(text)
    stored = display.get(canon, canon)
    if before["found"]:
        message = f"已更新镜头 {stored}。"
        action = "updated"
    else:
        message = f"文件里没有镜头 {stored}，已按顺序新加一条。"
        action = "added"
    return {"action": action, "label": stored, "text": body, "message": message}
