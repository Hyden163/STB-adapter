import sys
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

# 最小 1x1 PNG
PNG_1X1 = (
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01"
    b"\x00\x00\x00\x01\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDATx\x9cc``\x00\x00\x00\x02\x00\x01\xe5\x27\xde\xfc\x00\x00\x00\x00IEND\xaeB`\x82"
)


def _fake_export_previews(working_path: Path, out_dir: Path):
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = []
    for i in range(1, 4):
        p = out_dir / f"{i:02d}.png"
        p.write_bytes(PNG_1X1)
        paths.append(p)
    return paths, []


def test_preview_then_confirm_pptx():
    from backend.pipeline import run_confirm_export, run_preview_job

    samples = ROOT / "samples"
    art = samples / "artwork"
    tpl = samples / "template.pptx"
    desc = samples / "story.txt"

    if not tpl.exists():
        import subprocess

        subprocess.run([sys.executable, str(samples / "setup_samples.py")], check=True)

    with patch(
        "backend.pipeline.export_slide_previews",
        side_effect=_fake_export_previews,
    ):
        preview = run_preview_job(
            artwork_dir=art,
            template_path=tpl,
            description_path=desc,
        )

    assert preview.status == "awaiting_confirm"
    assert preview.filled_image_count > 0
    assert len(preview.preview_images) >= 1
    assert (preview.output_dir / "working.pptx").exists()

    export = run_confirm_export(preview.job_id, "测试分镜")
    assert export.export_filename.endswith(".pptx")
    assert "_20" in export.export_filename  # 含时间戳
    assert Path(export.export_path).exists()

    # 不应存在最终文件直到 confirm
    assert "测试分镜" in export.export_filename or "测试" in export.export_filename


def test_sanitize_filename():
    from backend.pipeline import sanitize_output_basename

    assert sanitize_output_basename("") == "分镜"
    assert sanitize_output_basename("项目/A") == "项目_A"
    assert "/" not in sanitize_output_basename('a/b:c')


if __name__ == "__main__":
    test_sanitize_filename()
    test_preview_then_confirm_pptx()
    print("Two-phase E2E tests passed.")
