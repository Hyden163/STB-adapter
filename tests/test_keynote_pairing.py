import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.parsers.grid_layout import PER_PAGE
from backend.fillers.keynote import (
    _ImageRef,
    _TextRef,
    _pair_shot_text_to_images,
    _parse_scan_output,
    _shot_description_texts,
)


def test_parse_scan_with_content_suffix():
    raw = """1:T:1,100,200|Shot 01
VO only
1:T:2,100,800|VO
blank
1:I:1,100,50,500,400,0
"""
    images, texts = _parse_scan_output(raw)
    assert len(images) == 1
    assert texts[1][0].content.startswith("Shot")
    assert texts[1][1].content == "VO"


def test_shot_description_skips_vo_only_row():
    texts = [
        _TextRef(1, (), 1, 100, 100, "text", "VO\n旁白"),
        _TextRef(1, (), 2, 100, 500, "text", "Shot 01\n描述一"),
        _TextRef(1, (), 3, 300, 500, "text", "Shot 02\n描述二"),
    ]
    shot = _shot_description_texts(texts)
    assert len(shot) == 2
    assert all("Shot" in t.content for t in shot)


def test_pair_by_column_x():
    imgs = [
        _ImageRef(1, 1, i, 100 + i * 200, 50, 400, 300)
        for i in range(1, 5)
    ]
    texts = [
        _TextRef(1, (1,), 10, 100, 600, "text", "VO"),
        _TextRef(1, (1,), 11, 300, 600, "text", "VO"),
        _TextRef(1, (1,), 12, 100, 900, "text", "Shot 01\na"),
        _TextRef(1, (1,), 13, 300, 900, "text", "Shot 02\nb"),
        _TextRef(1, (1,), 14, 500, 900, "text", "Shot 03\nc"),
        _TextRef(1, (1,), 15, 700, 900, "text", "Shot 04\nd"),
    ]
    paired = _pair_shot_text_to_images(imgs, texts)
    assert len(paired) == 4
    assert all(p is not None for p in paired)
    assert paired[0].content.endswith("a")
    assert paired[3].content.endswith("d")


def test_two_row_template_uses_bottom_band():
    """双行文本（上 VO 下 Shot）时取描述行。"""
    texts = []
    for col, x in enumerate((100, 300, 500, 700)):
        texts.append(_TextRef(1, (), col + 1, x, 200, "text", "VO"))
        texts.append(
            _TextRef(1, (), col + 9, x, 800, "text", f"Shot 0{col + 1}\nd{col}")
        )
    imgs = [_ImageRef(1, 0, i + 1, x, 50, 400, 300) for i, x in enumerate((100, 300, 500, 700))]
    paired = _pair_shot_text_to_images(imgs, texts)
    assert len(paired) == PER_PAGE
    assert all(p is not None and "Shot" in p.content for p in paired)
