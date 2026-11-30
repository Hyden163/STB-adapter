"""语法检查要读到 3B 这种镜头，并标出文件里重复的「的」。"""

from pathlib import Path

import correct_descriptions as c


def test_parse_keeps_letter_labels():
    text = "\n".join(
        [
            "1. 富于速度感的字幕有力推出。",
            "3B. 聚焦在M9的的朝阳1 号大道轮胎上。",
            "4B. 聚焦在 D9的的朝阳1 号大道轮胎上。",
            "32_1. 下划线这一条。",
        ]
    )
    labels = [label for label, _ in c.parse_numbered_items(text)]
    assert labels == ["1", "3B", "4B", "32_1"]


def test_obvious_fix_collapses_repeated_de_and_keeps_spacing():
    fixed, reason = c.obvious_fix("中全景，镜头转到侧面聚焦在M9的的朝阳1 号大道轮胎上。")
    assert fixed == "中全景，镜头转到侧面聚焦在M9的朝阳1 号大道轮胎上。"
    assert "的" in reason
    fixed_b, _reason_b = c.obvious_fix("聚焦在 D9的的朝阳1 号大道轮胎上。")
    assert "D9的的" not in fixed_b
    assert "D9的朝阳" in fixed_b
    assert "1 号" in fixed_b


def test_obvious_fix_flags_stray_english_but_not_logo():
    fixed, reason = c.obvious_fix("全景，SU7Ultra 在起跑线上极速冲出ixia 。")
    assert "ixia" not in fixed
    assert "SU7Ultra" in fixed
    assert "ixia" in reason
    assert c.obvious_fix("特写，镜头聚焦在轮胎侧面的logo 上。") is None
    assert c.obvious_fix("1 号大道轮胎和 slogan。") is None


def test_obvious_fix_leaves_a_normal_line():
    assert c.obvious_fix("富于速度感的字幕有力推出，画面从中间上下展开。") is None


def test_model_suggestion_drops_spacing_and_echoed_label():
    echoed = c.accept_model_fix(
        "3B",
        "聚焦在M9的轮胎上。",
        "3B. 聚焦在M9的轮胎上。",
        "标点误用",
    )
    assert echoed is None
    spaced = c.accept_model_fix(
        "2A",
        "小米SU7Ultra 在朝阳中疾驰。",
        "小米SU7 Ultra 在朝阳中疾驰。",
        "标点误用",
    )
    assert spaced is None
    ignored = c.accept_model_fix(
        "1",
        "富于速度感的字幕。",
        "富有速度感的字幕。",
        "无误",
    )
    assert ignored is None


def test_preview_reports_only_sure_errors(tmp_path: Path):
    path = tmp_path / "desc.txt"
    path.write_text(
        "\n".join(
            [
                "1. 富于速度感的字幕有力推出。",
                "3B. 中全景，镜头转到侧面聚焦在M9的的朝阳1 号大道轮胎上。",
                "4B. 中全景，镜头绕到D9 的侧面，聚焦在 D9的的朝阳1 号大道轮胎上。",
                "5. 中近景，慢动作，M9 在山路上过弯，镜头推向M9 的轮胎。",
                "9. 全景，SU7Ultra 在起跑线上极速冲出ixia 。",
                "16. 特写，镜头聚焦在轮胎侧面的logo 上。",
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    result = c.preview_corrections(path)
    assert result["total"] == 6
    assert [row["index"] for row in result["changes"]] == ["3B", "4B", "9"]
    assert "的的" not in result["changes"][0]["corrected"]
    assert "ixia" not in result["changes"][2]["corrected"]


def test_apply_updates_letter_label_and_keeps_neighbors(tmp_path: Path):
    path = tmp_path / "desc.txt"
    path.write_text(
        "3B. 聚焦在M9的的轮胎上。\n4B. 聚焦在 D9的的轮胎上。\n9. 极速冲出。\n",
        encoding="utf-8",
    )
    c.apply_corrections(
        path,
        [{"index": "4B", "text": "聚焦在 D9的轮胎上。"}],
    )
    text = path.read_text(encoding="utf-8")
    assert "3B. 聚焦在M9的的轮胎上。" in text
    assert "4B. 聚焦在 D9的轮胎上。" in text
    assert "9. 极速冲出。" in text
