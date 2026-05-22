from __future__ import annotations

import re
import shutil
import uuid
from datetime import datetime
from pathlib import Path

from backend.export.html_export import export_storyboard_html
from backend.export.slide_preview import export_slide_previews
from backend.style import fetch_theme_css
from backend.fillers import fill_template
from backend.job_store import delete_job, job_dir, load_job_meta, save_job_meta
from backend.models import (
    ExportResult,
    JobMeta,
    PreviewImage,
    PreviewResult,
    Shot,
    StoryboardHeader,
)
from backend.parsers.artwork import list_artwork_ordered
from backend.parsers.blank_artwork import get_blank_artwork
from backend.parsers.grid_layout import page_preview_label, required_pages
from backend.parsers.shot_text import compute_template_slot_count, normalize_shots
from backend.readers import load_description

try:
    from pptx import Presentation
except ImportError:
    Presentation = None

PROJECT_ROOT = Path(__file__).resolve().parent.parent
OUTPUT_ROOT = PROJECT_ROOT / "output"

INVALID_FILENAME_CHARS = re.compile(r'[/\\:*?"<>|]')


def sanitize_output_basename(name: str) -> str:
    name = (name or "").strip()
    if not name:
        name = "分镜"
    name = INVALID_FILENAME_CHARS.sub("_", name)
    return name[:80] or "分镜"


def resolve_export_directory(path_str: str) -> tuple[Path | None, list[str]]:
    """解析用户选择的导出文件夹（可自动创建）。"""
    warnings: list[str] = []
    raw = (path_str or "").strip()
    if not raw:
        return None, ["请填写导出文件夹路径"]

    dest = Path(raw).expanduser()
    try:
        dest = dest.resolve()
    except OSError as e:
        return None, [f"输出文件夹路径无效: {e}"]

    try:
        dest.mkdir(parents=True, exist_ok=True)
    except OSError as e:
        return None, [f"无法创建输出文件夹: {e}"]

    if not dest.is_dir():
        return None, ["输出路径不是文件夹"]
    return dest, warnings


def _template_slide_count(template_path: Path) -> int | None:
    if template_path.suffix.lower() == ".pptx" and Presentation is not None:
        try:
            return len(Presentation(str(template_path)).slides)
        except Exception:
            return None
    return None


def _build_artwork_index_with_blanks(
    ordered_art: list[Path],
    total_slots: int,
    cache_dir: Path,
) -> tuple[dict[int, Path], Path, int]:
    """返回 (完整索引含黑色占位, blank路径, 真实画稿张数)。"""
    blank_path = get_blank_artwork(cache_dir)
    index: dict[int, Path] = {i + 1: path for i, path in enumerate(ordered_art)}
    for n in range(1, total_slots + 1):
        if n not in index:
            index[n] = blank_path
    real_count = len(ordered_art)
    return index, blank_path, real_count


