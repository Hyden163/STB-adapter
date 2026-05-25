from __future__ import annotations

import shutil
import uuid
from pathlib import Path
from typing import List, Optional

import traceback

from fastapi import FastAPI, File, Form, Request, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from starlette.exceptions import HTTPException as StarletteHTTPException

from backend.folder_picker import pick_folder_mac
from backend.job_store import job_dir
from backend.models import StoryboardHeader
from backend.onboarding import mark_onboarding_complete, onboarding_status
from backend.paths import FRONTEND_DIR, OUTPUT_ROOT, ensure_writable_dirs
from backend.parsers.storyboard_material import resolve_storyboard_material
from backend.pipeline import reject_job, run_confirm_export, run_summary_pages
from backend.preview_worker import get_progress, start_preview_task

app = FastAPI(title="STB Adapter", version="1.6.0-dev")

ensure_writable_dirs()


def _json_error(message: str, status_code: int = 500, warnings: list | None = None):
    return JSONResponse(
        status_code=status_code,
        content={
            "ok": False,
            "error": message,
            "warnings": warnings or [],
        },
    )


@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(request: Request, exc: StarletteHTTPException):
    return _json_error(str(exc.detail), exc.status_code)


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    detail = exc.errors()
    msg = detail[0].get("msg", "请求参数无效") if detail else "请求参数无效"
    return _json_error(f"请求参数无效: {msg}", 422)


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    traceback.print_exc()
    return _json_error(f"服务器内部错误: {exc}", 500)


app.mount("/output", StaticFiles(directory=str(OUTPUT_ROOT)), name="output")


@app.get("/")
async def index():
    return FileResponse(FRONTEND_DIR / "index.html")


@app.get("/welcome")
async def welcome():
    return FileResponse(FRONTEND_DIR / "welcome.html")


@app.get("/api/onboarding")
async def get_onboarding():
    return onboarding_status()


@app.post("/api/onboarding/complete")
async def complete_onboarding():
    mark_onboarding_complete()
    return onboarding_status()


@app.get("/styles.css")
async def styles():
    return FileResponse(FRONTEND_DIR / "styles.css", media_type="text/css")


@app.get("/app.js")
async def app_js():
    return FileResponse(
        FRONTEND_DIR / "app.js",
        media_type="application/javascript",
        headers={"Cache-Control": "no-cache"},
    )


async def _save_uploads_to_job(
    job_id: str,
    artwork_path: str,
    template: UploadFile,
    description: UploadFile,
    artwork_files: list[UploadFile],
) -> tuple[Path, Path, Path, Path | None]:
    """保存到 output/{job_id}/incoming，返回 (art_dir, tpl_path, desc_path, uploaded_art_dir)。"""
    incoming = job_dir(job_id) / "incoming"
    incoming.mkdir(parents=True, exist_ok=True)

    tpl_suffix = Path(template.filename or "template").suffix.lower()
    if tpl_suffix not in (".key", ".pptx"):
        raise ValueError("模版仅支持 .key 或 .pptx")

    desc_suffix = Path(description.filename or "desc").suffix.lower()
    if desc_suffix not in (".txt", ".docx", ".pages"):
        raise ValueError("描述文件仅支持 .txt、.docx、.pages")

    tpl_path = incoming / f"template{tpl_suffix}"
    desc_path = incoming / f"description{desc_suffix}"

    with open(tpl_path, "wb") as f:
        shutil.copyfileobj(template.file, f)
    with open(desc_path, "wb") as f:
        shutil.copyfileobj(description.file, f)

    uploaded_art_dir: Path | None = None
    if artwork_path.strip():
        art_dir = Path(artwork_path.strip()).expanduser()
        if not art_dir.is_dir():
            raise ValueError(f"画稿文件夹不存在: {art_dir}")
    elif artwork_files:
        uploaded_art_dir = incoming / "artwork"
        uploaded_art_dir.mkdir()
        for uf in artwork_files:
            if not uf.filename:
                continue
            dest = uploaded_art_dir / Path(uf.filename).name
            with open(dest, "wb") as f:
                shutil.copyfileobj(uf.file, f)
        art_dir = uploaded_art_dir
    else:
        raise ValueError("请填写画稿文件夹路径，或上传画稿文件夹")

    return art_dir, tpl_path, desc_path, uploaded_art_dir


