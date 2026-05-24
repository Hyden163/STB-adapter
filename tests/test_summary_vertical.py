import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.parsers.summary_layout import (
    _grid_height,
    _page_vertical_layout,
    paginate_summary_artwork,
)


def test_page_margin_is_half_artwork_height():
    ordered = [(i, Path(f"/tmp/s{i}.png")) for i in range(1, 7)]
    pages, _ = paginate_summary_artwork(
        ordered, 6, slide_w=1280, slide_h=720
    )
    c = pages[0][0]
    art_h = c.image_h - c.label_band_h
    expected_margin = 0.5 * art_h
    assert abs(c.image_y - expected_margin) < 3.0
