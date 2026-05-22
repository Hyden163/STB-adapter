import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.fillers.keynote_text_style import keynote_text_fill_applescript
from backend.parsers.text_style import (
    keynote_template_style_indices,
)
from pptx import Presentation
from pptx.util import Inches, Pt


def test_style_indices_inline_shot_desc():
    tpl = "Shot 01: 模版描述"
    idx = keynote_template_style_indices(tpl)
    assert idx.shot_char == 1
    assert idx.desc_char > 1


def test_style_indices_separate_desc_line():
    tpl = "VO\nShot 01\n模版描述"
    idx = keynote_template_style_indices(tpl)
    assert idx.desc_char > idx.shot_char


def test_keynote_fill_script_uses_object_text_paragraphs():
    script = "\n".join(
        keynote_text_fill_applescript(
            "text item 1",
            "Shot 3\n新描述",
            3,
            "Shot 01:\n旧描述",
            lambda s: s.replace('"', '\\"'),
        )
    )
    assert "tell text item 1" in script
    assert "font of character descIdx of object text" in script
    assert "paragraphs of (object text as text)" in script
    assert "set size of character ci of object text to 14" in script
    assert "isVoParagraph" in script
    assert '"black"' in script or "black" in script
    assert "set object text" in script
    assert "bold of character" not in script
    assert "regularFontName(descFn)" in script


def test_pptx_desc_size_regular_not_bold():
    prs = Presentation()
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    box = slide.shapes.add_textbox(Inches(1), Inches(1), Inches(3), Inches(1))
    tf = box.text_frame
    tf.text = "Shot 01:\n模版描述"
    tf.paragraphs[1].runs[0].font.size = Pt(9)
    tf.paragraphs[1].runs[0].font.bold = True

    from backend.parsers.text_style import set_text_with_template_style

    set_text_with_template_style(box, "Shot 5\n新正文", 5, template_text=tf.text)
    run = box.text_frame.paragraphs[1].runs[-1]
    assert run.font.size == Pt(14)
    assert run.font.bold is False
    assert run.font._element.get("spc") == "-100"


if __name__ == "__main__":
    test_style_indices_inline_shot_desc()
    test_style_indices_separate_desc_line()
    test_keynote_fill_script_uses_object_text_paragraphs()
    test_pptx_desc_size_regular_not_bold()
    print("keynote_text_style tests passed.")
