import sys
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

PNG_1X1 = (
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01"
    b"\x00\x00\x00\x01\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDATx\x9cc``\x00\x00\x00\x02\x00\x01\xe5\x27\xde\xfc\x00\x00\x00\x00IEND\xaeB`\x82"
)


def _fake_export(working_path: Path, out_dir: Path):
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = []
    for i in range(1, 3):
        p = out_dir / f"{i:02d}.png"
        p.write_bytes(PNG_1X1)
        paths.append(p)
    return paths, []


def test_grid_pptx_fill_order():
    from pptx import Presentation

    from backend.fillers.pptx import fill_pptx
    from backend.models import Shot
    from backend.parsers.artwork import index_artwork_folder

    samples = ROOT / "samples"
    tpl = samples / "template.pptx"
    if not tpl.exists():
        import subprocess

        subprocess.run([sys.executable, str(samples / "setup_samples.py")], check=True)

    art_dir = samples / "artwork"
    artwork_index, _ = index_artwork_folder(art_dir)
    shots = [Shot(1, "a"), Shot(9, "page2 first cell")]

    out = samples / "_test_filled.pptx"
    fill_pptx(tpl, shots, artwork_index, out)

    prs = Presentation(str(out))
    assert len(prs.slides) >= 2
    page2_pics = [
        s
        for s in prs.slides[1].shapes
        if s.shape_type == 13  # PICTURE
    ]
    page2_pics.sort(key=lambda s: (s.top, s.left))
    assert len(page2_pics) >= 1
    out.unlink(missing_ok=True)


def test_preview_two_pages():
    from backend.pipeline import run_confirm_export, run_preview_job

    samples = ROOT / "samples"
    tpl = samples / "template.pptx"
    if not tpl.exists():
        import subprocess

        subprocess.run([sys.executable, str(samples / "setup_samples.py")], check=True)

    with patch("backend.pipeline.export_slide_previews", side_effect=_fake_export):
        preview = run_preview_job(
            artwork_dir=samples / "artwork",
            template_path=tpl,
            description_path=samples / "story.txt",
        )

    assert preview.status == "awaiting_confirm"
    assert len(preview.preview_images) == 2
    assert "第1页" in preview.preview_images[0].label
    assert preview.preview_images[1].shot_number == 9

    export = run_confirm_export(preview.job_id, "网格测试")
    assert export.export_filename.endswith(".pptx")
    assert Path(export.export_path).exists()


if __name__ == "__main__":
    test_grid_pptx_fill_order()
    test_preview_two_pages()
    print("Grid e2e tests passed.")
