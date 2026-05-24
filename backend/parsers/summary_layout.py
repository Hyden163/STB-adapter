from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from backend.parsers.shot_text import format_shot_label

# Keynote 默认宽屏幻灯片尺寸（点）
DEFAULT_SLIDE_W = 1920.0
DEFAULT_SLIDE_H = 1080.0
LABEL_H = 28.0
LABEL_PAD = 6.0
LABEL_BAND_H = LABEL_H + LABEL_PAD
ROW_GAP_RATIO_FIXED = 0.5  # 手动指定行数时的行距
ROW_GAP_RATIO_AUTO = 0.3  # 自动行数时的行距
PAGE_MARGIN_RATIO = 0.5  # 页眉、页脚：画稿高度的 50%（固定，不随居中压缩）
COL_GAP_RATIO = 0.25  # 列距（较行距更紧）
ROW_GAP_SHRINK_MAX = 0.10  # 内容超高时仅压缩行距，最多 10%
SUMMARY_COLS_OPTIONS = (6, 7, 8)


class SummaryGridError(ValueError):
    """每行格数无效。"""


@dataclass(frozen=True)
class SummaryCell:
    shot_number: int
    image_path: Path
    label: str
    image_x: float
    image_y: float
    image_w: float
    image_h: float
    label_x: float
    label_y: float
    label_w: float
    label_h: float

    @property
    def frame_h(self) -> float:
        return self.image_h

    @property
    def label_band_h(self) -> float:
        return LABEL_BAND_H


@dataclass(frozen=True)
class _LayoutMetrics:
    artwork_h: float
    cell_w: float
    page_margin: float
    row_gap: float
    col_gap: float
    cell_block_h: float
    row_stride: float
    rows_per_page: int
    cols_per_row: int


def validate_summary_cols(cols_per_row: int) -> int:
    """归总页每行格数仅允许 6、7、8。"""
    cols = int(cols_per_row)
    if cols not in SUMMARY_COLS_OPTIONS:
        opts = "、".join(str(c) for c in SUMMARY_COLS_OPTIONS)
        raise SummaryGridError(f"每行格数请选择 {opts} 之一")
    return cols


def _solve_artwork_h_from_height(
    rows: int,
    slide_h: float,
    *,
    row_gap_ratio: float = ROW_GAP_RATIO_FIXED,
    label_band: float = LABEL_BAND_H,
) -> float:
    """
    页眉+页脚各为画稿高的 PAGE_MARGIN_RATIO；中间网格占满剩余高度，反推 ih。
    """
    rows = max(1, rows)
    denom = (rows - 1) * (1 + row_gap_ratio) + 1 + 2 * PAGE_MARGIN_RATIO
    numer = slide_h - rows * label_band
    return max(20.0, numer / denom) if denom > 0 else slide_h * 0.15


def _solve_ih_fixed_grid(
    cols: int,
    rows: int,
    slide_w: float,
    slide_h: float,
    frame_h_over_w: float,
    *,
    row_gap_ratio: float,
) -> float:
    """固定行列时，按模版画稿高宽比与画布宽高约束取画稿高度。"""
    fh = max(0.05, float(frame_h_over_w))
    ih_h = _solve_artwork_h_from_height(rows, slide_h, row_gap_ratio=row_gap_ratio)
    c = max(1, cols)
    denom_w = 2 * PAGE_MARGIN_RATIO + c / fh + max(0, c - 1) * COL_GAP_RATIO
    ih_w = slide_w / denom_w if denom_w > 0 else ih_h
    return max(20.0, min(ih_h, ih_w))


def _page_content_height(metrics: _LayoutMetrics, rows: int) -> float:
    grid_h = _grid_height(rows, metrics.cell_block_h, metrics.row_stride)
    return grid_h + 2 * metrics.page_margin


def _page_content_width(metrics: _LayoutMetrics, cols: int) -> float:
    c = max(1, cols)
    return (
        2 * metrics.page_margin
        + c * metrics.cell_w
        + max(0, c - 1) * metrics.col_gap
    )


