from pathlib import Path

from docx import Document


def read_docx(path: Path) -> tuple[str, list[str]]:
    warnings: list[str] = []
    doc = Document(str(path))
    paragraphs = [p.text for p in doc.paragraphs if p.text.strip()]
    if not paragraphs:
        warnings.append("DOCX 中未找到段落文字")
    return "\n".join(paragraphs), warnings
