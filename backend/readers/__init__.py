from pathlib import Path

from backend.models import Shot
from backend.parsers.description import parse_description_text

from .txt import read_txt
from .docx import read_docx
from .pages import read_pages


def load_description(path: Path) -> tuple[list[Shot], list[str]]:
    suffix = path.suffix.lower()
    warnings: list[str] = []

    if suffix == ".txt":
        text, w = read_txt(path)
        warnings.extend(w)
    elif suffix == ".docx":
        text, w = read_docx(path)
        warnings.extend(w)
    elif suffix == ".pages":
        text, w = read_pages(path)
        warnings.extend(w)
    else:
        return [], [f"不支持的描述文件格式: {suffix}"]

    shots, parse_warnings = parse_description_text(text)
    warnings.extend(parse_warnings)
    return shots, warnings
