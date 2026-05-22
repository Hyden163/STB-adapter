import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.parsers.shot_text import format_shot_label


def test_page2_numbers():
    tpl = "Shot 01\n描述"
    assert format_shot_label(9, tpl) == "Shot 09"
    assert format_shot_label(10, tpl) == "Shot 10"


if __name__ == "__main__":
    test_page2_numbers()
    print("shot_label tests passed.")
