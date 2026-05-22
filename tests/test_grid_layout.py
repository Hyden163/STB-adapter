import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.parsers.grid_layout import (
    PER_PAGE,
    page_preview_label,
    page_shot_range,
    required_pages,
    shot_to_cell_index,
    shot_to_page,
)


def test_shot09_on_page2_cell0():
    assert shot_to_page(9) == 2
    assert shot_to_cell_index(9) == 0
    assert list(page_shot_range(2))[0] == 9


def test_required_pages():
    assert required_pages(8) == 1
    assert required_pages(9) == 2
    assert required_pages(0) == 0


def test_page_preview_label():
    assert "第1页" in page_preview_label(1, 10)
    assert "SHOT01" in page_preview_label(1, 10)
    assert "SHOT09" in page_preview_label(2, 10)


if __name__ == "__main__":
    test_shot09_on_page2_cell0()
    test_required_pages()
    test_page_preview_label()
    print("grid_layout tests passed.")
