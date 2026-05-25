"""folder_picker 默认路径校验与脚本生成（不弹 GUI）。"""
from pathlib import Path

from backend.folder_picker import (
    _build_choose_folder_script,
    _validated_default_dir,
    pick_folder_mac,
)


def test_validated_default_dir_missing():
    assert _validated_default_dir("") is None
    assert _validated_default_dir("/no/such/dir/xyz") is None


def test_validated_default_dir_existing(tmp_path: Path):
    assert _validated_default_dir(str(tmp_path)) == str(tmp_path.resolve())


def test_build_script_without_default():
    script = _build_choose_folder_script("选素材", None)
    assert "choose folder" in script
    assert "default location" not in script


def test_build_script_with_default(tmp_path: Path):
    script = _build_choose_folder_script("选素材", str(tmp_path.resolve()))
    assert "default location" in script
    assert str(tmp_path.resolve()) in script


def test_pick_folder_mac_non_darwin(monkeypatch):
    monkeypatch.setattr("backend.folder_picker.platform.system", lambda: "Linux")
    path, cancelled, warnings = pick_folder_mac()
    assert path is None
    assert cancelled is False
    assert warnings
