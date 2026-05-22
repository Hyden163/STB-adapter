import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.parsers.description import parse_description_text
from backend.parsers.artwork import index_artwork_folder, list_artwork_ordered
from backend.readers import load_description


def test_parse_story_txt():
    text = Path(ROOT / "samples" / "story.txt").read_text(encoding="utf-8")
    shots, warnings = parse_description_text(text)
    assert len(shots) == 3
    assert shots[0].shot_number == 1
    assert "城市夜景" in shots[0].text
    assert shots[2].shot_number == 3


def test_artwork_sequential_order():
    with tempfile.TemporaryDirectory() as tmp:
        d = Path(tmp)
        (d / "10.png").write_bytes(b"x")
        (d / "2.png").write_bytes(b"x")
        (d / "1.png").write_bytes(b"x")
        ordered, _ = list_artwork_ordered(d)
        assert [p.name for p in ordered] == ["1.png", "2.png", "10.png"]
        index, _ = index_artwork_folder(d)
        assert index[1].name == "1.png"
        assert index[2].name == "2.png"
        assert index[3].name == "10.png"


def test_artwork_samples():
    art_dir = ROOT / "samples" / "artwork"
    if not art_dir.exists():
        return
    index, _ = index_artwork_folder(art_dir)
    assert 1 in index
    assert len(index) >= 3


def test_load_description_file():
    path = ROOT / "samples" / "story.txt"
    shots, _ = load_description(path)
    assert len(shots) >= 3


if __name__ == "__main__":
    test_parse_story_txt()
    test_artwork_sequential_order()
    test_artwork_samples()
    test_load_description_file()
    print("All parser tests passed.")
