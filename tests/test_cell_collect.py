import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pptx import Presentation
from pptx.util import Inches, Pt

from backend.fillers.pptx import fill_pptx
from backend.models import Shot
from backend.parsers.cell_collect import collect_slide_cell_units
from backend.parsers.artwork import index_artwork_folder


def _make_storyboard_slide(slide, page_base: int, vo_above: bool = True):
    """模拟分镜格：画稿 + 同框 VO/Shot 描述（与 Mobil 模版类似）。"""
    w, h = Inches(2.0), Inches(1.4)
    gap_x, gap_y = Inches(0.2), Inches(0.25)
    x0, y0 = Inches(0.3), Inches(1.0)
    art = ROOT / "samples" / "artwork"
    art_files = sorted(art.glob("*.png"))
    for row in range(2):
        for col in range(4):
            cell = row * 4 + col
            shot = page_base + cell
            left = x0 + col * (w + gap_x)
            top_img = y0 + row * (h + gap_y + Inches(0.55))
            art = ROOT / "samples" / "artwork"
            art_files = sorted(art.glob("*.png"))
            pic_path = art_files[min(cell, len(art_files) - 1)]
            slide.shapes.add_picture(str(pic_path), left, top_img, width=w, height=h)
            top_txt = top_img + h + Inches(0.05)
            box = slide.shapes.add_textbox(left, top_txt, w, Inches(0.45))
            tf = box.text_frame
            tf.clear()
            if vo_above:
                p0 = tf.paragraphs[0]
                p0.add_run().text = f"车迷 VO: 台词{shot}"
                p0.runs[0].font.size = Pt(9)
                p1 = tf.add_paragraph()
                r1 = p1.add_run()
                r1.text = f"Shot {shot}:"
                r1.font.size = Pt(10)
                r1.font.bold = True
            else:
                p0 = tf.paragraphs[0]
                p0.add_run().text = f"Shot {shot}:"
                p0.runs[0].font.size = Pt(10)


def _make_two_band_slide(slide, page_base: int):
    """8 画稿 + 8 VO 行 + 8 Shot 行（Mobil 常见分两行文本）。"""
    w, h = Inches(2.0), Inches(1.4)
    gap_x, gap_y = Inches(0.2), Inches(0.25)
    x0, y0 = Inches(0.3), Inches(1.0)
    art = ROOT / "samples" / "artwork"
    art_files = sorted(art.glob("*.png"))
    for row in range(2):
        for col in range(4):
            cell = row * 4 + col
            shot = page_base + cell
            left = x0 + col * (w + gap_x)
            top_img = y0 + row * (h + gap_y + Inches(0.9))
            pic_path = art_files[min(cell, len(art_files) - 1)]
            slide.shapes.add_picture(str(pic_path), left, top_img, width=w, height=h)
            vo_top = top_img + h + Inches(0.04)
            vo_box = slide.shapes.add_textbox(left, vo_top, w, Inches(0.22))
            vo_box.text_frame.text = f"车迷 VO: 台词{shot}"
            shot_top = vo_top + Inches(0.24)
            shot_box = slide.shapes.add_textbox(left, shot_top, w, Inches(0.35))
            shot_box.text_frame.text = f"Shot {shot}:"


def test_two_band_vo_shot_all_filled():
    samples = ROOT / "samples"
    if not (samples / "artwork").exists():
        import subprocess

        subprocess.run([sys.executable, str(samples / "setup_samples.py")], check=True)

    prs = Presentation()
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _make_two_band_slide(slide, page_base=1)
    tpl = samples / "_test_tpl_vo_shot_band.pptx"
    prs.save(str(tpl))

    shots = [Shot(n, f"Shot {n}\n描述镜{n}") for n in range(1, 9)]
    artwork_index, _ = index_artwork_folder(samples / "artwork")
    import tempfile

    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "filled.pptx"
        result = fill_pptx(tpl, shots, artwork_index, out)
        assert result.filled_text_count == 8, result.warnings
        for w in result.warnings:
            assert "未写入" not in w


def test_page2_fills_shot_09_10():
    samples = ROOT / "samples"
    if not (samples / "artwork").exists():
        import subprocess

        subprocess.run([sys.executable, str(samples / "setup_samples.py")], check=True)

    prs = Presentation()
    prs.slides.add_slide(prs.slide_layouts[6])
    slide2 = prs.slides.add_slide(prs.slide_layouts[6])
    _make_storyboard_slide(prs.slides[0], page_base=1)
    _make_storyboard_slide(slide2, page_base=1)  # template copies shot 1-8 labels

    tpl = samples / "_test_tpl_2page.pptx"
    prs.save(str(tpl))

    shots = [
        Shot(n, f"Shot {n}\n描述镜{n}")
        for n in list(range(1, 9)) + list(range(10, 14))
    ]
    artwork_index, _ = index_artwork_folder(samples / "artwork")
    while len(artwork_index) < 16:
        artwork_index[len(artwork_index) + 1] = artwork_index[
            (len(artwork_index) % 10) + 1
        ]

    import tempfile

    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "filled.pptx"
        result = fill_pptx(tpl, shots, artwork_index, out)
        assert result.filled_image_count >= 16
        assert result.filled_text_count >= 16, result.warnings

        prs2 = Presentation(str(out))
        units_p2 = collect_slide_cell_units(prs2.slides[1])
        assert len(units_p2) >= 8
        t0 = units_p2[0].text_shapes[0].text_frame.text
        t1 = units_p2[1].text_shapes[0].text_frame.text
        assert "Shot 09" in t0 or "Shot 9" in t0, t0
        assert "Shot 10" in t1 or "Shot 10" in t1, t1
        assert "Shot 1:" not in t0 and "Shot 2:" not in t1


if __name__ == "__main__":
    test_page2_fills_shot_09_10()
    print("cell_collect tests passed.")
