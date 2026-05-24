from __future__ import annotations

import os
import shutil
import signal
import subprocess
import tempfile
from io import BytesIO
from pathlib import Path


def _escape_applescript_string(s: str) -> str:
    return s.replace("\\", "\\\\").replace('"', '\\"')


def _shape_preview_image(shape, cell_size: tuple[int, int]):
    from PIL import Image

    try:
        blob = shape.image.blob
    except Exception:
        return None
    try:
        im = Image.open(BytesIO(blob)).convert("RGB")
        im.thumbnail(cell_size, Image.Resampling.LANCZOS)
        return im
    except Exception:
        return None


def export_pptx_grid_previews(
    working_path: Path, out_dir: Path
) -> tuple[list[Path], list[str]]:
    """
    从已填充的 PPTX 直接拼预览图（4×2 网格），无需打开 Keynote，通常数秒内完成。
    """
    from PIL import Image, ImageDraw, ImageFont
    from pptx import Presentation

    from backend.parsers.cell_collect import collect_slide_cell_units

    warnings: list[str] = []
    working_path = working_path.resolve()
    out_dir = out_dir.resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    try:
        prs = Presentation(str(working_path))
    except Exception as e:
        return [], [f"无法读取工作文件生成预览: {e}"]

    cell_w, cell_h = 300, 210
    gap = 12
    margin = 16
    cols, rows = 4, 2
    canvas_w = margin * 2 + cols * cell_w + (cols - 1) * gap
    canvas_h = margin * 2 + rows * cell_h + (rows - 1) * gap
    cell_size = (cell_w, cell_h)

    try:
        font = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 14)
    except Exception:
        font = ImageFont.load_default()

    preview_paths: list[Path] = []

    for slide_idx, slide in enumerate(prs.slides):
        canvas = Image.new("RGB", (canvas_w, canvas_h), (245, 245, 245))
        draw = ImageDraw.Draw(canvas)
        units = collect_slide_cell_units(slide)[:8]

        for i, unit in enumerate(units):
            row, col = divmod(i, 4)
            x0 = margin + col * (cell_w + gap)
            y0 = margin + row * (cell_h + gap)
            draw.rectangle(
                [x0, y0, x0 + cell_w, y0 + cell_h],
                outline=(200, 200, 200),
                fill=(255, 255, 255),
            )
            shot_num = slide_idx * 8 + i + 1
            draw.text((x0 + 6, y0 + 4), f"Shot {shot_num}", fill=(80, 80, 80), font=font)

            thumb = _shape_preview_image(unit.picture, cell_size)
            if thumb is not None:
                ox = x0 + (cell_w - thumb.width) // 2
                oy = y0 + 24 + (cell_h - 24 - thumb.height) // 2
                canvas.paste(thumb, (ox, oy))
            else:
                draw.text(
                    (x0 + 8, y0 + cell_h // 2),
                    "(无画稿)",
                    fill=(160, 160, 160),
                    font=font,
                )

        dest = out_dir / f"{slide_idx + 1:02d}.png"
        canvas.save(dest, format="PNG", optimize=True)
        preview_paths.append(dest)

    if not preview_paths:
        warnings.append("PPTX 预览图生成为空")
    return preview_paths, warnings


def _run_osascript_timed(script: str, timeout: int) -> subprocess.CompletedProcess:
    """执行 AppleScript；超时后终止进程组，避免 Keynote 弹窗导致永久挂起。"""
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
            try:
                proc.communicate(timeout=5)
            except subprocess.TimeoutExpired:
                try:
                    os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
                except ProcessLookupError:
                    proc.kill()
            raise
    finally:
        Path(path).unlink(missing_ok=True)


def export_keynote_slide_previews(
    working_path: Path, out_dir: Path, timeout: int = 45
) -> tuple[list[Path], list[str]]:
    """Keynote 导出预览（慢且易卡住，仅作回退）。"""
    warnings: list[str] = []
    working_path = working_path.resolve()
    out_dir = out_dir.resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    if not working_path.exists():
        return [], [f"工作文件不存在: {working_path}"]

    export_tmp = out_dir / "_keynote_export"
    if export_tmp.exists():
        shutil.rmtree(export_tmp)
    export_tmp.mkdir(parents=True)

    work = _escape_applescript_string(str(working_path))
    export_folder = _escape_applescript_string(str(export_tmp))

    script = f'''
    tell application "Keynote"
        set docRef to open POSIX file "{work}"
        delay 0.3
        tell docRef
            export to POSIX file "{export_folder}" as slide images
        end tell
        close docRef saving no
    end tell
    '''

    try:
        result = _run_osascript_timed(script, timeout=timeout)
        if result.returncode != 0:
            err = (result.stderr or result.stdout or "未知错误").strip()
            warnings.append(f"Keynote 预览图导出失败: {err}")
            warnings.append("请确认已安装 Keynote 并授予自动化权限")
            return [], warnings
    except subprocess.TimeoutExpired:
        warnings.append(f"Keynote 预览图导出超时（{timeout}s）")
        return [], warnings
    except FileNotFoundError:
        warnings.append("osascript 不可用，预览导出需要 macOS")
        return [], warnings

    exported = sorted(export_tmp.glob("*.png"), key=lambda p: p.name.lower())
    if not exported:
        exported = sorted(export_tmp.rglob("*.png"))

    if not exported:
        warnings.append("Keynote 未生成预览 PNG，请检查模版页数")
        shutil.rmtree(export_tmp, ignore_errors=True)
        return [], warnings

    for stale in out_dir.glob("*.png"):
        try:
            stale.unlink()
        except OSError:
            pass

    preview_paths: list[Path] = []
    for i, src in enumerate(exported, start=1):
        dest = out_dir / f"{i:02d}.png"
        shutil.copy2(src, dest)
        preview_paths.append(dest)

    shutil.rmtree(export_tmp, ignore_errors=True)
    return preview_paths, warnings


def export_slide_previews(working_path: Path, out_dir: Path) -> tuple[list[Path], list[str]]:
    """
    生成每页 PNG 预览。
    .key 工作文件用 Keynote 导出幻灯片图；.pptx 用快速拼图。
    """
    working_path = working_path.resolve()
    suffix = working_path.suffix.lower()

    if suffix == ".key":
        keynote_paths, keynote_warnings = export_keynote_slide_previews(
            working_path, out_dir, timeout=90
        )
        if keynote_paths:
            return keynote_paths, keynote_warnings
        return [], keynote_warnings

    if suffix == ".pptx":
        paths, warnings = export_pptx_grid_previews(working_path, out_dir)
        if paths:
            return paths, warnings
        keynote_paths, keynote_warnings = export_keynote_slide_previews(
            working_path, out_dir, timeout=45
        )
        if keynote_paths:
            return keynote_paths, keynote_warnings
        return [], warnings + keynote_warnings

    keynote_paths, keynote_warnings = export_keynote_slide_previews(
        working_path, out_dir, timeout=45
    )
    return keynote_paths, keynote_warnings
