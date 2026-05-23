#!/usr/bin/env python3
"""将 AppIcon 纯黑背景转为透明（保留金色场记板线条）。"""
from __future__ import annotations

import colorsys
import sys
from pathlib import Path

from PIL import Image


def _background_alpha(r: int, g: int, b: int) -> int:
    """0=保留，255=全透明。深色且无饱和度的像素视为背景。"""
    if max(r, g, b) < 48:
        return 255
    h, s, v = colorsys.rgb_to_hsv(r / 255.0, g / 255.0, b / 255.0)
    if v < 0.14 and s < 0.28:
        return 255
    if v < 0.24 and s < 0.18 and max(r, g, b) < 70:
        return 255
    if v < 0.26 and s < 0.22:
        t = (v - 0.14) / 0.12 if v > 0.14 else 0.0
        return int(255 * (1.0 - max(0.0, min(1.0, t))))
    return 0


def remove_black_background(src: Path, dest: Path | None = None) -> Path:
    dest = dest or src
    im = Image.open(src).convert("RGBA")
    px = im.load()
    w, h = im.size
    for y in range(h):
        for x in range(w):
            r, g, b, a = px[x, y]
            if a == 0:
                continue
            ba = _background_alpha(r, g, b)
            if ba > 0:
                na = 0 if ba >= 250 else max(0, a - ba)
                px[x, y] = (r, g, b, na)
    # 边缘去黑晕：仅对仍不透明的像素保留
    im.save(dest, format="PNG")
    return dest


def main() -> None:
    root = Path(__file__).resolve().parent
    src = Path(sys.argv[1]) if len(sys.argv) > 1 else root / "AppIcon-1024.png"
    remove_black_background(src)
    print(f"已去底: {src}")


if __name__ == "__main__":
    main()
