from __future__ import annotations

import hashlib
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from backend.parsers.image_fit import render_artwork_for_frame

# 导出像素密度（相对 Keynote 点）；与 image_fit.emu_to_pixels 对齐
RENDER_SCALE = 2
PT_TO_EMU = 12700
LABEL_TEXT_RGB = (255, 255, 255, 255)
LABEL_BG_RGBA = (0, 0, 0, 160)


def _load_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for path in (
        "/System/Library/Fonts/PingFang.ttc",
        "/System/Library/Fonts/Helvetica.ttc",
        "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
        "/System/Library/Fonts/Supplemental/Arial.ttf",
    ):
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            continue
    return ImageFont.load_default()


def _paste_artwork_in_box(
    art_path: Path,
    box_w: int,
    box_h: int,
    *,
    fit_mode: str,
    cache_dir: Path,
) -> Image.Image:
    """与分镜模版相同 cover/contain，画稿区尺寸与模版框比例一致。"""
    mode = fit_mode if fit_mode in ("cover", "contain") else "cover"
    w_pt = box_w / RENDER_SCALE
    h_pt = box_h / RENDER_SCALE
    fitted = render_artwork_for_frame(
        art_path,
        int(w_pt * PT_TO_EMU),
        int(h_pt * PT_TO_EMU),
        mode=mode,
        cache_dir=cache_dir,
        letterbox_rgb=(0, 0, 0),
    )
    art = Image.open(fitted).convert("RGBA")
    if art.size != (box_w, box_h):
        # 仅居中贴入，禁止拉伸变形
        layer = Image.new("RGBA", (box_w, box_h), (0, 0, 0, 255))
        layer.paste(art, ((box_w - art.width) // 2, (box_h - art.height) // 2))
        art = layer
    return art


def render_summary_cell_image(
    artwork_path: Path,
    label: str,
    *,
    frame_w: float,
    frame_h: float,
    label_band_h: float,
    fit_mode: str,
    cache_dir: Path,
) -> Path:
    """
    生成归总格整格图：顶栏白字镜号 + 画稿按模版 cover/contain 适配（与分镜一致）。
    """
    mode = fit_mode if fit_mode in ("cover", "contain") else "cover"
    cache_dir.mkdir(parents=True, exist_ok=True)
    key = hashlib.sha1(
        (
            f"{artwork_path.resolve()}|{label}|{frame_w}|{frame_h}|"
            f"{label_band_h}|{mode}"
        ).encode("utf-8")
    ).hexdigest()[:16]
    out = cache_dir / f"cell_{key}.png"

    if out.is_file() and out.stat().st_mtime >= artwork_path.stat().st_mtime:
        return out

    pw = max(1, int(frame_w * RENDER_SCALE))
    ph = max(1, int(frame_h * RENDER_SCALE))
    band_px = max(1, int(label_band_h * RENDER_SCALE))
    art_box_h = max(1, ph - band_px)

    canvas = Image.new("RGBA", (pw, ph), (0, 0, 0, 255))
    draw = ImageDraw.Draw(canvas)

    text = (label or "").strip() or "Shot"
    font_size = max(12, min(28, band_px - 4))
    font = _load_font(font_size)
    bbox = draw.textbbox((0, 0), text, font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    tx = max(4, (pw - tw) // 2)
    ty = max(2, (band_px - th) // 2)
    draw.rectangle((0, 0, pw, band_px), fill=LABEL_BG_RGBA)
    draw.text((tx, ty), text, fill=LABEL_TEXT_RGB, font=font)

    art = _paste_artwork_in_box(
        artwork_path,
        pw,
        art_box_h,
        fit_mode=mode,
        cache_dir=cache_dir,
    )
    canvas.paste(art, (0, band_px), art)

    canvas.save(out, format="PNG", optimize=True)
    return out
