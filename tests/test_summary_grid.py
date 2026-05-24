import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.parsers.summary_layout import (
    SummaryGridError,
    compute_summary_layout,
    validate_summary_cols,
)


def test_validate_cols_only_678():
    assert validate_summary_cols(6) == 6
    assert validate_summary_cols(7) == 7
    assert validate_summary_cols(8) == 8
    try:
        validate_summary_cols(5)
        raise AssertionError("expected error")
    except SummaryGridError:
        pass


def test_auto_rows_layout_for_six_cols():
    metrics, _ = compute_summary_layout(6, 1280.0, 720.0, frame_height_over_width=9 / 16)
    assert metrics.cols_per_row == 6
    assert metrics.rows_per_page >= 1
