import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.util import Inches, Pt

from backend.fillers.pptx import fill_pptx
from backend.models import Shot
from backend.parsers.artwork import index_artwork_folder
from backend.parsers.image_fit import (
    apply_pptx_contain_fit,
    apply_pptx_cover_fit,
    embedded_image_px_size,
    image_pixel_size,
    infer_display_mode,
    render_artwork_for_frame,
)
from backend.parsers.image_frame import replace_cell_image, snapshot_frame


def test_render_matches_frame_aspect():
    art = ROOT / "samples" / "artwork"
    if not art.exists():
        import subprocess

        subprocess.run(
            [sys.executable, str(ROOT / "samples" / "setup_samples.py")],
            check=True,
        )
    art_path = index_artwork_folder(art)[0][1]
    frame_w, frame_h = 2743200, 2057400
    out = render_artwork_for_frame(art_path, frame_w, frame_h, "cover")
    w_px, h_px = image_pixel_size(out)
    assert abs((w_px / h_px) - (frame_w / frame_h)) < 0.02
    out.unlink(missing_ok=True)


def test_infer_contain_when_template_has_fill_rect():
    art = ROOT / "samples" / "artwork"
    art_path = index_artwork_folder(art)[0][1]
    with tempfile.TemporaryDirectory() as tmp:
        prs = Presentation()
        slide = prs.slides.add_slide(prs.slide_layouts[6])
        pic = slide.shapes.add_picture(
            str(art_path), Inches(1), Inches(1), width=Inches(4), height=Inches(2)
        )
        apply_pptx_contain_fit(pic, art_path, (int(pic.width), int(pic.height)))
        assert infer_display_mode(pic) == "contain"


def test_native_cover_preserves_frame():
    art = ROOT / "samples" / "artwork"
    art_path = index_artwork_folder(art)[0][1]
    with tempfile.TemporaryDirectory() as tmp:
        prs = Presentation()
        slide = prs.slides.add_slide(prs.slide_layouts[6])
        pic = slide.shapes.add_picture(
            str(art_path), Inches(1), Inches(1), width=Inches(4), height=Inches(2)
        )
        frame = snapshot_frame(pic)
        cache = Path(tmp) / "cache"
        replace_cell_image(slide, pic, art_path, cache_dir=cache)
        shape = slide.shapes[0]
        assert abs(int(shape.width) - frame.width) < 5000
        assert abs(int(shape.height) - frame.height) < 5000


def test_native_contain_uses_fill_rect():
    art = ROOT / "samples" / "artwork"
    art_path = index_artwork_folder(art)[0][1]
    prs = Presentation()
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    pic = slide.shapes.add_picture(
        str(art_path), Inches(0), Inches(0), width=Inches(4), height=Inches(2)
    )
    apply_pptx_contain_fit(pic, art_path, (int(pic.width), int(pic.height)))
    from backend.parsers.image_fit import _pct_attr
    from pptx.oxml.ns import qn

    stretch = pic._pic.blipFill.find(qn("a:stretch"))
    fr = stretch.find(qn("a:fillRect"))
    margins = [_pct_attr(fr.get(k)) for k in ("l", "t", "r", "b")]
    assert max(margins) > 0.01


def test_fill_sample_template():
    samples = ROOT / "samples"
    tpl = samples / "template.pptx"
    if not tpl.exists():
        import subprocess

        subprocess.run([sys.executable, str(samples / "setup_samples.py")], check=True)
    shots = [Shot(1, "测试")]
    artwork_index, _ = index_artwork_folder(samples / "artwork")
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "filled.pptx"
        result = fill_pptx(tpl, shots, artwork_index, out)
        assert result.filled_image_count >= 1


if __name__ == "__main__":
    test_render_matches_frame_aspect()
    test_infer_contain_when_template_has_fill_rect()
    test_native_cover_preserves_frame()
    test_native_contain_uses_fill_rect()
    test_fill_sample_template()
    print("image_fit tests passed.")
