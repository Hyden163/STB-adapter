from __future__ import annotations

from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Optional


@dataclass
class Shot:
    shot_number: int
    text: str

    def to_dict(self) -> dict[str, Any]:
        return {"shot_number": self.shot_number, "text": self.text}

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Shot:
        return cls(shot_number=int(data["shot_number"]), text=str(data["text"]))


@dataclass
class StoryboardHeader:
    """页眉表格：Client / Title / Spot / Date 右侧单元格。"""

    client: str = ""
    title: str = ""
    spot: str = ""
    date: str = ""

    def to_dict(self) -> dict[str, str]:
        return {
            "client": self.client,
            "title": self.title,
            "spot": self.spot,
            "date": self.date,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any] | None) -> StoryboardHeader:
        if not data:
            return cls()
        return cls(
            client=str(data.get("client", "") or "").strip(),
            title=str(data.get("title", "") or "").strip(),
            spot=str(data.get("spot", "") or "").strip(),
            date=str(data.get("date", "") or "").strip(),
        )

    @classmethod
    def from_form(
        cls,
        *,
        client: str = "",
        title: str = "",
        spot: str = "",
        date: str = "",
    ) -> StoryboardHeader:
        from backend.parsers.header_meta import default_header_date

        d = (date or "").strip() or default_header_date()
        return cls(
            client=(client or "").strip(),
            title=(title or "").strip(),
            spot=(spot or "").strip(),
            date=d,
        )


@dataclass
class FillResult:
    warnings: list[str] = field(default_factory=list)
    filled_image_count: int = 0
    filled_text_count: int = 0
    filled_header_fields: int = 0

    @property
    def ok(self) -> bool:
        return self.filled_image_count > 0


@dataclass
class PreviewImage:
    shot_number: int
    url: str
    page_number: int = 1
    label: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "shot_number": self.shot_number,
            "url": self.url,
            "page_number": self.page_number,
            "label": self.label,
        }


@dataclass
class PreviewResult:
    job_id: str
    preview_images: list[PreviewImage]
    shot_count: int
    warnings: list[str] = field(default_factory=list)
    status: str = "awaiting_confirm"
    output_dir: Optional[Path] = None
    filled_image_count: int = 0
    filled_text_count: int = 0


@dataclass
class ExportResult:
    job_id: str
    export_filename: str
    export_path: str
    warnings: list[str] = field(default_factory=list)


@dataclass
class JobMeta:
    job_id: str
    status: str
    template_suffix: str
    working_path: str
    shots: list[dict[str, Any]]
    warnings: list[str] = field(default_factory=list)
    export_filename: Optional[str] = None
    filled_image_count: int = 0
    filled_text_count: int = 0
    header: dict[str, str] = field(default_factory=dict)
    artwork_dir: str = ""
    artwork_count: int = 0
    storyboard_slide_count: int = 0
    summary_slide_count: int = 0
    summary_page_shots: list[list[int]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> JobMeta:
        return cls(
            job_id=data["job_id"],
            status=data["status"],
            template_suffix=data["template_suffix"],
            working_path=data["working_path"],
            shots=data.get("shots", []),
            warnings=data.get("warnings", []),
            export_filename=data.get("export_filename"),
            filled_image_count=data.get("filled_image_count", 0),
            filled_text_count=data.get("filled_text_count", 0),
            header=data.get("header") or {},
            artwork_dir=str(data.get("artwork_dir") or ""),
            artwork_count=int(data.get("artwork_count") or 0),
            storyboard_slide_count=int(data.get("storyboard_slide_count") or 0),
            summary_slide_count=int(data.get("summary_slide_count") or 0),
            summary_page_shots=data.get("summary_page_shots") or [],
        )


@dataclass
class ProcessResult:
    job_id: str
    html_url: str
    filled_template: Optional[str]
    shot_count: int
    warnings: list[str] = field(default_factory=list)
    output_dir: Optional[Path] = None
