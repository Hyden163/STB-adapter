from pathlib import Path


def read_txt(path: Path) -> tuple[str, list[str]]:
    warnings: list[str] = []
    for encoding in ("utf-8", "utf-8-sig", "gbk", "gb18030"):
        try:
            text = path.read_text(encoding=encoding)
            return text, warnings
        except UnicodeDecodeError:
            continue
    warnings.append("文本编码识别失败，按 utf-8 替换错误字符读取")
    return path.read_text(encoding="utf-8", errors="replace"), warnings
