import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.parsers.summary_layout import (
    COL_GAP_RATIO,
    PAGE_MARGIN_RATIO,
    ROW_GAP_RATIO_AUTO,
    compute_summary_layout,
    paginate_summary_artwork,
    summary_page_preview_label,
)


def test_paginate_9_shots_6_cols():
    ordered = [(i, Path(f"/tmp/s{i:02d}.png")) for i in range(1, 10)]
    pages, _ = paginate_summary_artwork(ordered, 6, slide_w=1280, slide_h=720)
    assert len(pages) >= 1
    assert sum(len(p) for p in pages) == 9
    assert pages[0][0].label.startswith("Shot")


def test_summary_label():
    assert summary_page_preview_label(1, [1, 2, 3]) == "归总第1页"
    assert "SHOT" not in summary_page_preview_label(2, [10, 11])


def test_spacing_margins_and_auto_row_gap():
    metrics, _ = compute_summary_layout(6, 1280.0, 720.0)
    tol = 1.0
    assert metrics.cols_per_row == 6
    assert abs(metrics.page_margin - PAGE_MARGIN_RATIO * metrics.artwork_h) < tol
    assert abs(metrics.row_gap - ROW_GAP_RATIO_AUTO * metrics.artwork_h) < tol


def test_col_gap_tighter_than_row_gap():
    metrics, _ = compute_summary_layout(7, 1280.0, 720.0)
    assert metrics.col_gap < metrics.row_gap
    assert abs(metrics.col_gap - COL_GAP_RATIO * metrics.artwork_h) < 2.0


def test_cell_frame_includes_label_band():
    pages, _ = paginate_summary_artwork(
        [(1, Path("/tmp/a.png"))], 8, slide_w=1280, slide_h=720
    )
    c = pages[0][0]
    assert c.image_h > c.label_h
    assert c.image_y == c.label_y


def test_artwork_slot_matches_frame_aspect():
    pages, _ = paginate_summary_artwork(
        [(1, Path("/tmp/a.png"))],
        6,
        slide_w=1280,
        slide_h=720,
        frame_height_over_width=0.6,
    )
    c = pages[0][0]
    slot_h = c.image_h - c.label_band_h
    assert abs((slot_h / c.image_w) - 0.6) < 0.02
