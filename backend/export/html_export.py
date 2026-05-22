from __future__ import annotations

from pathlib import Path

from jinja2 import Environment, FileSystemLoader

from backend.models import Shot, StoryboardHeader
from backend.parsers.grid_layout import page_preview_label_parts

PROJECT_ROOT = Path(__file__).resolve().parents[2]
TEMPLATE_DIR = PROJECT_ROOT / "templates"


def export_storyboard_html(
    output_dir: Path,
    shots: list[Shot],
    artwork_index: dict[int, Path],
    theme_css: str = "",
    job_id: str = "",
    header: StoryboardHeader | None = None,
    page_preview_paths: list[Path] | None = None,
    artwork_count: int = 0,
) -> Path:
    del artwork_index  # 保留参数以兼容调用方；预览页仅展示模版页 PNG
    output_dir = output_dir.resolve()
    output_dir.mkdir(parents=True, exist_ok=True)

    env = Environment(
        loader=FileSystemLoader(str(TEMPLATE_DIR)),
        autoescape=True,
    )
    count = artwork_count or len(shots)
    page_previews = []
    for i, png_path in enumerate(page_preview_paths or [], start=1):
        if png_path.exists():
            parts = page_preview_label_parts(i, count)
            page_previews.append(
                {
                    "src": f"previews/{png_path.name}",
                    "page": parts["page"],
                    "shots": parts["shots"],
                }
            )

    header = header or StoryboardHeader()
    display_title = (header.title or "").strip() or "分镜预览"

    template = env.get_template("storyboard.html.j2")
    html = template.render(
        theme_css=theme_css,
        job_id=job_id,
        title=display_title,
        header=header,
        page_previews=page_previews,
    )

    index_path = output_dir / "index.html"
    index_path.write_text(html, encoding="utf-8")
    return index_path
