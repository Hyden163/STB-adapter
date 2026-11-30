"""剪贴板数据转 PNG：覆盖 PDF / 普通位图路径。"""
from __future__ import annotations

import io
import unittest
from pathlib import Path

from PIL import Image

import extract_cropped_from_keynote as mod


class FakeNSData:
    def __init__(self, raw: bytes):
        self._raw = raw

    def length(self) -> int:
        return len(self._raw)

    def __bytes__(self) -> bytes:
        return self._raw


class ClipboardPngTests(unittest.TestCase):
    def test_nsdata_png_roundtrip(self):
        buf = io.BytesIO()
        Image.new("RGB", (40, 20), (10, 20, 30)).save(buf, format="PNG")
        im = mod._nsdata_to_pil(FakeNSData(buf.getvalue()))
        self.assertEqual(im.size, (40, 20))
        self.assertEqual(im.getpixel((0, 0)), (10, 20, 30))

    def test_nsdata_pdf_via_nsimage(self):
        try:
            from AppKit import NSImage  # noqa: F401
            from Foundation import NSData
        except ImportError:
            self.skipTest("no AppKit")
        # 用 PIL 生成的单页不够稳；改为 NSImage 画一个小 PDF 再走同一路径
        # 这里用一份确能被 NSImage 打开的极简 PDF
        pdf = (
            b"%PDF-1.4\n"
            b"1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj\n"
            b"2 0 obj<</Type/Pages/Count 1/Kids[3 0 R]>>endobj\n"
            b"3 0 obj<</Type/Page/MediaBox[0 0 60 40]/Parent 2 0 R>>endobj\n"
            b"xref\n0 4\n0000000000 65535 f \n"
            b"0000000009 00000 n \n0000000052 00000 n \n0000000101 00000 n \n"
            b"trailer<</Size 4/Root 1 0 R>>\nstartxref\n178\n%%EOF\n"
        )
        ns = NSData.dataWithBytes_length_(pdf, len(pdf))
        nsimg = NSImage.alloc().initWithData_(ns)
        if nsimg is None:
            self.skipTest("本机 NSImage 无法打开测试 PDF")
        im = mod._nsdata_to_pil(ns)
        self.assertGreaterEqual(im.size[0], 1)
        self.assertGreaterEqual(im.size[1], 1)


if __name__ == "__main__":
    unittest.main()
