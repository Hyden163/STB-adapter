from __future__ import annotations

import re
from pathlib import Path

IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp"}


def _natural_sort_key(path: Path) -> list:
    """文件名自然排序：数字按数值比较。"""
    parts = re.split(r"(\d+)", path.name.lower())
    key = []
    for p in parts:
        if p.isdigit():
            key.append(int(p))
        else:
            key.append(p)
    return key


def list_artwork_ordered(folder: Path) -> tuple[list[Path], list[str]]:
    """
    按文件名排序收集画稿；第 1 张 = shot01，第 2 张 = shot02……
    返回 (有序路径列表, warnings)。
    """
    warnings: list[str] = []
    if not folder.is_dir():
        return [], [f"画稿路径不是文件夹: {folder}"]

    files = [
        p.resolve()
        for p in folder.iterdir()
        if p.is_file() and p.suffix.lower() in IMAGE_EXTENSIONS
    ]
    files.sort(key=_natural_sort_key)

    if not files:
        warnings.append("画稿文件夹中未找到图片文件")
    return files, warnings


def index_artwork_folder(folder: Path) -> tuple[dict[int, Path], list[str]]:
    """shot_number (1-based) -> 画稿路径，按文件夹排序顺序映射。"""
    ordered, warnings = list_artwork_ordered(folder)
    index = {i + 1: path for i, path in enumerate(ordered)}
    return index, warnings
