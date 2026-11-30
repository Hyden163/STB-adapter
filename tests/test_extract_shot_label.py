"""提取描述时，镜头号 2A、32_1 保持原样，不拆成「2. A」。"""

import subprocess
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "extract_keynote_descriptions.applescript"


def parse_shot(text: str) -> str:
    proc = subprocess.run(
        ["osascript", str(SCRIPT), "--parse", text],
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0, proc.stderr
    return proc.stdout.strip("\n")


def test_letter_suffix_stays_with_number():
    assert parse_shot("Shot 2A: 大全景。") == "2A\t大全景。"
    assert parse_shot("Shot 3B：中景。") == "3B\t中景。"


def test_spaced_letter_is_still_one_label():
    assert parse_shot("Shot 2 A: 大全景。") == "2A\t大全景。"


def test_plain_number_and_underscore():
    assert parse_shot("Shot 8: 中近景。") == "8\t中近景。"
    assert parse_shot("Shot 32_1: 下划线镜。") == "32_1\t下划线镜。"


def test_missing_shot():
    assert parse_shot("这里没有镜头号") == "MISSING"
