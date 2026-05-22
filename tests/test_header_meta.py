import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pptx import Presentation
from pptx.util import Inches

from backend.models import StoryboardHeader
from backend.parsers.header_meta import (
    _normalize_header_label,
    fill_pptx_slide_header,
    keynote_fill_header_table_lines,
)


def test_normalize_header_labels():
    assert _normalize_header_label("Client:") == "client"
    assert _normalize_header_label("DATE") == "date"
    assert _normalize_header_label("Spot") == "spot"
    assert _normalize_header_label("Other") is None


def test_fill_pptx_header_right_cells():
    prs = Presentation()
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    rows, cols = 2, 8
    table = slide.shapes.add_table(rows, cols, Inches(0.5), Inches(0.2), Inches(9), Inches(0.6)).table
    table.cell(0, 0).text = "Client"
    table.cell(0, 2).text = "Title"
    table.cell(1, 0).text = "Spot"
    table.cell(1, 2).text = "Date"

    header = StoryboardHeader(
        client="测试客户",
        title="测试标题",
        spot="45sec",
        date="2026/05/22",
    )
    n = fill_pptx_slide_header(slide, header)
    assert n == 4
    assert table.cell(0, 1).text == "测试客户"
    assert table.cell(0, 3).text == "测试标题"
    assert table.cell(1, 1).text == "45sec"
    assert table.cell(1, 3).text == "2026/05/22"


def test_keynote_header_script_has_table_fill():
    lines = keynote_fill_header_table_lines()
    script = "\n".join(lines)
    assert "repeat with tblRef in tables" in script
    assert "headerTagForLabel" in script
    assert "ignoring case" not in script
    assert "set nextCol to c + 1" in script


if __name__ == "__main__":
    test_normalize_header_labels()
    test_fill_pptx_header_right_cells()
    test_keynote_header_script_has_table_fill()
    print("header_meta tests passed.")
