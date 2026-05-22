import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pptx import Presentation
from pptx.util import Inches

from backend.fillers.pptx import _collect_cell_pairs
from backend.parsers.shape_walk import iter_all_shapes
from backend.parsers.shape_sort import sort_shapes_grid
from backend.parsers.text_pairing import pair_texts_for_pictures


def test_all_eight_texts_filled_on_sample():
    tpl = ROOT / "samples" / "template.pptx"
    if not tpl.exists():
        import subprocess

        subprocess.run([sys.executable, str(ROOT / "samples" / "setup_samples.py")], check=True)

    from backend.fillers.pptx import fill_pptx
    from backend.models import Shot
    from backend.parsers.artwork import index_artwork_folder
    import tempfile

    shots = [Shot(i, f"描述镜头{i}") for i in range(1, 9)]
    artwork_index, _ = index_artwork_folder(ROOT / "samples" / "artwork")
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "filled.pptx"
        result = fill_pptx(tpl, shots, artwork_index, out)
        assert result.filled_text_count >= 8, (result.filled_text_count, result.warnings)

        prs = Presentation(str(out))
        found = 0
        for slide in prs.slides:
            for _, text_shape in _collect_cell_pairs(slide):
                if text_shape and "描述镜头" in text_shape.text_frame.text:
                    found += 1
        assert found >= 8, found


def test_pair_when_text_not_strictly_below():
    """描述框不在图片正下方（如夹在上下两排之间）时仍能配满 8 格。"""
    w, h = Inches(1.5), Inches(1.0)

    class Box:
        def __init__(self, left, top, width, height):
            self.left, self.top, self.width, self.height = left, top, width, height
            self.has_text_frame = True

    pics = []
    texts = []
    for col in range(4):
        left = Inches(0.3 + col * 1.7)
        pics.append(Box(left, Inches(0.5), w, h))
        pics.append(Box(left, Inches(3.0), w, h))
        texts.append(Box(left, Inches(1.7), w, Inches(0.3)))
        texts.append(Box(left, Inches(4.2), w, Inches(0.3)))
    paired = pair_texts_for_pictures(pics, texts)
    assert len(paired) == 8
    assert all(t is not None for t in paired)


if __name__ == "__main__":
    test_all_eight_texts_filled_on_sample()
    test_pair_when_text_not_strictly_below()
    print("text_pairing tests passed.")
