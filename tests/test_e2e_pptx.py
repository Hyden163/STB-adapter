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
    for i in range(1, 4):
        p = out_dir / f"{i:02d}.png"
        p.write_bytes(PNG_1X1)
        paths.append(p)
    return paths, []


def test_legacy_pipeline_wrapper():
    """run_pipeline 兼容包装：preview + 自动 confirm。"""
    from backend.pipeline import run_pipeline

    samples = ROOT / "samples"
    tpl = samples / "template.pptx"
    if not tpl.exists():
        import subprocess

        subprocess.run([sys.executable, str(samples / "setup_samples.py")], check=True)

    with patch("backend.pipeline.export_slide_previews", side_effect=_fake_export):
        result = run_pipeline(
            artwork_dir=samples / "artwork",
            template_path=tpl,
            description_path=samples / "story.txt",
        )

    assert result.shot_count >= 3
    assert result.filled_template
    assert Path(result.output_dir / result.filled_template).exists()


if __name__ == "__main__":
    test_legacy_pipeline_wrapper()
    print("Legacy pipeline test passed.")
