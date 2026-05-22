import subprocess
import tempfile
from pathlib import Path


def read_pages(path: Path) -> tuple[str, list[str]]:
    """通过 AppleScript 从 Pages 文档导出纯文本。"""
    warnings: list[str] = []
    path = path.resolve()
    if not path.exists():
        return "", [f"Pages 文件不存在: {path}"]

    with tempfile.NamedTemporaryFile(suffix=".txt", delete=False) as tmp:
        out_path = Path(tmp.name)

    posix_path = str(path)
    out_posix = str(out_path)

    script = f'''
    set docPath to POSIX file "{posix_path}"
    set outPath to POSIX file "{out_posix}"
    tell application "Pages"
        activate
        set docRef to open docPath
        delay 1
        export docRef to outPath as unformatted text
        close docRef saving no
    end tell
    '''

    try:
        subprocess.run(
            ["osascript", "-e", script],
            check=True,
            capture_output=True,
            text=True,
            timeout=120,
        )
        text = out_path.read_text(encoding="utf-8", errors="replace")
        out_path.unlink(missing_ok=True)
        if not text.strip():
            warnings.append("Pages 导出文本为空")
        return text, warnings
    except subprocess.CalledProcessError as e:
        out_path.unlink(missing_ok=True)
        err = (e.stderr or e.stdout or str(e)).strip()
        warnings.append(f"Pages 读取失败: {err}")
        warnings.append("提示: 请授予 Pages 自动化权限，或先将描述导出为 .txt")
        return "", warnings
    except FileNotFoundError:
        warnings.append("未找到 osascript，Pages 导出仅在 macOS 上可用")
        return "", warnings
