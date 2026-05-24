"""行数固定排版已移除；保留自动行数 + 6/7/8 列的冒烟测试。"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.parsers.summary_layout import compute_summary_layout, paginate_summary_artwork


def test_eight_cols_auto_rows():
    ordered = [(i, Path(f"/tmp/s{i}.png")) for i in range(1, 29)]
    pages, _ = paginate_summary_artwork(
        ordered, 8, slide_w=1280, slide_h=720, frame_height_over_width=0.75
    )
    assert sum(len(p) for p in pages) == 28
    metrics, _ = compute_summary_layout(
        8, 1280.0, 720.0, frame_height_over_width=0.75
    )
    assert metrics.cols_per_row == 8
    assert metrics.rows_per_page >= 1
