import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.pipeline import resolve_export_directory


def test_resolve_export_directory_creates_dir():
    with tempfile.TemporaryDirectory() as tmp:
        nested = Path(tmp) / "out" / "nested"
        path, warnings = resolve_export_directory(str(nested))
        assert path == nested.resolve()
        assert path.is_dir()
        assert not warnings


def test_resolve_export_directory_rejects_empty():
    path, warnings = resolve_export_directory("  ")
    assert path is None
    assert warnings


if __name__ == "__main__":
    test_resolve_export_directory_creates_dir()
    test_resolve_export_directory_rejects_empty()
    print("export_dir tests passed.")