def _metrics_from_artwork_h(
    cols: int,
    rows: int,
    slide_w: float,
    artwork_h: float,
    *,
    frame_height_over_width: float | None = None,
    lock_rows: bool = False,
    slide_h: float | None = None,
    row_gap_ratio: float = ROW_GAP_RATIO_FIXED,
) -> _LayoutMetrics:
    c = max(1, cols)
    r = max(1, rows)
    fh = max(0.05, float(frame_height_over_width or 9 / 16))
    ih = max(1.0, artwork_h)
    page_margin = PAGE_MARGIN_RATIO * ih
    row_gap = row_gap_ratio * ih
    col_gap = COL_GAP_RATIO * ih
    usable_w = slide_w - 2 * page_margin
    cell_w = (usable_w - (c - 1) * col_gap) / c if c else usable_w

    if frame_height_over_width is not None:
        ih = max(1.0, cell_w * fh)
        if lock_rows and slide_h is not None:
            grid_h = _grid_height(r, LABEL_BAND_H + ih, LABEL_BAND_H + ih + row_gap)
            if grid_h + 2 * PAGE_MARGIN_RATIO * ih > slide_h:
                ih = _solve_artwork_h_from_height(
                    r, slide_h, row_gap_ratio=row_gap_ratio
                )
                page_margin = PAGE_MARGIN_RATIO * ih
                row_gap = row_gap_ratio * ih
                col_gap = COL_GAP_RATIO * ih
                cell_w = max(1.0, ih / fh)

    cell_block_h = LABEL_BAND_H + ih
    row_stride = cell_block_h + row_gap
    return _LayoutMetrics(
        artwork_h=ih,
        cell_w=cell_w,
        page_margin=page_margin,
        row_gap=row_gap,
        col_gap=col_gap,
        cell_block_h=cell_block_h,
        row_stride=row_stride,
        rows_per_page=r,
        cols_per_row=c,
    )


def _grid_height(rows_on_page: int, cell_block_h: float, row_stride: float) -> float:
    if rows_on_page <= 0:
        return 0.0
    return (rows_on_page - 1) * row_stride + cell_block_h


def _page_vertical_layout(
    slide_h: float,
    rows_on_page: int,
    cell_block_h: float,
    row_gap: float,
    artwork_h: float,
) -> tuple[float, float]:
    """
    页眉 = 画稿高的 50%；内容自上而下排布；页脚区域至少保留画稿高的 50%。
    若网格过高，仅压缩行距（最多 10%），不压缩页眉页脚。
    """
    margin_top = PAGE_MARGIN_RATIO * artwork_h
    if rows_on_page <= 0:
        return margin_top, row_gap

    row_stride = cell_block_h + row_gap
    grid_h = _grid_height(rows_on_page, cell_block_h, row_stride)
    footer = PAGE_MARGIN_RATIO * artwork_h
    overflow = margin_top + grid_h + footer - slide_h

    if overflow > 1 and rows_on_page > 1:
        need_grid = slide_h - margin_top - footer
        if need_grid > cell_block_h and row_stride > cell_block_h:
            target_stride = (need_grid - cell_block_h) / (rows_on_page - 1)
            min_stride = cell_block_h + row_gap * (1.0 - ROW_GAP_SHRINK_MAX)
            new_stride = max(min_stride, target_stride)
            row_gap = max(row_gap * (1.0 - ROW_GAP_SHRINK_MAX), new_stride - cell_block_h)

    return margin_top, row_gap


