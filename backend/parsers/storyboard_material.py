from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

ARTWORK_DIR_NAME = "STB pics"
TEMPLATE_STEM = "Shootingboard layout"
DESCRIPTION_PREFIX = "shootinglist"


@dataclass(frozen=True)
class StoryboardMaterial:
    """分镜素材根目录下的标准子路径。"""

    root: Path
    artwork_dir: Path
    template_path: Path
    description_path: Path


def _find_child_dir(root: Path, name: str) -> Path | None:
    target = name.casefold()
    for child in root.iterdir():
        if child.is_dir() and child.name.casefold() == target:
            return child
    return None


def _find_template(root: Path) -> Path | None:
    key = root / f"{TEMPLATE_STEM}.key"
    pptx = root / f"{TEMPLATE_STEM}.pptx"
    if key.is_file():
        return key
    if pptx.is_file():
        return pptx
    candidates: list[Path] = []
    for child in root.iterdir():
        if child.is_file() and child.stem.casefold() == TEMPLATE_STEM.casefold():
            if child.suffix.lower() in (".key", ".pptx"):
                candidates.append(child)
    if not candidates:
        return None
    for c in candidates:
        if c.suffix.lower() == ".key":
            return c
    return candidates[0]


def _find_description(root: Path) -> Path | None:
    matches: list[Path] = []
    for child in root.iterdir():
        if child.is_file() and child.suffix.lower() == ".txt":
            if child.name.casefold().startswith(DESCRIPTION_PREFIX):
                matches.append(child)
    if not matches:
        return None
    matches.sort(key=lambda p: p.name.casefold())
    return matches[0]


def resolve_storyboard_material(root: Path) -> tuple[StoryboardMaterial, list[str]]:
    """
    在分镜素材根目录下解析：
    - STB pics/ 画稿
    - Shootingboard layout.key 或 .pptx 模版
    - 以 Shootinglist 开头的 .txt 分镜描述
    """
    warnings: list[str] = []
    path = Path(root).expanduser()
    if not path.is_dir():
        raise ValueError(f"分镜素材文件夹不存在: {path}")

    art_dir = _find_child_dir(path, ARTWORK_DIR_NAME)
    if art_dir is None:
        raise ValueError(
            f"未找到画稿文件夹「{ARTWORK_DIR_NAME}」，请放在: {path / ARTWORK_DIR_NAME}"
        )

    template = _find_template(path)
    if template is None:
        raise ValueError(
            f"未找到模版「{TEMPLATE_STEM}.key」或「{TEMPLATE_STEM}.pptx」，"
            f"请放在: {path}"
        )
    if template.suffix.lower() == ".pptx":
        warnings.append("当前使用 .pptx 模版；推荐 .key 以保留 Keynote 画框比例")

    description = _find_description(path)
    if description is None:
        raise ValueError(
            f"未找到以 Shootinglist 开头的 .txt 描述文件，请放在: {path}"
        )

    desc_matches = [
        c.name
        for c in path.iterdir()
        if c.is_file()
        and c.suffix.lower() == ".txt"
        and c.name.casefold().startswith(DESCRIPTION_PREFIX)
    ]
    if len(desc_matches) > 1:
        warnings.append(
            f"找到多个描述文件，已使用: {description.name}（共 {len(desc_matches)} 个）"
        )

    return (
        StoryboardMaterial(
            root=path,
            artwork_dir=art_dir,
            template_path=template,
            description_path=description,
        ),
        warnings,
    )
