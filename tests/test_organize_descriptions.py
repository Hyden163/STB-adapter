"""镜头号 32 / 32A / 32_1 的描述读写。"""

from pathlib import Path

import pytest

import organize_descriptions as org
from parse_descriptions import parse_numbered_descriptions

TEMPLATE = Path(
    "/Users/Hyden/Working Space/2026 Production/TVC Production Portfolio/"
    "4.Shootingboard/提取分镜描述.rtf"
)


def test_canonical_labels():
    assert org.canonical_label("32") == "32"
    assert org.canonical_label("32a") == "32A"
    assert org.canonical_label(" 32_01 ") == "32_1"
    with pytest.raises(ValueError):
        org.canonical_label("32-1")
    with pytest.raises(ValueError):
        org.canonical_label("32AB")


def test_parse_accepts_letter_and_underscore():
    text = "32. 原句\n32A. 字母镜\n32_1. 下划线镜\n33. 下一镜\n"
    items = parse_numbered_descriptions(text)
    assert items == [
        ("32", "原句"),
        ("32A", "字母镜"),
        ("32_1", "下划线镜"),
        ("33", "下一镜"),
    ]


def test_update_existing_and_insert_neighbors(tmp_path: Path):
    path = tmp_path / "描述.txt"
    path.write_text("32. 原来的三十二\n33. 三十三\n", encoding="utf-8")

    updated = org.update_description(path, "32", "改过的三十二")
    assert updated["action"] == "updated"
    assert updated["label"] == "32"

    added_letter = org.update_description(path, "32a", "字母新镜")
    assert added_letter["action"] == "added"
    assert added_letter["label"] == "32A"

    added_sub = org.update_description(path, "32_1", "下划线新镜")
    assert added_sub["action"] == "added"

    text = path.read_text(encoding="utf-8")
    assert text == (
        "32. 改过的三十二\n"
        "32A. 字母新镜\n"
        "32_1. 下划线新镜\n"
        "33. 三十三\n"
    )
    found = org.lookup_description(path, "32_1")
    assert found["found"] is True
    assert found["text"] == "下划线新镜"


def test_grammar_rewrite_keeps_special_labels(tmp_path: Path):
    path = tmp_path / "描述.txt"
    path.write_text("1. 一\n32A. 保留我\n32_1. 也保留\n", encoding="utf-8")
    org.write_updates(path, [("1", "一改")])
    text = path.read_text(encoding="utf-8")
    assert "1. 一改" in text
    assert "32A. 保留我" in text
    assert "32_1. 也保留" in text


def test_rtf_roundtrip(tmp_path: Path):
    path = tmp_path / "描述.rtf"
    path.write_text("{\\rtf1\\ansi 1. 占位\\par}", encoding="utf-8")
    # 先写成正规 RTF，再更新一条
    org.write_items(path, [("1", "第一镜"), ("2", "第二镜")])
    org.update_description(path, "2", "第二镜改过")
    items = org.read_items(path)
    assert ("1", "第一镜") in items
    assert ("2", "第二镜改过") in items


def test_template_file_uses_numbered_lines():
    if not TEMPLATE.is_file():
        pytest.skip("这台电脑上没有拍摄板模板")
    items = dict(org.read_items(TEMPLATE))
    assert "32" in items
    assert items["32"]
    assert "1" in items
