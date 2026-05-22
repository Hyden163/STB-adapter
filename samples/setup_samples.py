#!/usr/bin/env python3
"""生成示例画稿（按文件名排序对应 shot01..）与 4×2 多页 PPTX 模版。"""
from pathlib import Path

from pptx import Presentation
from pptx.util import Inches, Pt

try:
    from PIL import Image
except ImportError:
    Image = None

SAMPLES = Path(__file__).parent
ART = SAMPLES / "artwork"

COLS = 4
ROWS = 2
PER_PAGE = COLS * ROWS
PAGES = 2


def make_images(count: int = 10):
    ART.mkdir(exist_ok=True)
    if Image is None:
        png1x1 = (
            b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01"
            b"\x00\x00\x00\x01\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDATx\x9cc``\x00\x00\x00\x02\x00\x01\xe5\x27\xde\xfc\x00\x00\x00\x00IEND\xaeB`\x82"
        )
        for i in range(1, count + 1):
            (ART / f"frame_{i:02d}.png").write_bytes(png1x1)
        return
    for i in range(1, count + 1):
        hue = (i * 37) % 255
        img = Image.new("RGB", (320, 240), (hue, 100, 200 - hue // 2))
        img.save(ART / f"frame_{i:02d}.png")


def _add_grid_page(prs: Presentation, page_num: int):
    blank = prs.slide_layouts[6]
    slide = prs.slides.add_slide(blank)
    w, h = Inches(2.2), Inches(1.65)
    gap_x, gap_y = Inches(0.15), Inches(0.2)
    x0, y0 = Inches(0.4), Inches(0.5)

    shot_base = (page_num - 1) * PER_PAGE
    for row in range(ROWS):
        for col in range(COLS):
            cell = row * COLS + col
            shot = shot_base + cell + 1
            left = x0 + col * (w + gap_x)
            top = y0 + row * (h + gap_y)
            art = ART / f"frame_{shot:02d}.png"
            if art.exists():
                slide.shapes.add_picture(str(art), left, top, width=w, height=h)
            else:
                slide.shapes.add_picture(
                    str(ART / "frame_01.png"), left, top, width=w, height=h
                )
            tx = slide.shapes.add_textbox(
                left, top + h + Inches(0.05), w, Inches(0.35)
            )
            tx.text_frame.text = f"shot{shot:02d}"
            for p in tx.text_frame.paragraphs:
                for run in p.runs:
                    run.font.size = Pt(10)


def make_template_pptx():
    make_images(10)
    prs = Presentation()
    prs.slide_width = Inches(10)
    prs.slide_height = Inches(7.5)
    for p in range(1, PAGES + 1):
        _add_grid_page(prs, p)
    out = SAMPLES / "template.pptx"
    prs.save(str(out))
    print(f"Created {out} ({PAGES} pages, {PER_PAGE} cells/page)")


if __name__ == "__main__":
    make_template_pptx()
    print(f"Artwork in {ART} (sorted order = shot01, shot02, …)")