async def _prepare_job_from_material(
    job_id: str,
    material_root: str,
) -> tuple[Path, Path, Path, Path | None, list[str]]:
    """从分镜素材根目录解析路径，模版/描述复制到 incoming 备份。"""
    mat, warnings = resolve_storyboard_material(Path(material_root.strip()))
    incoming = job_dir(job_id) / "incoming"
    incoming.mkdir(parents=True, exist_ok=True)

    tpl_suffix = mat.template_path.suffix.lower()
    desc_suffix = mat.description_path.suffix.lower()
    tpl_path = incoming / f"template{tpl_suffix}"
    desc_path = incoming / f"description{desc_suffix}"
    shutil.copy2(mat.template_path, tpl_path)
    shutil.copy2(mat.description_path, desc_path)
    return mat.artwork_dir, tpl_path, desc_path, None, warnings


class PickFolderBody(BaseModel):
    default_path: str = ""


class MaterialRootBody(BaseModel):
    material_root: str = ""


@app.post("/api/resolve-material")
async def resolve_material(body: MaterialRootBody):
    """校验分镜素材文件夹结构并返回解析到的路径。"""
    try:
        mat, warnings = resolve_storyboard_material(Path(body.material_root.strip()))
        return {
            "ok": True,
            "root": str(mat.root),
            "artwork_dir": str(mat.artwork_dir),
            "template_path": str(mat.template_path),
            "description_path": str(mat.description_path),
            "warnings": warnings,
        }
    except ValueError as e:
        return {"ok": False, "error": str(e), "warnings": []}


@app.post("/api/pick-material-folder")
def pick_material_folder(body: PickFolderBody = PickFolderBody()):
    """选择分镜素材根目录（macOS 文件夹对话框，同步路由在线程池中执行）。"""
    default = (body.default_path or "").strip()
    path, cancelled, warnings = pick_folder_mac(
        prompt="请选择分镜素材文件夹",
        default_path=default or None,
    )
    if cancelled:
        return {"ok": False, "cancelled": True, "path": "", "warnings": warnings}
    if not path:
        return {
            "ok": False,
            "cancelled": False,
            "path": "",
            "error": warnings[0] if warnings else "未选择文件夹",
            "warnings": warnings,
        }
    try:
        mat, extra = resolve_storyboard_material(Path(path))
        return {
            "ok": True,
            "path": str(mat.root),
            "artwork_dir": str(mat.artwork_dir),
            "template_path": str(mat.template_path),
            "description_path": str(mat.description_path),
            "warnings": warnings + extra,
        }
    except ValueError as e:
        return {"ok": False, "path": path, "error": str(e), "warnings": warnings}


@app.post("/api/preview")
async def preview(
    material_root: str = Form(""),
    artwork_path: str = Form(""),
    template: Optional[UploadFile] = File(None),
    description: Optional[UploadFile] = File(None),
    artwork_files: Optional[List[UploadFile]] = File(None),
    header_client: str = Form(""),
    header_title: str = Form(""),
    header_spot: str = Form(""),
    header_date: str = Form(""),
):
    """立即返回 job_id，后台处理；前端轮询 /api/preview/{job_id}/status。"""
    uploads = artwork_files or []
    try:
        job_id = uuid.uuid4().hex[:12]
        extra_warnings: list[str] = []
        if material_root.strip():
            art_dir, tpl_path, desc_path, uploaded_art_dir, extra_warnings = (
                await _prepare_job_from_material(job_id, material_root)
            )
        else:
            if template is None or description is None:
                raise ValueError("请选择分镜素材文件夹，或分别上传模版与描述")
            art_dir, tpl_path, desc_path, uploaded_art_dir = await _save_uploads_to_job(
                job_id,
                artwork_path,
                template,
                description,
                uploads,
            )
        header = StoryboardHeader.from_form(
            client=header_client,
            title=header_title,
            spot=header_spot,
            date=header_date,
        )
        start_preview_task(
            job_id=job_id,
            artwork_dir=art_dir,
            template_path=tpl_path,
            description_path=desc_path,
            uploaded_artwork_dir=uploaded_art_dir,
            header=header,
        )
        return {
            "ok": True,
            "job_id": job_id,
            "status": "processing",
            "message": "任务已开始，请稍候…",
            "warnings": extra_warnings,
        }
    except ValueError as e:
        return JSONResponse(
            content={"ok": False, "error": str(e), "warnings": []},
        )
    except Exception as e:
        traceback.print_exc()
        return JSONResponse(
            content={"ok": False, "error": str(e), "warnings": []},
        )


