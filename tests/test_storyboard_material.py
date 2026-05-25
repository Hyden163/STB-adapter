import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.parsers.storyboard_material import resolve_storyboard_material


def test_resolve_standard_layout(tmp_path: Path):
    root = tmp_path / "project"
    (root / "STB pics").mkdir()
    (root / "Shootingboard layout.key").write_bytes(b"k")
    (root / "Shootinglist_v2.txt").write_text("Shot 1\n", encoding="utf-8")
    mat, _ = resolve_storyboard_material(root)
    assert mat.artwork_dir.name == "STB pics"
    assert mat.template_path.suffix == ".key"
    assert mat.description_path.name.startswith("Shootinglist")


def test_prefers_key_over_pptx(tmp_path: Path):
    root = tmp_path / "p"
    (root / "STB pics").mkdir()
    (root / "Shootingboard layout.pptx").write_bytes(b"p")
    (root / "Shootingboard layout.key").write_bytes(b"k")
    (root / "Shootinglist.txt").write_text("x", encoding="utf-8")
    mat, _ = resolve_storyboard_material(root)
    assert mat.template_path.suffix == ".key"
