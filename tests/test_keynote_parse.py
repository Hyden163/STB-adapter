import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import subprocess
from pathlib import Path

from backend.fillers.keynote import (
    _build_scan_applescript,
    _parse_scan_output,
    _text_scan_sufficient,
    _TextRef,
    _ImageRef,
)


def test_parse_scan_output_types_and_lines():
    raw = """1:I:1,100,200,500,400,2
1:I:2,300,200,500,400,0
1:T:1,100,400
1:TG:2:1,50,80
1:S:3,60,90
1:SG:2:2,70,95
1:SGP:1.2:3,10,20
2:G:1:2,50,60"""
    images, texts = _parse_scan_output(raw)
    assert isinstance(images, list)
    assert isinstance(texts, dict)
    assert len(images) == 3
    assert 1 in texts and len(texts[1]) == 5
    assert texts[1][0].kind == "text" and texts[1][0].group_path == ()
    assert texts[1][2].kind == "shape"
    assert texts[1][4].group_path == (1, 2)
    assert images[0].page == 1 and images[0].index == 1
    assert images[0].width == 500 and images[0].height == 400
    assert images[0].stroke_width == 2


def test_scan_applescript_compiles():
    script = _build_scan_applescript(Path("/tmp/template.key"), 2)
    assert "stroke width" not in script
    assert "text item" in script
    proc = subprocess.run(
        ["osacompile", "-o", "/dev/null", "-"],
        input=script,
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert proc.returncode == 0, proc.stderr or proc.stdout


def test_text_scan_sufficient():
    imgs = {1: [_ImageRef(1, 0, i, 0, 0) for i in range(1, 9)]}
    texts = {1: [_TextRef(1, (), i, 0, 0, "shape") for i in range(1, 9)]}
    assert _text_scan_sufficient(texts, imgs)
    assert not _text_scan_sufficient({1: texts[1][:1]}, imgs)


if __name__ == "__main__":
    test_parse_scan_output_types_and_lines()
    test_text_scan_sufficient()
    print("keynote parse tests passed.")
