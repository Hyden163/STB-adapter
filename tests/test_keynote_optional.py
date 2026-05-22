"""Keynote 端到端测试（仅在本机已安装 Keynote 且提供 .key 模版时运行）。"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

KEY_TEMPLATE = ROOT / "samples" / "template.key"


def test_keynote_if_available():
    if not KEY_TEMPLATE.exists():
        print("跳过 Keynote E2E: 未找到 samples/template.key")
        return
    from backend.pipeline import run_pipeline

    result = run_pipeline(
        artwork_dir=ROOT / "samples" / "artwork",
        template_path=KEY_TEMPLATE,
        description_path=ROOT / "samples" / "story.txt",
    )
    assert result.shot_count == 3
    print(f"Keynote job warnings: {result.warnings}")


if __name__ == "__main__":
    if os.uname().sysname != "Darwin":
        print("跳过: 非 macOS")
    else:
        test_keynote_if_available()
