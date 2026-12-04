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


class GroupCanvasTests(unittest.TestCase):
    def test_group_uses_original_pixels_not_slide_points(self):
        background = Image.new("RGB", (2000, 1060), (10, 20, 30))
        overlay = Image.new("RGBA", (1000, 1040), (255, 0, 0, 255))
        pieces = [
            mod.GroupPiece(0, 0, 200, 106, background),
            mod.GroupPiece(100, 1, 100, 104, overlay),
        ]
        out = mod.render_group_canvas(200, 106, pieces)
        self.assertGreaterEqual(out.size[0], 2000)
        self.assertGreaterEqual(out.size[1], 1000)
        self.assertEqual(out.getpixel((50, 50)), (10, 20, 30))
        self.assertEqual(out.getpixel((1500, 100))[0], 255)


class ScaledGroupTests(unittest.TestCase):
    def test_long_side_becomes_2k(self):
        width, height = mod.scaled_group_size(200, 106)
        self.assertAlmostEqual(width, 2000)
        self.assertAlmostEqual(height, 1060)

    def test_already_large_group_is_not_grown(self):
        self.assertEqual(mod.scaled_group_size(2400, 1200), (2400, 1200))

    def test_fit_shrinks_retina_copy_back_to_2k(self):
        big = Image.new("RGB", (4000, 2120), (1, 2, 3))
        fitted = mod._fit_long_side(big)
        self.assertEqual(fitted.size, (2000, 1060))


class ClipboardPngTests(unittest.TestCase):
    def test_pdf_render_scale_enlarges_small_group_only(self):
        self.assertAlmostEqual(mod.pdf_render_scale(400, 300), 3200 / 400)
        self.assertEqual(mod.pdf_render_scale(4000, 3000), 1.0)
        self.assertEqual(mod.pdf_render_scale(100, 80), 8.0)

    def test_choose_largest_skips_blank_and_keeps_bigger_picture(self):
        small = Image.new("RGB", (80, 60), (20, 30, 40))
        small.paste((200, 10, 10), (0, 0, 40, 60))
        blank = Image.new("RGB", (800, 600), (255, 255, 255))
        big = Image.new("RGB", (640, 480), (20, 30, 40))
        big.paste((200, 10, 10), (0, 0, 320, 480))
        chosen = mod.choose_largest_image([small, blank, big])
        self.assertEqual(chosen.size, (640, 480))

    def test_pdf_group_renders_larger_than_point_size(self):
        try:
            from Quartz import (
                CGContextFillRect,
                CGContextSetRGBFillColor,
                CGDataConsumerCreateWithCFData,
                CGPDFContextBeginPage,
                CGPDFContextClose,
                CGPDFContextCreate,
                CGPDFContextEndPage,
                CGRectMake,
            )
            from Foundation import NSMutableData
        except ImportError:
            self.skipTest("no Quartz")
        data = NSMutableData.alloc().init()
        consumer = CGDataConsumerCreateWithCFData(data)
        media = CGRectMake(0, 0, 80, 40)
        ctx = CGPDFContextCreate(consumer, media, None)
        self.assertIsNotNone(ctx)
        CGPDFContextBeginPage(ctx, None)
        CGContextSetRGBFillColor(ctx, 1, 0, 0, 1)
        CGContextFillRect(ctx, CGRectMake(0, 0, 80, 40))
        CGPDFContextEndPage(ctx)
        CGPDFContextClose(ctx)
        im = mod._nsdata_to_pil(data)
        self.assertEqual(im.size, (80 * 8, 40 * 8))
        self.assertGreater(im.getpixel((10, 10))[0], 200)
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
