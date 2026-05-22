import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pptx import Presentation
from pptx.util import Inches, Pt

from backend.parsers.text_style import (
    _normalize_body_style,
    capture_role_styles,
    regular_font_name,
    set_text_with_template_style,
)
from backend.parsers.text_style import TemplateTextStyle


def test_regular_font_name_strips_bold():
    assert regular_font_name("PingFang SC Semibold") == "PingFang SC"
    assert regular_font_name("Arial Bold") == "Arial"


def test_body_style_never_bold():
    style = _normalize_body_style(
        TemplateTextStyle(font_name="Helvetica Bold", font_size=Pt(10), bold=True)
    )
    assert style.bold is False
    assert style.font_name == "Helvetica"
    assert style.font_size == Pt(14)
    assert style.char_spacing == -100


def test_body_style_char_spacing_from_template():
    style = _normalize_body_style(
        TemplateTextStyle(font_size=Pt(12), char_spacing=200, bold=True)
    )
    assert style.font_size == Pt(14)
    assert style.char_spacing == 100


def test_fill_desc_not_bold():
    prs = Presentation()
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    box = slide.shapes.add_textbox(Inches(1), Inches(1), Inches(3), Inches(1))
    tf = box.text_frame
    tf.text = "Shot 01:\n模版描述"
    tf.paragraphs[1].runs[0].font.bold = True
    tf.paragraphs[1].runs[0].font.size = Pt(9)

    set_text_with_template_style(box, "Shot 5\n新正文", 5, template_text=tf.text)
    run = box.text_frame.paragraphs[1].runs[-1]
    assert run.font.bold is False
    assert run.font.size == Pt(14)
    assert run.font._element.get("spc") == "-100"


if __name__ == "__main__":
    test_regular_font_name_strips_bold()
    test_body_style_never_bold()
    test_fill_desc_not_bold()
    print("regular_font tests passed.")
