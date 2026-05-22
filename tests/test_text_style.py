import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.util import Inches, Pt

from backend.parsers.shot_text import format_shot_label
from backend.parsers.text_style import (
    capture_role_styles,
    set_text_with_template_style,
    split_description_text,
)


def test_split_description():
    h, b = split_description_text(
        "Shot 99\n特写，仪表盘中报警。", 3, "Shot 01\n模版"
    )
    assert h == "Shot 03"
    assert "特写" in b
    assert "99" not in b


def test_format_shot_label_page2():
    assert format_shot_label(9, "Shot 01") == "Shot 09"
    assert format_shot_label(16, "Shot 1:") == "Shot 16"


def test_vo_and_shot_same_cell_updates_number():
    prs = Presentation()
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    box = slide.shapes.add_textbox(Inches(0.5), Inches(5), Inches(2), Inches(1.2))
    tf = box.text_frame
    tf.clear()
    p0 = tf.paragraphs[0]
    r0 = p0.add_run()
    r0.text = "车迷1 VO: 今儿必胜!"
    p0.runs[0].font.size = Pt(9)

    p1 = tf.add_paragraph()
    r1 = p1.add_run()
    r1.text = "Shot 1:"
    r1.font.size = Pt(10)
    r1.font.bold = True
    r1b = p1.add_run()
    r1b.text = " 旧描述"
    r1b.font.size = Pt(8)
    r1b.font.bold = False

    tpl = "\n".join(_para_text(p) for p in tf.paragraphs)
    set_text_with_template_style(box, "Shot 99\n俯视大全景", 9, template_text=tpl)
    assert "今儿必胜" in tf.text
    assert "Shot 09" in tf.text or "Shot 9" in tf.text
    assert "Shot 1:" not in tf.text
    assert "俯视" in tf.text
    desc_run = tf.paragraphs[1].runs[-1]
    assert desc_run.font.size == Pt(14)
    assert desc_run.font.bold is False


def test_preserve_vo_and_mixed_styles():
    prs = Presentation()
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    box = slide.shapes.add_textbox(Inches(0.5), Inches(5), Inches(2), Inches(1.2))
    tf = box.text_frame
    tf.clear()
    p0 = tf.paragraphs[0]
    r0 = p0.add_run()
    r0.text = "车迷1 VO: 今儿必胜!"
    r0.font.size = Pt(9)
    r0.font.color.rgb = RGBColor(0, 112, 192)

    p1 = tf.add_paragraph()
    r1 = p1.add_run()
    r1.text = "Shot 3:"
    r1.font.size = Pt(10)

    p2 = tf.add_paragraph()
    r2 = p2.add_run()
    r2.text = "模版旧描述"
    r2.font.size = Pt(8)

    shot_style, desc_style = capture_role_styles(tf)
    assert shot_style.font_size == Pt(10)
    assert desc_style.font_size == Pt(14)

    set_text_with_template_style(
        box,
        "Shot 99\n特写，仪表盘中报警。",
        3,
        template_text="Shot 3:\n模版旧描述",
    )
    assert "Shot 03" in tf.text or "Shot 3" in tf.text

    assert "今儿必胜" in tf.text
    assert "特写" in tf.text
    assert "VO" in tf.text

    vo_run = tf.paragraphs[0].runs[0]
    assert vo_run.font.size == Pt(9)

    shot_para = tf.paragraphs[1]
    assert "特写" in _para_text(shot_para)
    desc_run = shot_para.runs[-1]
    assert desc_run.font.size == Pt(14)


def _para_text(p):
    return "".join(r.text for r in p.runs)


if __name__ == "__main__":
    test_split_description()
    test_format_shot_label_page2()
    test_vo_and_shot_same_cell_updates_number()
    test_preserve_vo_and_mixed_styles()
    print("text_style tests passed.")
