"""画稿导出顺序：先按页，再同页从左到右、从上到下。"""

from __future__ import annotations

import unittest

from extract_cropped_from_keynote import (
    KeynoteImageRef,
    sort_keynote_image_refs_reading_order,
)


def _ref(page: int, idx: int, cx: float, cy: float) -> KeynoteImageRef:
    return KeynoteImageRef(
        page_num=page, image_index=idx, cx=cx, cy=cy, w=250.0, h=132.0
    )


class ImageRefOrderTests(unittest.TestCase):
    def test_pages_then_reading_order(self):
        # 故意打乱：第 2 页的上方格子若全局按 Y 排会插到第 1 页中间
        refs = [
            _ref(2, 1, 100, 100),
            _ref(1, 2, 400, 100),
            _ref(1, 1, 100, 100),
            _ref(1, 3, 100, 400),
            _ref(2, 2, 400, 100),
        ]
        ordered = sort_keynote_image_refs_reading_order(refs)
        keys = [(r.page_num, r.image_index) for r in ordered]
        self.assertEqual(
            keys,
            [
                (1, 1),
                (1, 2),
                (1, 3),
                (2, 1),
                (2, 2),
            ],
        )


if __name__ == "__main__":
    unittest.main()