@app.get("/api/preview/{job_id}/status")
async def preview_status(job_id: str):
    prog = get_progress(job_id)
    if prog is None:
        return JSONResponse(
            status_code=404,
            content={"ok": False, "error": "任务不存在或尚未开始", "job_id": job_id},
        )
    return prog


@app.post("/api/process")
async def process_alias(
    material_root: str = Form(""),
    artwork_path: str = Form(""),
    template: Optional[UploadFile] = File(None),
    description: Optional[UploadFile] = File(None),
    style_url: str = Form(""),
    artwork_files: Optional[List[UploadFile]] = File(None),
    header_client: str = Form(""),
    header_title: str = Form(""),
    header_spot: str = Form(""),
    header_date: str = Form(""),
):
    """兼容旧前端：等同于 /api/preview（忽略 style_url）。"""
    return await preview(
        material_root=material_root,
        artwork_path=artwork_path,
        template=template,
        description=description,
        artwork_files=artwork_files,
        header_client=header_client,
        header_title=header_title,
        header_spot=header_spot,
        header_date=header_date,
    )


class ConfirmBody(BaseModel):
    job_id: str
    output_name: str = "分镜"
    output_dir: str = ""


class RejectBody(BaseModel):
    job_id: str


class SummaryBody(BaseModel):
    job_id: str
    cols_per_row: int = 6


@app.post("/api/pick-folder")
def pick_folder(body: PickFolderBody = PickFolderBody()):
    """打开 macOS 系统文件夹选择对话框，返回 POSIX 路径。"""
    default = (body.default_path or "").strip()
    path, cancelled, warnings = pick_folder_mac(
        prompt="请选择导出文件夹",
        default_path=default or None,
    )
    if cancelled:
        return {"ok": False, "cancelled": True, "path": "", "warnings": warnings}
    if not path:
        return {
            "ok": False,
            "cancelled": False,
            "path": "",
            "error": warnings[0] if warnings else "未选择文件夹",
            "warnings": warnings,
        }
    return {"ok": True, "path": path, "warnings": warnings}


@app.post("/api/confirm")
async def confirm(body: ConfirmBody):
    try:
        result = run_confirm_export(
            body.job_id, body.output_name, body.output_dir
        )
        ok = bool(result.export_filename)
        return {
            "ok": ok,
            "job_id": result.job_id,
            "export_filename": result.export_filename,
            "export_path": result.export_path,
            "warnings": result.warnings,
            "error": None if ok else (result.warnings[0] if result.warnings else "导出失败"),
        }
    except Exception as e:
        return {"ok": False, "error": str(e), "warnings": []}


@app.post("/api/reject")
async def reject(body: RejectBody):
    deleted = reject_job(body.job_id)
    return {"ok": deleted, "job_id": body.job_id}


@app.post("/api/summary")
async def generate_summary(body: SummaryBody):
    try:
        from backend.parsers.summary_layout import SummaryGridError, validate_summary_cols

        try:
            validate_summary_cols(body.cols_per_row)
        except SummaryGridError as e:
            return {
                "ok": False,
                "job_id": body.job_id,
                "preview_images": [],
                "shot_count": 0,
                "warnings": [str(e)],
                "error": str(e),
            }
        result = run_summary_pages(body.job_id, body.cols_per_row)
        ok = result.status == "awaiting_confirm"
        html_url = (
            f"/output/{body.job_id}/index.html"
            if ok and result.preview_images
            else None
        )
        return {
            "ok": ok,
            "job_id": result.job_id,
            "preview_images": [img.to_dict() for img in result.preview_images],
            "shot_count": result.shot_count,
            "warnings": result.warnings,
            "preview_export_ok": bool(result.preview_images),
            "html_storyboard_url": html_url,
            "error": None
            if result.status == "awaiting_confirm"
            else (result.warnings[0] if result.warnings else "归总页生成失败"),
        }
    except Exception as e:
        traceback.print_exc()
        return {"ok": False, "error": str(e), "warnings": []}


@app.get("/api/health")
async def health():
    return {"status": "ok"}
