from __future__ import annotations

import re
import subprocess
import tempfile
from pathlib import Path

from backend.fillers.keynote import _escape_applescript_string
from backend.models import FillResult
from backend.parsers.summary_layout import (
    DEFAULT_SLIDE_H,
    DEFAULT_SLIDE_W,
    SummaryCell,
)


def _run_osascript(script: str, timeout: int = 300) -> subprocess.CompletedProcess:
    import os
    import signal

    fd, path = tempfile.mkstemp(suffix=".applescript", text=True)
    try:
        with open(fd, "w", encoding="utf-8") as f:
            f.write(script)
        proc = subprocess.Popen(
            ["osascript", path],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            start_new_session=True,
        )
        try:
            stdout, stderr = proc.communicate(timeout=timeout)
            return subprocess.CompletedProcess(
                args=["osascript", path],
                returncode=proc.returncode,
                stdout=stdout,
                stderr=stderr,
            )
        except subprocess.TimeoutExpired:
            try:
                os.killpg(os.getpgid(proc.pid), signal.SIGTERM)
            except ProcessLookupError:
                proc.kill()
            proc.kill()
            raise
    finally:
        Path(path).unlink(missing_ok=True)


def _parse_size_return(raw: str) -> tuple[float, float] | None:
    raw = (raw or "").strip()
    if not raw:
        return None
    parts = re.split(r"[,，\s]+", raw)
    if len(parts) < 2:
        return None
    try:
        w, h = float(parts[0]), float(parts[1])
    except ValueError:
        return None
    if w <= 0 or h <= 0:
        return None
    return w, h


def query_keynote_slide_count(working_path: Path, timeout: int = 60) -> int | None:
    """读取 Keynote 文档当前幻灯片总数。"""
    if not working_path.is_file():
        return None
    work = _escape_applescript_string(str(working_path.resolve()))
    script = f'''
tell application "Keynote"
    set docRef to open POSIX file "{work}"
    delay 0.2
    tell docRef
        set slideCount to count of slides
    end tell
    close docRef saving no
    return slideCount as text
end tell
'''
    try:
        result = _run_osascript(script, timeout=timeout)
        if result.returncode != 0:
            return None
        raw = (result.stdout or "").strip()
        return int(raw) if raw.isdigit() else None
    except (subprocess.TimeoutExpired, ValueError):
        return None


def query_keynote_document_size(working_path: Path, timeout: int = 60) -> tuple[float, float] | None:
    """读取 Keynote 文档画布宽高（与模版扫描坐标系一致）。"""
    if not working_path.is_file():
        return None
    work = _escape_applescript_string(str(working_path.resolve()))
    script = f'''
tell application "Keynote"
    set docRef to open POSIX file "{work}"
    delay 0.3
    tell docRef
        set slideW to width
        set slideH to height
    end tell
    close docRef saving no
    return (slideW as text) & "," & (slideH as text)
end tell
'''
    try:
        result = _run_osascript(script, timeout=timeout)
        if result.returncode != 0:
            return None
        return _parse_size_return(result.stdout or "")
    except subprocess.TimeoutExpired:
        return None


_CLEAR_SLIDE_HANDLER = """
    on clearAllOnSlide(sl)
        tell sl
            try
                repeat with g in groups
                    delete g
                end repeat
            end try
            try
                repeat with im in images
                    delete im
                end repeat
            end try
            try
                repeat with t in text items
                    delete t
                end repeat
            end try
            try
                repeat with s in shapes
                    delete s
                end repeat
            end try
            try
                repeat with m in movies
                    delete m
                end repeat
            end try
        end tell
    end clearAllOnSlide
"""


def _cell_applescript_lines(cell: SummaryCell) -> list[str]:
    """镜号已烘焙进画稿 PNG，仅插入图片（避免 Keynote text item 的 content/object text 错误）。"""
    img = _escape_applescript_string(str(cell.image_path.resolve()))
    ix, iy = int(cell.image_x), int(cell.image_y)
    iw, ih = int(cell.image_w), int(cell.image_h)
    tag = f"shot{cell.shot_number:04d}"
    return [
        f'            set artFile{tag} to POSIX file "{img}" as alias',
        "            make new image with properties "
        f"{{file:artFile{tag}, position:{{{ix}, {iy}}}, width:{iw}, height:{ih}}}",
    ]


