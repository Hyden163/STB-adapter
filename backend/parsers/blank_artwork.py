from __future__ import annotations

from pathlib import Path

_BLANK_CACHE: Path | None = None

# 最小 1x1 黑图（无 Pillow 时）
_MIN_BLACK_PNG = (
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01"
    b"\x00\x00\x00\x01\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDAT"
    b"x\x9cc`\x80\x80\x80\x00\x00\x00\x02\x00\x01\xe5\x27\xde\xfc\x00\x00\x00\x00IEND\xaeB`\x82"
)


def get_blank_artwork(cache_dir: Path) -> Path:
    """生成带 blank 字样的黑色占位图（缓存到 cache_dir）。"""
    global _BLANK_CACHE
    if _BLANK_CACHE and _BLANK_CACHE.exists():
        return _BLANK_CACHE

    cache_dir.mkdir(parents=True, exist_ok=True)
    out = cache_dir / "blank_placeholder.png"

    try:
        from PIL import Image, ImageDraw, ImageFont

        img = Image.new("RGB", (640, 480), (0, 0, 0))
        draw = ImageDraw.Draw(img)
        label = "blank"
        try:
            font = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 48)
        except OSError:
            font = ImageFont.load_default()
        bbox = draw.textbbox((0, 0), label, font=font)
        tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
        draw.text(
            ((640 - tw) // 2, (480 - th) // 2),
            label,
            fill=(255, 255, 255),
            font=font,
        )
        img.save(out, format="PNG")
    except ImportError:
        out.write_bytes(_MIN_BLACK_PNG)

    _BLANK_CACHE = out.resolve()
    return _BLANK_CACHE
