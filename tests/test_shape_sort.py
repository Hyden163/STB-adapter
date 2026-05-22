import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pptx.util import Inches

from backend.parsers.shape_sort import sort_shapes_grid


class _Box:
    def __init__(self, left, top, width=Inches(2), height=Inches(1.4)):
        self.left, self.top, self.width, self.height = left, top, width, height


def test_same_row_despite_slightly_different_top():
    """第 2 格 top 略小（更靠上）时仍按从左到右排，避免 shot1/2 对调。"""
    shot1 = _Box(Inches(0.3), Inches(1.05))
    shot2 = _Box(Inches(2.5), Inches(0.92))
    ordered = sort_shapes_grid([shot1, shot2])
    assert ordered[0] is shot1
    assert ordered[1] is shot2


def test_two_rows_four_columns():
    row1 = [_Box(Inches(0.3 + i * 2.2), Inches(1.0)) for i in range(4)]
    row2 = [_Box(Inches(0.3 + i * 2.2), Inches(3.2)) for i in range(4)]
    shuffled = [row2[1], row1[0], row1[2], row2[0], row1[1], row2[3], row1[3], row2[2]]
    ordered = sort_shapes_grid(shuffled)
    assert ordered == row1 + row2


if __name__ == "__main__":
    test_same_row_despite_slightly_different_top()
    test_two_rows_four_columns()
    print("shape_sort tests passed.")
