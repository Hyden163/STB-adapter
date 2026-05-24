import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from PIL import Image

from backend.parsers.summary_label_image import render_summary_cell_image


def test_summary_cell_uses_fit_mode(tmp_path: Path):
    art = tmp_path / "wide.png"
    Image.new("RGB", (400, 100), (255, 0, 0)).save(art)
    cache = tmp_path / "cache"
    out_cover = render_summary_cell_image(
        art,
        "Shot 1",
        frame_w=100,
        frame_h=80,
        label_band_h=34,
        fit_mode="cover",
        cache_dir=cache,
    )
    out_contain = render_summary_cell_image(
        art,
        "Shot 2",
        frame_w=100,
        frame_h=80,
        label_band_h=34,
        fit_mode="contain",
        cache_dir=cache,
    )
    assert out_cover.is_file() and out_contain.is_file()
    with Image.open(out_cover) as cover, Image.open(out_contain) as contain:
        assert cover.size == contain.size == (200, 160)
        # cover 裁切：左右应贴边；contain 上下有黑边
        assert cover.getpixel((0, 50))[0] > 200
        assert contain.getpixel((0, 50))[0] < 20
