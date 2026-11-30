"""去掉 Keynote 拷贝外框。"""

from __future__ import annotations

import unittest

from PIL import Image, ImageDraw

from extract_cropped_from_keynote import trim_frame_border


class TrimBorderTests(unittest.TestCase):
    def test_trims_black_frame(self):
        im = Image.new("RGB", (200, 100), (0, 0, 0))
        draw = ImageDraw.Draw(im)
        draw.rectangle((10, 8, 189, 91), fill=(40, 120, 200))
        out = trim_frame_border(im)
        self.assertLess(out.size[0], 200)
        self.assertLess(out.size[1], 100)
        # 内容色应还在
        cx, cy = out.size[0] // 2, out.size[1] // 2
        self.assertEqual(out.getpixel((cx, cy)), (40, 120, 200))

    def test_no_border_unchanged(self):
        im = Image.new("RGB", (120, 80), (10, 20, 30))
        for y in range(80):
            for x in range(120):
                im.putpixel((x, y), ((x * 3) % 256, (y * 5) % 256, 90))
        out = trim_frame_border(im)
        self.assertEqual(out.size, im.size)


if __name__ == "__main__":
    unittest.main()