def run_preview_job(
    artwork_dir: Path,
    template_path: Path,
    description_path: Path,
    uploaded_artwork_dir: Path | None = None,
    job_id: str | None = None,
    progress_callback=None,
    header: StoryboardHeader | None = None,
) -> PreviewResult:
    header = header or StoryboardHeader()
    job_id = job_id or uuid.uuid4().hex[:12]
    out_dir = job_dir(job_id)
    out_dir.mkdir(parents=True, exist_ok=True)

    def progress(step: str, message: str) -> None:
        if progress_callback:
            progress_callback(step, message)

    warnings: list[str] = []

    if uploaded_artwork_dir and uploaded_artwork_dir.is_dir():
        art_dir = uploaded_artwork_dir
    else:
        art_dir = artwork_dir.resolve()

    progress("parse", "正在读取分镜描述与画稿…")
    shots, desc_warnings = load_description(description_path)
    warnings.extend(desc_warnings)
    shots = normalize_shots(shots)

    ordered_art, art_warnings = list_artwork_ordered(art_dir)
    warnings.extend(art_warnings)
    real_art_count = len(ordered_art)

    slide_count = _template_slide_count(template_path)
    total_slots = compute_template_slot_count(slide_count, shots, real_art_count)

    artwork_index, blank_path, _ = _build_artwork_index_with_blanks(
        ordered_art, total_slots, out_dir / "_cache"
    )

    blank_slots = [n for n, p in artwork_index.items() if p == blank_path]
    if blank_slots:
        warnings.append(
            f"画稿 {real_art_count} 张，模版共 {total_slots} 格："
            f" shot {blank_slots[0]:02d}–{blank_slots[-1]:02d} 已用黑色 blank 占位"
        )

    max_desc_shot = max((s.shot_number for s in shots), default=0)
    if max_desc_shot > total_slots:
        warnings.append(
            f"镜 {max_desc_shot:02d} 的描述超出模版格数（共 {total_slots} 格），该镜无法填入模版"
        )

    suffix = template_path.suffix.lower()
    working_name = "working.key" if suffix == ".key" else "working.pptx"
    working_path = out_dir / working_name

    tpl_copy = out_dir / f"template{suffix}"
    shutil.copy2(template_path, tpl_copy)

    if suffix == ".key":
        progress("keynote_fill", "正在 Keynote 内填充（保留原版式与边框，不导出 PPTX）…")
    else:
        progress("fill", "正在填充画稿与描述…")

    fill_result = fill_template(tpl_copy, shots, artwork_index, working_path, header)
    warnings.extend(fill_result.warnings)
    filled_image_count = fill_result.filled_image_count
    filled_text_count = fill_result.filled_text_count

    actual_working = working_path
    if not actual_working.exists():
        alt_key = out_dir / "working.key"
        alt_pptx = out_dir / "working.pptx"
        if alt_key.exists():
            actual_working = alt_key
            working_name = "working.key"
            suffix = ".key"
        elif alt_pptx.exists() and suffix == ".pptx":
            actual_working = alt_pptx
            working_name = "working.pptx"

    if not fill_result.ok or not actual_working.exists():
        if not fill_result.ok:
            warnings.append(
                "未能替换任何画稿到模版，请检查 Keynote 自动化权限与媒体占位符"
            )
        if not actual_working.exists():
            warnings.append("填充后的工作文件未生成，无法导出预览")
        meta = JobMeta(
            job_id=job_id,
            status="failed",
            template_suffix=suffix,
            working_path=working_name,
            shots=[s.to_dict() for s in shots],
            warnings=warnings,
            filled_image_count=filled_image_count,
            filled_text_count=filled_text_count,
            header=header.to_dict(),
        )
        save_job_meta(meta)
        return PreviewResult(
            job_id=job_id,
            preview_images=[],
            shot_count=real_art_count,
            warnings=warnings,
            status="failed",
            output_dir=out_dir,
            filled_image_count=filled_image_count,
            filled_text_count=filled_text_count,
        )

    working_path = actual_working

    progress("preview", "正在生成预览图…")
    previews_dir = out_dir / "previews"
    preview_paths, preview_warnings = export_slide_previews(working_path, previews_dir)
    warnings.extend(preview_warnings)

    preview_images: list[PreviewImage] = []
    pages_needed = required_pages(real_art_count)
    for i, png_path in enumerate(preview_paths):
        page_num = i + 1
        first_shot = (page_num - 1) * 8 + 1
        rel = f"/output/{job_id}/previews/{png_path.name}"
        preview_images.append(
            PreviewImage(
                shot_number=first_shot,
                url=rel,
                page_number=page_num,
                label=page_preview_label(page_num, real_art_count),
            )
        )

    if pages_needed > len(preview_paths):
        warnings.append(
            f"预览图仅 {len(preview_paths)} 页，画稿需要 {pages_needed} 页"
        )

    fill_ok = fill_result.ok and filled_image_count > 0
    if fill_ok and not preview_images:
        warnings.append(
            "模版已填充完成，但预览图导出失败或超时；仍可确认导出，或检查 Keynote 自动化权限后重试预览"
        )

    if fill_ok:
        progress("html", "正在生成分镜 HTML 页…")
        theme_css, theme_warnings = fetch_theme_css(None)
        warnings.extend(theme_warnings)
        try:
            export_storyboard_html(
                out_dir,
                shots,
                artwork_index,
                theme_css=theme_css,
                job_id=job_id,
                header=header,
                page_preview_paths=preview_paths,
                artwork_count=real_art_count,
            )
        except Exception as e:
            warnings.append(f"HTML 分镜页生成失败: {e}")

    meta = JobMeta(
        job_id=job_id,
        status="awaiting_confirm" if fill_ok else "failed",
        template_suffix=suffix,
        working_path=working_name,
        shots=[s.to_dict() for s in shots],
        warnings=warnings,
        filled_image_count=filled_image_count,
        filled_text_count=filled_text_count,
        header=header.to_dict(),
    )
    save_job_meta(meta)

    return PreviewResult(
        job_id=job_id,
        preview_images=preview_images,
        shot_count=real_art_count,
        warnings=warnings,
        status=meta.status,
        output_dir=out_dir,
        filled_image_count=filled_image_count,
        filled_text_count=filled_text_count,
    )


