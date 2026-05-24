from __future__ import annotations

import uuid
from copy import deepcopy
from pathlib import Path

from pptx.oxml import parse_xml
from pptx.oxml.ns import qn

EMU_PER_INCH = 914400
RENDER_DPI = 144
_STRETCH_TAG = qn("a:stretch")
_FILLRECT_TAG = qn("a:fillRect")
_SRCRECT_TAG = qn("a:srcRect")
_BLIP_TAG = qn("a:blip")


def emu_to_pixels(emu: int) -> int:
    return max(1, int(emu / EMU_PER_INCH * RENDER_DPI))


def image_pixel_size(path: Path) -> tuple[int, int]:
    try:
        from PIL import Image

        with Image.open(path) as im:
            return im.size
    except Exception:
        return (1, 1)


def embedded_image_px_size(shape) -> tuple[int, int] | None:
    try:
        if hasattr(shape, "image"):
            return shape.image.size
    except Exception:
        pass
    try:
        pic = getattr(shape, "_pic", None)
        if pic is None:
            return None
        r_id = pic.blip_rId
        if not r_id:
            return None
        image_part = shape.part.related_parts[r_id]
        return image_part._px_size
    except Exception:
        return None


def _pct_attr(raw) -> float:
    v = float(raw or 0)
    return v / 100000.0 if v > 1.0 else v


def _fill_rect_margins(fill_rect) -> tuple[float, float, float, float]:
    return (
        _pct_attr(fill_rect.get("l")),
        _pct_attr(fill_rect.get("t")),
        _pct_attr(fill_rect.get("r")),
        _pct_attr(fill_rect.get("b")),
    )


def _stretch_fill_rect(shape) -> tuple[float, float, float, float] | None:
    try:
        pic = getattr(shape, "_pic", None)
        if pic is None:
            return None
        bf = pic.blipFill
        stretch = bf.find(_STRETCH_TAG)
        if stretch is None:
            return None
        fr = stretch.find(_FILLRECT_TAG)
        if fr is None:
            return (0.0, 0.0, 0.0, 0.0)
        return _fill_rect_margins(fr)
    except Exception:
        return None


def _src_rect(shape) -> tuple[float, float, float, float]:
    try:
        pic = getattr(shape, "_pic", None)
        if pic is None:
            return (0.0, 0.0, 0.0, 0.0)
        return (
            float(pic.srcRect_l),
            float(pic.srcRect_t),
            float(pic.srcRect_r),
            float(pic.srcRect_b),
        )
    except Exception:
        return (0.0, 0.0, 0.0, 0.0)


def template_fit_mode_from_blip_fill(blip_fill) -> str:
    """
    从模版 blipFill 判断占位图如何适配框。
    contain: 模版使用 stretch/fillRect 留白
    cover: 模版使用裁切填满（或无留白配置）
    """
    if blip_fill is None:
        return "cover"
    stretch = blip_fill.find(_STRETCH_TAG)
    if stretch is not None:
        fr = stretch.find(_FILLRECT_TAG)
        if fr is not None:
            margins = _fill_rect_margins(fr)
            if max(margins) > 0.02:
                return "contain"
    src = blip_fill.find(_SRCRECT_TAG)
    if src is not None:
        vals = (
            _pct_attr(src.get("l")),
            _pct_attr(src.get("t")),
            _pct_attr(src.get("r")),
            _pct_attr(src.get("b")),
        )
        if max(vals) > 0.01:
            return "cover"
    return "cover"


def template_fit_mode(shape) -> str:
    try:
        return template_fit_mode_from_blip_fill(shape._pic.blipFill)
    except Exception:
        return "cover"


def infer_display_mode(shape) -> str:
    """与 template_fit_mode 一致，供外部读取。"""
    return template_fit_mode(shape)


def _clear_src_rect(blip_fill) -> None:
    src = blip_fill.find(_SRCRECT_TAG)
    if src is not None:
        blip_fill.remove(src)


def _clear_stretch(blip_fill) -> None:
    stretch = blip_fill.find(_STRETCH_TAG)
    if stretch is not None:
        blip_fill.remove(stretch)


def _set_contain_fill_rect(blip_fill, l: float, t: float, r: float, b: float) -> None:
    _clear_src_rect(blip_fill)
    stretch = blip_fill.find(_STRETCH_TAG)
    if stretch is None:
        stretch = parse_xml(
            '<a:stretch xmlns:a="http://schemas.openformats.org/drawingml/2006/main">'
            "<a:fillRect/></a:stretch>"
        )
        blip_fill.append(stretch)
    fill_rect = stretch.find(_FILLRECT_TAG)
    if fill_rect is None:
        fill_rect = parse_xml(
            '<a:fillRect xmlns:a="http://schemas.openformats.org/drawingml/2006/main"/>'
        )
        stretch.append(fill_rect)
    fill_rect.set("l", str(int(l * 100000)))
    fill_rect.set("t", str(int(t * 100000)))
    fill_rect.set("r", str(int(r * 100000)))
    fill_rect.set("b", str(int(b * 100000)))


