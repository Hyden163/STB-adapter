import sys
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.fillers import keynote_summary as ks
from backend.parsers.summary_layout import SummaryCell


def _build_script() -> str:
    cell = SummaryCell(
        shot_number=1,
        image_path=Path("/tmp/art 01.png"),
        label="Shot 01",
        image_x=48,
        image_y=100,
        image_w=400,
        image_h=225,
        label_x=48,
        label_y=48,
        label_w=120,
        label_h=28,
    )
    captured: list[str] = []

    def fake_run(script: str, timeout: int = 300):
        captured.append(script)
        class R:
            returncode = 0

        return R()

    with patch.object(ks, "_run_osascript", fake_run):
        ks.fill_keynote_summary_slides(
            Path("/tmp/working.key"),
            [[cell]],
            storyboard_slide_count=2,
        )
    return captured[0]


def test_script_avoids_invalid_applescript_syntax():
    script = _build_script()
    assert "delete group 1" not in script
    assert "delete slide i" not in script
    assert "repeat with g in groups" in script
    assert "delete item i of sList" in script
    assert "set startCount to count of slides" in script
    assert "afterTrimCount > baseCount" in script
    assert "set name of sumSlide" not in script
    assert "set sumSlide to item sumIdx of allSlides" in script
    assert "make new image with properties" in script
    assert "make new text item" not in script
    assert "set content of lbl" not in script
    assert "set object text to" not in script
    assert "set file name of artImg" not in script
