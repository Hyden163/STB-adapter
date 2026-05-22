import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pptx import Presentation
from pptx.util import Inches, Pt

from backend.models import Shot
from backend.parsers.shot_text import (
    apply_text_to_template_cell,
    ensure_shot_prefix,
    has_shot_prefix,
    shot_text_for_cell,
    template_cell_is_vo_only,
)
from backend.parsers.text_style import capture_template_text_style, set_text_with_template_style


def test_ensure_shot_prefix():
    s = ensure_shot_prefix(Shot(3, "俯拍大全景"))
    assert has_shot_prefix(s.text)
    assert "Shot 3" in s.text
    assert "俯拍" in s.text


def test_vo_only_cell_skipped():
    template = "VO\n旁白说明保留"
    out = apply_text_to_template_cell(
        2,
        {2: Shot(2, "Shot 2\n不应写入")},
        template,
    )
    assert out is None
    assert template_cell_is_vo_only(template)


def test_shot_and_vo_cell_filled():
    template = "车迷 VO: 旁白\nShot 1: 旧描述"
    out = apply_text_to_template_cell(9, {9: Shot(9, "Shot 9\n新描述")}, template)
    assert out is not None
    assert not template_cell_is_vo_only(template)


def test_fill_desc_fixed_eight_point():
    prs = Presentation()
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    box = slide.shapes.add_textbox(Inches(1), Inches(1), Inches(3), Inches(1))
    box.text_frame.text = "模版旧描述文字"
    for run in box.text_frame.paragraphs[0].runs:
        run.font.size = Pt(14)
        run.font.name = "Arial"

    style = capture_template_text_style(box.text_frame)
    assert style.font_size == Pt(14)
    assert style.font_name == "Arial"

    set_text_with_template_style(box, "Shot 1\n新描述正文", 1)
    run = box.text_frame.paragraphs[0].runs[0]
    assert run.font.size == Pt(14)
    assert run.font.name == "Arial"
    assert "新描述正文" in box.text_frame.text


def test_blank_cell_text():
    t = shot_text_for_cell(13, {12: Shot(12, "Shot 12\n末镜")})
    assert t is not None
    assert "blank" in t
    assert "Shot 13" in t


if __name__ == "__main__":
    test_ensure_shot_prefix()
    test_vo_only_cell_skipped()
    test_shot_and_vo_cell_filled()
    test_fill_desc_fixed_eight_point()
    test_blank_cell_text()
    print("shot_text tests passed.")
