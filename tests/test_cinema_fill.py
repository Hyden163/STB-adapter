import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.util import Inches, Pt

from backend.fillers.keynote_text_style import keynote_text_fill_applescript
from backend.parsers.text_style import set_text_with_template_style
from backend.style.cinema_fill import (
    CINEMA_DESC_TEXT_RGB,
    CINEMA_SHOT_TEXT_RGB,
    CINEMA_SLIDE_BG_RGB,
    CINEMA_VO_TEXT_RGB,
    apply_pptx_cinema_surfaces,
)


def test_pptx_slide_background_and_desc_color():
    prs = Presentation()
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    apply_pptx_cinema_surfaces(slide)
    assert slide.background.fill.fore_color.rgb == CINEMA_SLIDE_BG_RGB

    box = slide.shapes.add_textbox(Inches(1), Inches(1), Inches(3), Inches(1))
    _ = box.fill
    tf = box.text_frame
    tf.text = "Shot 01:\n模版描述"
    set_text_with_template_style(box, "Shot 2\n新描述正文", 2, template_text=tf.text)
    shot_run = tf.paragraphs[1].runs[0]
    desc_run = tf.paragraphs[1].runs[-1]
    assert shot_run.font.color.rgb == CINEMA_SHOT_TEXT_RGB
    assert desc_run.font.color.rgb == CINEMA_DESC_TEXT_RGB
    assert desc_run.font.size == Pt(14)


def test_pptx_vo_theme_color():
    prs = Presentation()
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    box = slide.shapes.add_textbox(Inches(1), Inches(1), Inches(3), Inches(1.2))
    tf = box.text_frame
    tf.clear()
    p0 = tf.paragraphs[0]
    p0.add_run().text = "车迷1 VO: 测试"
    p1 = tf.add_paragraph()
    p1.add_run().text = "Shot 1:"
    tpl = tf.text
    set_text_with_template_style(box, "Shot 3\n描述", 3, template_text=tpl)
    vo_run = tf.paragraphs[0].runs[0]
    assert vo_run.font.color.rgb == CINEMA_VO_TEXT_RGB


def test_keynote_script_cinema_colors():
    script = "\n".join(
        keynote_text_fill_applescript(
            "text item 1",
            "Shot 3\n新描述",
            3,
            "Shot 01:\n旧描述",
            lambda s: s.replace('"', '\\"'),
        )
    )
    assert "color fill" not in script
    assert "the color of character" in script
    assert '"black"' in script
    assert "isVoParagraph" in script


if __name__ == "__main__":
    test_pptx_slide_background_and_desc_color()
    test_pptx_vo_theme_color()
    test_keynote_script_cinema_colors()
    print("cinema_fill tests passed.")