def fill_keynote_summary_slides(
    working_path: Path,
    pages: list[list[SummaryCell]],
    *,
    storyboard_slide_count: int,
    existing_summary_slides: int = 0,
) -> FillResult:
    """在末尾替换归总页：先删去 base 之后的全部幻灯片，再追加新归总页。"""
    warnings: list[str] = []
    del existing_summary_slides  # 由 pipeline 在调用前校正 storyboard_slide_count
    if not pages:
        return FillResult(warnings=["归总页布局为空"], filled_image_count=0)

    missing = [
        c.shot_number
        for page in pages
        for c in page
        if not c.image_path.is_file()
    ]
    if missing:
        warnings.append(
            f"画稿文件缺失: shot {', '.join(f'{n:02d}' for n in missing[:8])}"
            + ("…" if len(missing) > 8 else "")
        )

    work = _escape_applescript_string(str(working_path.resolve()))
    base = max(1, int(storyboard_slide_count))
    filled = sum(len(p) for p in pages)

    lines = [
        _CLEAR_SLIDE_HANDLER,
        'tell application "Keynote"',
        f'    set docRef to open POSIX file "{work}"',
        "    delay 0.5",
        "    tell docRef",
        "        set startCount to count of slides",
        f"        set baseCount to {base}",
        "        if startCount > baseCount then",
        "            repeat with i from startCount to (baseCount + 1) by -1",
        "                set sList to slides",
        "                delete item i of sList",
        "                delay 0.05",
        "            end repeat",
        "        end if",
        "        set afterTrimCount to count of slides",
        "        if afterTrimCount > baseCount then",
        '            error "未能删净归总页，请关闭 Keynote 后重试"',
        "        end if",
    ]

    for page_cells in pages:
        lines.extend(
            [
                "        make new slide at end of slides",
                "        set allSlides to slides",
                "        set sumIdx to count of allSlides",
                "        set sumSlide to item sumIdx of allSlides",
                "        tell sumSlide",
                "            my clearAllOnSlide(it)",
            ]
        )
        for cell in page_cells:
            lines.extend(_cell_applescript_lines(cell))
        lines.append("        end tell")

    lines.extend(
        [
            "        set finalCount to count of slides",
            f'        save docRef in POSIX file "{work}"',
            "        close docRef saving no",
            "    end tell",
            "    return (startCount as text) & \",\" & (afterTrimCount as text) & \",\" & (finalCount as text)",
        "end tell",
        ]
    )

    expected_final = base + len(pages)

    try:
        result = _run_osascript("\n".join(lines), timeout=300)
        if result.returncode != 0:
            err = (result.stderr or result.stdout or "未知错误").strip()
            warnings.append(f"Keynote 归总页生成失败: {err}")
            return FillResult(warnings=warnings, filled_image_count=0)
        if not working_path.exists():
            warnings.append("Keynote 脚本已执行但未找到工作文件")
            return FillResult(warnings=warnings, filled_image_count=0)
        counts: list[int] = []
        for part in re.split(r"[,，\s]+", (result.stdout or "").strip()):
            if part.isdigit():
                counts.append(int(part))
        final_count = counts[-1] if counts else None
        if len(counts) >= 2 and counts[1] > base:
            warnings.append(
                f"归总页清理：文档原 {counts[0]} 页，清理后 {counts[1]} 页（分镜截止 {base}）"
            )
        if final_count is not None and final_count != expected_final:
            warnings.append(
                f"Keynote 页数异常：期望 {expected_final} 页（分镜 {base} + 归总 {len(pages)}），"
                f"实际 {final_count} 页。请先重新「分镜预览」锁定分镜页数，"
                "或在 Keynote 中手动删除分镜段之后的全部页面后再生成归总"
            )
    except subprocess.TimeoutExpired:
        warnings.append("Keynote 归总页生成超时")
        return FillResult(warnings=warnings, filled_image_count=0)

    warnings.append(
        f"已替换归总页：保留前 {base} 页分镜，追加 {len(pages)} 页归总画稿（共 {filled} 格）。"
    )
    return FillResult(
        warnings=warnings,
        filled_image_count=filled,
        filled_text_count=len(pages),
    )
