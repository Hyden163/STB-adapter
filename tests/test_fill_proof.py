import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE

from backend.fillers.pptx import fill_pptx
from backend.models import Shot
from backend.parsers.artwork import index_artwork_folder


def test_pptx_fill_changes_content():
    samples = ROOT / "samples"
    tpl = samples / "template.pptx"
    if not tpl.exists():
        import subprocess

        subprocess.run([sys.executable, str(samples / "setup_samples.py")], check=True)

    shots = [
        Shot(1, "测试描述第一镜"),
        Shot(2, "测试描述第二镜"),
    ]
    artwork_index, _ = index_artwork_folder(samples / "artwork")

    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "filled.pptx"
        result = fill_pptx(tpl, shots, artwork_index, out)
        assert result.filled_image_count >= 2, result.warnings
        assert result.filled_text_count >= 1, result.warnings

        prs = Presentation(str(out))
        slide = prs.slides[0]
        texts = []
        for shape in slide.shapes:
            if shape.has_text_frame and shape.text_frame.text.strip():
                texts.append(shape.text_frame.text)
        assert any("测试描述第一镜" in t for t in texts), texts


if __name__ == "__main__":
    test_pptx_fill_changes_content()
    print("fill_proof test passed.")
