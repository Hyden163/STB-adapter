"""裁切：Keynote 格子应覆盖错误的整页 PDF clip。"""

from __future__ import annotations

import unittest

from PIL import Image

from extract_cropped_from_keynote import (
    DrawnImage,
    KeynoteSlot,
    apply_slot_clip,
    crop_visible,
)


class SlotClipCropTests(unittest.TestCase):
    def test_apply_slot_clip_replaces_full_page_clip(self):
        im = DrawnImage(
            page_index=0,
            page_height=720.0,
            page_width=1280.0,
            clip_x=0.0,
            clip_y=0.0,
            clip_w=1280.0,
            clip_h=720.0,
            place_x=100.0,
            place_y=200.0,
            drawn_w=626.5,
            drawn_h=352.4,
            skew_b=0.0,
            skew_c=0.0,
            xobject_name="/Im1",
        )
        slot = KeynoteSlot(page_index=0, cx=225.0, cy=150.0, w=250.0, h=132.0)
        fixed = apply_slot_clip(im, slot, slide_w=1280.0, slide_h=720.0)
        self.assertAlmostEqual(fixed.clip_w, 250.0, places=1)
        self.assertAlmostEqual(fixed.clip_h, 132.0, places=1)
        self.assertLess(fixed.clip_w * fixed.clip_h, 0.2 * 1280 * 720)

    def test_crop_visible_with_slot_clip_is_smaller_than_full_src(self):
        # 源图 400x200；CTM 把图放到页面上并放大到超出 100x50 格子
        src = Image.new("RGB", (400, 200), (20, 40, 60))
        # 在格子中心画一块亮色，便于确认裁到的是中间
        for y in range(75, 125):
            for x in range(150, 250):
                src.putpixel((x, y), (200, 10, 10))

        # drawn: 图像占 200x100 pt，格子 100x50 → 应裁出约一半
        im = DrawnImage(
            page_index=0,
            page_height=720.0,
            page_width=1280.0,
            clip_x=0.0,
            clip_y=0.0,
            clip_w=1280.0,  # 错误的整页 clip
            clip_h=720.0,
            place_x=100.0,
            place_y=300.0,
            drawn_w=200.0,
            drawn_h=100.0,
            skew_b=0.0,
            skew_c=0.0,
            xobject_name="/Im1",
        )
        slot = KeynoteSlot(page_index=0, cx=200.0, cy=370.0, w=100.0, h=50.0)
        fixed = apply_slot_clip(im, slot, slide_w=1280.0, slide_h=720.0)
        cropped = crop_visible(src, fixed)
        self.assertLess(cropped.size[0] * cropped.size[1], src.size[0] * src.size[1])
        # 未修 clip 时会得到整图
        bad = crop_visible(src, im)
        self.assertEqual(bad.size, src.size)


if __name__ == "__main__":
    unittest.main()
