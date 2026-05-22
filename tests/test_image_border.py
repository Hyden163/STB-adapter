import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.oxml.ns import qn
from pptx.util import Inches, Pt

from backend.parsers.artwork import index_artwork_folder
from backend.parsers.image_frame import replace_cell_image


def test_preserves_picture_border_and_frame_size():
    art_path = index_artwork_folder(ROOT / "samples" / "artwork")[0][1]
    with tempfile.TemporaryDirectory() as tmp:
        prs = Presentation()
        slide = prs.slides.add_slide(prs.slide_layouts[6])
        left, top, w, h = Inches(1), Inches(1), Inches(2), Inches(1.5)
        pic = slide.shapes.add_picture(str(art_path), left, top, width=w, height=h)
        pic.line.color.rgb = RGBColor(0, 0, 0)
        pic.line.width = Pt(1.5)

        before_w, before_h = int(pic.width), int(pic.height)
        el = pic._element
        ln_before = el.find(qn("p:spPr")).find(qn("a:ln"))

        replace_cell_image(slide, pic, art_path, cache_dir=Path(tmp) / "c")

        assert abs(int(pic.width) - before_w) < 5000
        assert abs(int(pic.height) - before_h) < 5000
        ln_after = pic._element.find(qn("p:spPr")).find(qn("a:ln"))
        assert ln_after is not None
        assert ln_before is not None


def test_aligns_separate_border_rect():
    art_path = index_artwork_folder(ROOT / "samples" / "artwork")[0][1]
    with tempfile.TemporaryDirectory() as tmp:
        prs = Presentation()
        slide = prs.slides.add_slide(prs.slide_layouts[6])
        left, top, w, h = Inches(1), Inches(1), Inches(2), Inches(1.5)
        frame = slide.shapes.add_shape(
            MSO_SHAPE.RECTANGLE, left, top, w, h
        )
        frame.fill.background()
        frame.line.color.rgb = RGBColor(255, 0, 0)
        frame.line.width = Pt(2)
        pic = slide.shapes.add_picture(
            str(art_path), left, top, width=w, height=h
        )

        replace_cell_image(slide, pic, art_path, cache_dir=Path(tmp) / "c")

        assert abs(int(frame.width) - int(w)) < 5000
        assert abs(int(frame.height) - int(h)) < 5000
        assert frame.line.width is not None


if __name__ == "__main__":
    test_preserves_picture_border_and_frame_size()
    test_aligns_separate_border_rect()
    print("image_border tests passed.")
