"""黑块占位：180° 翻转不应当成无法裁切的大旋转。"""

from __future__ import annotations

import unittest

from extract_cropped_from_keynote import (
    DrawnImage,
    _axis_tilt_deg,
    should_black_placeholder,
)


def _img(**kwargs) -> DrawnImage:
    base = dict(
        page_index=0,
        page_height=720.0,
        page_width=1280.0,
        clip_x=100.0,
        clip_y=200.0,
        clip_w=250.0,
        clip_h=132.0,
        place_x=100.0,
        place_y=200.0,
        drawn_w=250.0,
        drawn_h=132.0,
        skew_b=0.0,
        skew_c=0.0,
        xobject_name="/Im1",
    )
    base.update(kwargs)
    return DrawnImage(**base)


class BlackPlaceholderTests(unittest.TestCase):
    def test_180_flip_is_axis_aligned(self):
        # drawn_w 为负 → atan2 约 180°，但倾斜应为 0
        im = _img(drawn_w=-460.0, drawn_h=259.0)
        self.assertLess(_axis_tilt_deg(im), 1.0)
        self.assertFalse(should_black_placeholder(im))

    def test_upright_not_black(self):
        self.assertFalse(should_black_placeholder(_img()))

    def test_diagonal_is_black(self):
        import math

        # CTM 约 45°：第一列 (cos, sin)
        s = 140.0
        ang = math.radians(45)
        im = _img(
            drawn_w=s * math.cos(ang),
            skew_b=s * math.sin(ang),
            skew_c=-s * math.sin(ang),
            drawn_h=s * math.cos(ang),
        )
        self.assertGreater(_axis_tilt_deg(im), 40.0)
        self.assertTrue(should_black_placeholder(im))

    def test_huge_zoom_is_black(self):
        im = _img(drawn_w=2000.0, drawn_h=1000.0, clip_w=100.0, clip_h=50.0)
        self.assertTrue(should_black_placeholder(im))


if __name__ == "__main__":
    unittest.main()