def _auto_rows(metrics: _LayoutMetrics, slide_h: float) -> int:
    """固定页眉页脚下，画布能容纳的最大行数。"""
    if metrics.row_stride <= 0:
        return 1
    usable = slide_h - 2 * PAGE_MARGIN_RATIO * metrics.artwork_h
    return max(1, int((usable + metrics.row_gap) // metrics.row_stride))


def compute_summary_layout(
    cols_per_row: int,
    slide_w: float,
    slide_h: float,
    *,
    frame_height_over_width: float = 9 / 16,
) -> tuple[_LayoutMetrics, list[str]]:
    """按每行 6/7/8 格排版，行数按画布高度自动计算。"""
    warnings: list[str] = []
    cols = validate_summary_cols(cols_per_row)
    fh = max(0.05, float(frame_height_over_width))

    margin_guess = 40.0
    ih = (slide_w - 2 * margin_guess) / cols * fh
    for _ in range(4):
        metrics = _metrics_from_artwork_h(
            cols,
            1,
            slide_w,
            ih,
            frame_height_over_width=fh,
            row_gap_ratio=ROW_GAP_RATIO_AUTO,
        )
        rows = _auto_rows(metrics, slide_h)
        ih = _solve_ih_fixed_grid(
            cols,
            rows,
            slide_w,
            slide_h,
            fh,
            row_gap_ratio=ROW_GAP_RATIO_AUTO,
        )
    metrics = _metrics_from_artwork_h(
        cols,
        rows,
        slide_w,
        ih,
        frame_height_over_width=fh,
        row_gap_ratio=ROW_GAP_RATIO_AUTO,
    )
    return metrics, warnings


def paginate_summary_artwork(
    ordered: list[tuple[int, Path]],
    cols_per_row: int,
    *,
    slide_w: float = DEFAULT_SLIDE_W,
    slide_h: float = DEFAULT_SLIDE_H,
    template_label_sample: str = "Shot 01",
    frame_height_over_width: float = 9 / 16,
) -> tuple[list[list[SummaryCell]], list[str]]:
    """
    将画稿按确认顺序分页；镜号白字在格顶。
    每行 6/7/8 格，行数自动；画稿区比例与分镜模版一致。
    """
    if not ordered:
        return [], ["没有可排版的画稿"]

    metrics, warnings = compute_summary_layout(
        cols_per_row,
        slide_w,
        slide_h,
        frame_height_over_width=frame_height_over_width,
    )
    cols = metrics.cols_per_row
    per_page = cols * metrics.rows_per_page

    pages: list[list[SummaryCell]] = []
    idx = 0
    margin_h = metrics.page_margin
    while idx < len(ordered):
        chunk = ordered[idx : idx + per_page]
        rows_on_page = min(
            metrics.rows_per_page,
            (len(chunk) + cols - 1) // cols,
        )
        margin_top, row_gap_use = _page_vertical_layout(
            slide_h,
            rows_on_page,
            metrics.cell_block_h,
            metrics.row_gap,
            metrics.artwork_h,
        )
        row_stride_use = metrics.cell_block_h + row_gap_use
        page: list[SummaryCell] = []
        for i, (shot_num, art_path) in enumerate(chunk):
            row, col = divmod(i, cols)
            x0 = margin_h + col * (metrics.cell_w + metrics.col_gap)
            y0 = margin_top + row * row_stride_use
            label = format_shot_label(shot_num, template_label_sample)
            page.append(
                SummaryCell(
                    shot_number=shot_num,
                    image_path=art_path,
                    label=label,
                    image_x=x0,
                    image_y=y0,
                    image_w=metrics.cell_w,
                    image_h=metrics.cell_block_h,
                    label_x=x0,
                    label_y=y0,
                    label_w=metrics.cell_w,
                    label_h=LABEL_H,
                )
            )
        pages.append(page)
        idx += per_page

    return pages, warnings


def summary_page_shot_numbers(pages: list[list[SummaryCell]]) -> list[list[int]]:
    return [[c.shot_number for c in page] for page in pages]


def summary_page_preview_label(page_index: int, shot_nums: list[int] | None = None) -> str:
    """归总页预览标题不含镜号段（与分镜页「第N页 · SHOT…」区分）。"""
    del shot_nums
    return f"归总第{page_index}页"