def _embed_artwork(shape, art_path: Path) -> tuple[int, int]:
    image_part, r_id = shape.part.get_or_add_image_part(str(art_path.resolve()))
    blip = shape._pic.blipFill.blip
    blip.rEmbed = r_id
    return image_part._px_size


def apply_artwork_with_template_fit(
    shape,
    art_path: Path,
    view_size: tuple[int, int],
    template_blip_fill,
) -> None:
    """
    按模版占位图的适配方式嵌入画稿（等比，不拉伸变形）。
    只改 blip 引用与裁切/留白，不整段替换 shape。
    """
    vw, vh = int(view_size[0]), int(view_size[1])
    px_size = _embed_artwork(shape, art_path)
    iw, ih = px_size
    bf = shape._pic.blipFill
    mode = template_fit_mode_from_blip_fill(template_blip_fill)

    if mode == "contain":
        scale = min(vw / iw, vh / ih)
        sw, sh = iw * scale, ih * scale
        l = max(0.0, (vw - sw) / (2 * vw))
        t = max(0.0, (vh - sh) / (2 * vh))
        _set_contain_fill_rect(bf, l, t, l, t)
    else:
        _clear_stretch(bf)
        shape._pic.crop_to_fit(px_size, (vw, vh))


def reset_blip_crop(shape) -> None:
    try:
        pic = shape._pic
        pic.srcRect_l = 0.0
        pic.srcRect_t = 0.0
        pic.srcRect_r = 0.0
        pic.srcRect_b = 0.0
        bf = pic.blipFill
        sr = bf.find(_SRCRECT_TAG)
        if sr is not None:
            bf.remove(sr)
    except Exception:
        pass


def apply_pptx_cover_fit(shape, art_path: Path, view_size: tuple[int, int]) -> None:
    tpl = deepcopy(shape._pic.blipFill)
    apply_artwork_with_template_fit(shape, art_path, view_size, tpl)


def apply_pptx_contain_fit(shape, art_path: Path, view_size: tuple[int, int]) -> None:
    tpl = deepcopy(shape._pic.blipFill)
    vw, vh = int(view_size[0]), int(view_size[1])
    px_size = _embed_artwork(shape, art_path)
    iw, ih = px_size
    scale = min(vw / iw, vh / ih)
    sw, sh = iw * scale, ih * scale
    l = max(0.0, (vw - sw) / (2 * vw))
    t = max(0.0, (vh - sh) / (2 * vh))
    _set_contain_fill_rect(shape._pic.blipFill, l, t, l, t)


def apply_pptx_crop_to_fit(pic_shape, art_path: Path) -> None:
    view_w, view_h = int(pic_shape.width), int(pic_shape.height)
    apply_pptx_cover_fit(pic_shape, art_path, (view_w, view_h))


def render_artwork_for_frame(
    art_path: Path,
    width_emu: int,
    height_emu: int,
    mode: str = "cover",
    cache_dir: Path | None = None,
    *,
    letterbox_rgb: tuple[int, int, int] = (255, 255, 255),
) -> Path:
    from PIL import Image

    w_px = emu_to_pixels(width_emu)
    h_px = emu_to_pixels(height_emu)
    art_path = art_path.resolve()

    with Image.open(art_path) as im:
        im = im.convert("RGB")
        if mode == "contain":
            scale = min(w_px / im.width, h_px / im.height)
            nw, nh = max(1, int(im.width * scale)), max(1, int(im.height * scale))
            resized = im.resize((nw, nh), Image.Resampling.LANCZOS)
            canvas = Image.new("RGB", (w_px, h_px), letterbox_rgb)
            canvas.paste(resized, ((w_px - nw) // 2, (h_px - nh) // 2))
            out_im = canvas
        else:
            scale = max(w_px / im.width, h_px / im.height)
            nw, nh = max(1, int(im.width * scale)), max(1, int(im.height * scale))
            im = im.resize((nw, nh), Image.Resampling.LANCZOS)
            left = (nw - w_px) // 2
            top = (nh - h_px) // 2
            out_im = im.crop((left, top, left + w_px, top + h_px))

    if cache_dir:
        cache_dir.mkdir(parents=True, exist_ok=True)
        out = cache_dir / f"cell_{uuid.uuid4().hex[:10]}.png"
    else:
        import os
        import tempfile

        fd, name = tempfile.mkstemp(suffix=".png")
        os.close(fd)
        out = Path(name)

    out_im.save(out, format="PNG", optimize=True)
    return out