def run_confirm_export(
    job_id: str,
    output_basename: str,
    output_dir: str = "",
) -> ExportResult:
    warnings: list[str] = []
    meta = load_job_meta(job_id)
    if meta is None:
        return ExportResult(
            job_id=job_id,
            export_filename="",
            export_path="",
            warnings=["任务不存在或已删除"],
        )

    if meta.status == "exported" and meta.export_filename:
        out_dir = job_dir(job_id)
        export_path = out_dir / meta.export_filename
        return ExportResult(
            job_id=job_id,
            export_filename=meta.export_filename,
            export_path=str(export_path),
            warnings=["该任务已导出，返回已有文件路径"],
        )

    if meta.status != "awaiting_confirm":
        return ExportResult(
            job_id=job_id,
            export_filename="",
            export_path="",
            warnings=[f"任务状态不可导出: {meta.status}"],
        )

    out_dir = job_dir(job_id)
    working_path = out_dir / meta.working_path
    if not working_path.exists():
        return ExportResult(
            job_id=job_id,
            export_filename="",
            export_path="",
            warnings=["工作文件丢失，请重新生成预览"],
        )

    dest_dir, dir_warnings = resolve_export_directory(output_dir)
    if dest_dir is None:
        return ExportResult(
            job_id=job_id,
            export_filename="",
            export_path="",
            warnings=dir_warnings,
        )
    warnings.extend(dir_warnings)

    safe_name = sanitize_output_basename(output_basename)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    ext = meta.template_suffix
    export_filename = f"{safe_name}_{timestamp}{ext}"
    export_path = dest_dir / export_filename

    if ext == ".key":
        if working_path.suffix.lower() != ".key":
            return ExportResult(
                job_id=job_id,
                export_filename="",
                export_path="",
                warnings=[
                    "工作文件不是 .key（请勿使用 Keynote 导出 PPTX 流程）。"
                    "请用 .key 模版重新生成预览。"
                ],
            )
        shutil.copy2(working_path, export_path)
    else:
        shutil.copy2(working_path, export_path)

    meta.status = "exported"
    meta.export_filename = export_filename
    save_job_meta(meta)

    return ExportResult(
        job_id=job_id,
        export_filename=export_filename,
        export_path=str(export_path.resolve()),
        warnings=warnings,
    )


def reject_job(job_id: str) -> bool:
    return delete_job(job_id)


def run_pipeline(
    artwork_dir: Path,
    template_path: Path,
    description_path: Path,
    style_url: str | None = None,
    uploaded_artwork_dir: Path | None = None,
):
    from backend.models import ProcessResult

    preview = run_preview_job(
        artwork_dir=artwork_dir,
        template_path=template_path,
        description_path=description_path,
        uploaded_artwork_dir=uploaded_artwork_dir,
    )
    export = run_confirm_export(preview.job_id, "分镜_自动")
    filled = export.export_filename if export.export_filename else None
    html_url = (
        preview.preview_images[0].url
        if preview.preview_images
        else f"/output/{preview.job_id}/previews/01.png"
    )
    return ProcessResult(
        job_id=preview.job_id,
        html_url=html_url,
        filled_template=filled,
        shot_count=preview.shot_count,
        warnings=preview.warnings + export.warnings,
        output_dir=preview.output_dir,
    )
