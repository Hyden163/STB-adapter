#!/usr/bin/env python3
"""裁切模式：临时导出 PDF，按幻灯片可见裁切框从原图像素裁出画面（不含边框）。"""

from __future__ import annotations

import io
import math
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass, replace
from pathlib import Path

from PIL import Image

# 极端变换：|旋转| > 45° 或放大 > 4 倍 → 黑色色块占位
_ROTATION_LIMIT_DEG = 45.0
_ZOOM_THRESHOLD = 4.0


def _ensure_pypdf() -> None:
    try:
        import pypdf  # noqa: F401
    except ImportError:
        subprocess.run(
            [sys.executable, "-m", "pip", "install", "--user", "pypdf"],
            check=True,
            capture_output=True,
        )


@dataclass
class DrawnImage:
    page_index: int
    page_height: float
    page_width: float
    clip_x: float
    clip_y: float
    clip_w: float
    clip_h: float
    place_x: float
    place_y: float
    drawn_w: float
    drawn_h: float
    skew_b: float
    skew_c: float
    xobject_name: str


@dataclass
class KeynoteSlot:
    """幻灯片上可见画面的中心与尺寸（Keynote 坐标：原点左上，y 向下）。"""

    page_index: int
    cx: float
    cy: float
    w: float
    h: float


def export_keynote_pdf_and_slots(
    key_path: Path, pdf_path: Path
) -> tuple[float, float, list[KeynoteSlot]]:
    """一次打开 Keynote：读取可见画面中心顺序，并导出临时 PDF。"""
    pdf_path.parent.mkdir(parents=True, exist_ok=True)
    if pdf_path.exists():
        pdf_path.unlink()
    script = f'''
set keyPath to "{key_path}"
set outPdf to "{pdf_path}"

on sortSlotsByCenter(metaList)
	-- 同行 Y 容差：平均高度的 40%（至少 24pt），容差内按从左到右
	set n to count of metaList
	if n < 2 then return metaList
	set sumH to 0
	repeat with k from 1 to n
		set sumH to sumH + (item 4 of item k of metaList as number)
	end repeat
	set rowTol to (sumH / n) * 0.4
	if rowTol < 24 then set rowTol to 24
	repeat with passNum from 1 to (n - 1)
		repeat with j from 1 to (n - passNum)
			set a to item j of metaList
			set b to item (j + 1) of metaList
			set ay to item 2 of a as number
			set yB to item 2 of b as number
			set ax to item 1 of a as number
			set bx to item 1 of b as number
			set dy to ay - yB
			if dy < 0 then set dy to -dy
			set shouldSwap to false
			if dy <= rowTol then
				if ax > bx then set shouldSwap to true
			else if ay > yB then
				set shouldSwap to true
			end if
			if shouldSwap then
				set item j of metaList to b
				set item (j + 1) of metaList to a
			end if
		end repeat
	end repeat
	return metaList
end sortSlotsByCenter

tell application "Keynote"
	activate
	set docsToClose to {{}}
	repeat with d in documents
		try
			if (path of d as text) is keyPath then
				set end of docsToClose to d
			end if
		end try
	end repeat
	repeat with d in docsToClose
		try
			close d saving no
		end try
	end repeat
	open (POSIX file keyPath as alias)
	set opened to false
	repeat with waitI from 1 to 60
		delay 0.5
		if (count of documents) > 0 then
			set opened to true
			exit repeat
		end if
	end repeat
	if opened is false then error "无法打开 Keynote 文件"
	set theDoc to front document
	-- 尺寸在 document 上，不在 slide 上（slide width 无法转 number）
	set slideW to width of theDoc
	set slideH to height of theDoc
	set outText to (slideW as text) & tab & (slideH as text) & linefeed
	repeat with pageNum from 1 to (count of slides of theDoc)
		set theSlide to slide pageNum of theDoc
		set metaList to {{}}
		set imgCount to count of images of theSlide
		repeat with i from 1 to imgCount
			set img to image i of theSlide
			set p to position of img
			set w to width of img as number
			set h to height of img as number
			set cx to (item 1 of p as number) + w / 2
			set cy to (item 2 of p as number) + h / 2
			set end of metaList to {{cx, cy, w, h}}
		end repeat
		set metaList to my sortSlotsByCenter(metaList)
		repeat with slot in metaList
			set outText to outText & (pageNum - 1 as text) & tab & (item 1 of slot as text) & tab & (item 2 of slot as text) & tab & (item 3 of slot as text) & tab & (item 4 of slot as text) & linefeed
		end repeat
	end repeat
	export theDoc to POSIX file outPdf as PDF
	close theDoc saving no
	return outText
end tell
'''
    proc = subprocess.run(["osascript", "-e", script], capture_output=True, text=True)
    if proc.returncode != 0 or not pdf_path.is_file():
        err = (proc.stderr or proc.stdout or "").strip()
        raise RuntimeError(err or "导出 PDF / 读取画面位置失败")
    lines = [ln.strip() for ln in (proc.stdout or "").splitlines() if ln.strip()]
    if not lines:
        raise RuntimeError("Keynote 中没有找到图片")
    head = lines[0].split("\t")
    if len(head) < 2:
        raise RuntimeError("无法读取幻灯片尺寸")
    slide_w, slide_h = float(head[0]), float(head[1])
    slots: list[KeynoteSlot] = []
    for ln in lines[1:]:
        parts = ln.split("\t")
        if len(parts) < 5:
            continue
        slots.append(
            KeynoteSlot(
                page_index=int(float(parts[0])),
                cx=float(parts[1]),
                cy=float(parts[2]),
                w=float(parts[3]),
                h=float(parts[4]),
            )
        )
    if not slots:
        raise RuntimeError("Keynote 中没有找到图片")
    # 同行 Y 有小偏差时按容差归为同一行，再从左到右
    slots = sort_keynote_slots_reading_order(slots)
    return slide_w, slide_h, slots


def sort_reading_order_indices(
    ys: list[float],
    xs: list[float],
    heights: list[float] | None = None,
    *,
    y_down: bool = True,
) -> list[int]:
    """阅读顺序：Y 容差内同一行，行内按 X 从左到右。

    y_down=True 表示 y 越大越靠下（Keynote）；False 表示 PDF（y 越大越靠上，需从上到下时取较大 y 优先）。
    """
    n = len(ys)
    if n <= 1:
        return list(range(n))
    if heights:
        hs = sorted(heights)
        med_h = hs[n // 2]
        tol = max(24.0, med_h * 0.4)
    else:
        tol = 40.0

    # 先从上到下：Keynote 用 y 升序；PDF 用 -y（即 y 降序）
    if y_down:
        prelim = sorted(range(n), key=lambda i: (ys[i], xs[i]))
    else:
        prelim = sorted(range(n), key=lambda i: (-ys[i], xs[i]))

    rows: list[list[int]] = []
    for i in prelim:
        if not rows:
            rows.append([i])
            continue
        anchor_y = ys[rows[-1][0]]
        if abs(ys[i] - anchor_y) <= tol:
            rows[-1].append(i)
        else:
            rows.append([i])

    out: list[int] = []
    for row in rows:
        row.sort(key=lambda i: xs[i])
        out.extend(row)
    return out


def sort_keynote_slots_reading_order(slots: list[KeynoteSlot]) -> list[KeynoteSlot]:
    """按页分组后，用 Y 容差做阅读顺序排序。"""
    if len(slots) <= 1:
        return slots
    by_page: dict[int, list[KeynoteSlot]] = {}
    for s in slots:
        by_page.setdefault(s.page_index, []).append(s)
    ordered: list[KeynoteSlot] = []
    for page in sorted(by_page):
        group = by_page[page]
        idx = sort_reading_order_indices(
            [s.cy for s in group],
            [s.cx for s in group],
            [s.h for s in group],
            y_down=True,
        )
        ordered.extend(group[i] for i in idx)
    return ordered


def _as_float(v) -> float:
    try:
        return float(v)
    except Exception:
        return float(v.get_object())  # type: ignore[union-attr]


_IDENTITY_CM = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)


def _mat_mul(m1: tuple[float, ...], m2: tuple[float, ...]) -> tuple[float, ...]:
    """PDF CTM 乘：先应用 m2，再应用 m1（与 PDF cm 语义一致）。"""
    a1, b1, c1, d1, e1, f1 = m1
    a2, b2, c2, d2, e2, f2 = m2
    return (
        a1 * a2 + c1 * b2,
        b1 * a2 + d1 * b2,
        a1 * c2 + c1 * d2,
        b1 * c2 + d1 * d2,
        a1 * e2 + c1 * f2 + e1,
        b1 * e2 + d1 * f2 + f1,
    )


def _cm_aabb(cm: tuple[float, ...]) -> tuple[float, float, float, float]:
    """图像单位方块 [0,1]x[0,1] 经 cm 变换后的轴对齐包围盒 (x,y,w,h)。"""
    a, b, c, d, e, f = cm
    xs = [e, a + e, c + e, a + c + e]
    ys = [f, b + f, d + f, b + d + f]
    x0, x1 = min(xs), max(xs)
    y0, y1 = min(ys), max(ys)
    return x0, y0, max(x1 - x0, 1e-6), max(y1 - y0, 1e-6)


def _is_image_xobject(page, name: str) -> bool:
    """判断 Do 的目标是否为图像（兼容不以 Im 命名的对象）。"""
    try:
        from pypdf.generic import NameObject

        resources = page.get("/Resources")
        if resources is None:
            return "Im" in name
        xobjects = resources.get("/XObject")
        if xobjects is None:
            return "Im" in name
        xobjects = xobjects.get_object()
        key = NameObject(name if name.startswith("/") else f"/{name}")
        if key not in xobjects:
            return "Im" in name
        obj = xobjects[key].get_object()
        return str(obj.get("/Subtype", "")) == "/Image"
    except Exception:
        return "Im" in name


def parse_drawn_images(pdf_path: Path) -> list[DrawnImage]:
    from pypdf import PdfReader
    from pypdf.generic import ContentStream

    reader = PdfReader(str(pdf_path), strict=False)
    results: list[DrawnImage] = []

    for page_index, page in enumerate(reader.pages):
        mediabox = page.mediabox
        page_width = float(mediabox.right) - float(mediabox.left)
        page_height = float(mediabox.top) - float(mediabox.bottom)
        contents = page.get("/Contents")
        if contents is None:
            continue
        ops = ContentStream(contents, reader).operations

        ctm = _IDENTITY_CM
        stack: list[tuple[tuple[float, ...], tuple[float, ...] | None]] = []
        last_re = None
        clip_re = None  # 用户空间中的轴对齐裁切框

        for operands, operator in ops:
            op = operator if isinstance(operator, bytes) else bytes(str(operator), "ascii")
            if op == b"q":
                stack.append((ctm, clip_re))
            elif op == b"Q":
                if stack:
                    ctm, clip_re = stack.pop()
                else:
                    ctm, clip_re = _IDENTITY_CM, None
            elif op == b"re" and len(operands) >= 4:
                last_re = tuple(_as_float(operands[i]) for i in range(4))
            elif op in (b"W", b"W*"):
                if last_re is not None:
                    # re 在当前 CTM 用户空间；变换到页面空间再取 AABB
                    rx, ry, rw, rh = last_re
                    corners = [
                        (rx, ry),
                        (rx + rw, ry),
                        (rx, ry + rh),
                        (rx + rw, ry + rh),
                    ]
                    a, b, c, d, e, f = ctm
                    xs, ys = [], []
                    for x, y in corners:
                        xs.append(a * x + c * y + e)
                        ys.append(b * x + d * y + f)
                    x0, x1 = min(xs), max(xs)
                    y0, y1 = min(ys), max(ys)
                    clip_re = (x0, y0, x1 - x0, y1 - y0)
            elif op == b"cm" and len(operands) >= 6:
                new_cm = tuple(_as_float(operands[i]) for i in range(6))
                ctm = _mat_mul(ctm, new_cm)
            elif op == b"Do" and operands:
                name = str(operands[0])
                if not name.startswith("/"):
                    name = "/" + name
                if not _is_image_xobject(page, name):
                    continue

                a, b, c, d, e, f = ctm
                # 无显式裁切时，用变换后图像 AABB 作为可见框（旋转/放大常见）
                if clip_re is None:
                    use_clip = _cm_aabb(ctm)
                else:
                    use_clip = clip_re

                cw, ch = float(use_clip[2]), float(use_clip[3])
                if cw < 4 or ch < 4:
                    continue

                rotated = abs(b) > 0.01 or abs(c) > 0.01
                scale_x = (a * a + b * b) ** 0.5
                scale_y = (c * c + d * d) ** 0.5
                # 仅跳过「明显整页背景」；大旋转/大缩放的画稿裁切框可能很大，不能丢
                looks_fullpage = (
                    cw > page_width * 0.95
                    and ch > page_height * 0.95
                    and not rotated
                    and scale_x > page_width * 0.9
                    and scale_y > page_height * 0.9
                )
                if looks_fullpage:
                    continue

                results.append(
                    DrawnImage(
                        page_index=page_index,
                        page_height=page_height,
                        page_width=page_width,
                        clip_x=float(use_clip[0]),
                        clip_y=float(use_clip[1]),
                        clip_w=cw,
                        clip_h=ch,
                        place_x=e,
                        place_y=f,
                        drawn_w=a,
                        drawn_h=d,
                        skew_b=b,
                        skew_c=c,
                        xobject_name=name,
                    )
                )

    # 无 Keynote 槽位时的回退：可见框中心 + 同行 Y 容差
    return sort_drawn_reading_order(results)


def _visible_center(im: DrawnImage) -> tuple[float, float]:
    """幻灯片上看得见的画面中心（PDF 裁切框中心，原点左下）。"""
    return (im.clip_x + im.clip_w * 0.5, im.clip_y + im.clip_h * 0.5)


def sort_drawn_reading_order(drawn_list: list[DrawnImage]) -> list[DrawnImage]:
    if len(drawn_list) <= 1:
        return drawn_list
    by_page: dict[int, list[DrawnImage]] = {}
    for im in drawn_list:
        by_page.setdefault(im.page_index, []).append(im)
    ordered: list[DrawnImage] = []
    for page in sorted(by_page):
        group = by_page[page]
        centers = [_visible_center(im) for im in group]
        idx = sort_reading_order_indices(
            [c[1] for c in centers],
            [c[0] for c in centers],
            [im.clip_h for im in group],
            y_down=False,  # PDF：y 大 = 靠上，先排上面一行
        )
        ordered.extend(group[i] for i in idx)
    return ordered


def _slot_rect_pdf(
    slot: KeynoteSlot, page_w: float, page_h: float, slide_w: float, slide_h: float
) -> tuple[float, float, float, float]:
    """Keynote 可见框 → PDF 坐标：(x, y, w, h)，原点左下。"""
    sx = page_w / slide_w if slide_w > 1e-6 else 1.0
    sy = page_h / slide_h if slide_h > 1e-6 else 1.0
    tw, th = slot.w * sx, slot.h * sy
    # Keynote：中心 (cx,cy) 相对左上；PDF：底边 y
    x = (slot.cx - slot.w * 0.5) * sx
    y = page_h - (slot.cy + slot.h * 0.5) * sy
    return x, y, tw, th


def _aabb_iou(
    ax: float, ay: float, aw: float, ah: float,
    bx: float, by: float, bw: float, bh: float,
) -> float:
    x0, y0 = max(ax, bx), max(ay, by)
    x1, y1 = min(ax + aw, bx + bw), min(ay + ah, by + bh)
    if x1 <= x0 or y1 <= y0:
        return 0.0
    inter = (x1 - x0) * (y1 - y0)
    union = aw * ah + bw * bh - inter
    return inter / union if union > 1e-9 else 0.0


def _rotation_deg(im: DrawnImage) -> float:
    """由 CTM 第一列估计旋转角（度），归一化到 (-180, 180]。"""
    a = math.degrees(math.atan2(im.skew_b, im.drawn_w))
    return (a + 180.0) % 360.0 - 180.0


def _axis_tilt_deg(im: DrawnImage) -> float:
    """相对水平/垂直轴的倾斜角（0–45°）。

    Keynote/PDF 里常见 180° 翻转（drawn_w 为负），这仍是轴对齐，可以正常裁切；
    只有明显斜放才需要黑块占位。
    """
    a = abs(_rotation_deg(im)) % 90.0
    return min(a, 90.0 - a)


def _magnification(im: DrawnImage) -> float:
    """整图在页面上的尺寸相对可见裁切框的放大倍数。"""
    img_w = math.hypot(im.drawn_w, im.skew_b)
    img_h = math.hypot(im.skew_c, im.drawn_h)
    cw, ch = max(im.clip_w, 1e-6), max(im.clip_h, 1e-6)
    return max(img_w / cw, img_h / ch)


def should_black_placeholder(im: DrawnImage) -> bool:
    """放大 >4 倍，或相对轴倾斜 >45° → 黑色占位。

    注意：180° 翻转的倾斜为 0，不会进黑块。
    """
    if _magnification(im) > _ZOOM_THRESHOLD:
        return True
    return _axis_tilt_deg(im) >= _ROTATION_LIMIT_DEG


def _clip_oversized_for_slot(
    im: DrawnImage, slot: KeynoteSlot, slide_w: float, slide_h: float
) -> bool:
    _, _, tw, th = _slot_rect_pdf(
        slot, im.page_width, im.page_height, slide_w, slide_h
    )
    slot_area = max(tw * th, 1.0)
    clip_area = max(im.clip_w * im.clip_h, 1.0)
    return clip_area > 2.5 * slot_area


def apply_slot_clip(
    im: DrawnImage, slot: KeynoteSlot, slide_w: float, slide_h: float
) -> DrawnImage:
    """用 Keynote 格子尺寸覆盖 PDF 裁切框。

    Keynote 导出的 PDF 里，有些图会带上整页裁切框；按整页去裁会得到完整原图。
    格子宽高才是幻灯片上看得见的画面。
    """
    sx, sy, sw, sh = _slot_rect_pdf(
        slot, im.page_width, im.page_height, slide_w, slide_h
    )
    return replace(im, clip_x=sx, clip_y=sy, clip_w=sw, clip_h=sh)


def _normal_match_quality(
    im: DrawnImage, slot: KeynoteSlot, slide_w: float, slide_h: float
) -> tuple[bool, float]:
    """正常图是否够格进该槽；返回 (可匹配, 分数越小越好)。"""
    sx, sy, tw, th = _slot_rect_pdf(
        slot, im.page_width, im.page_height, slide_w, slide_h
    )
    tcx, tcy = sx + tw * 0.5, sy + th * 0.5
    pcx, pcy = _visible_center(im)
    iou = _aabb_iou(sx, sy, tw, th, im.clip_x, im.clip_y, im.clip_w, im.clip_h)
    dist = math.hypot(pcx - tcx, pcy - tcy)
    slot_span = max(math.hypot(tw, th), 1.0)
    # 必须明显落在该格：IoU 够，或中心距不超过约半格
    ok = iou >= 0.2 or dist <= 0.55 * max(tw, th)
    if im.page_index != slot.page_index:
        ok = False
    score = -1.0e6 * iou + dist * dist + (0 if ok else 1.0e12)
    return ok, score


def order_drawn_by_keynote_slots(
    drawn_list: list[DrawnImage],
    slots: list[KeynoteSlot],
    slide_w: float,
    slide_h: float,
) -> list[DrawnImage | None]:
    """按 Keynote 可见中心阅读顺序匹配；正常图仅在「落在该格」时占用，极端图填空槽。"""
    if not slots:
        return list(drawn_list)
    remaining = set(range(len(drawn_list)))
    ordered: list[DrawnImage | None] = [None] * len(slots)

    def score_extreme(im: DrawnImage, slot: KeynoteSlot) -> float:
        sx, sy, tw, th = _slot_rect_pdf(
            slot, im.page_width, im.page_height, slide_w, slide_h
        )
        tcx, tcy = sx + tw * 0.5, sy + th * 0.5
        if _clip_oversized_for_slot(im, slot, slide_w, slide_h):
            pcx = im.place_x + 0.5 * im.drawn_w + 0.5 * im.skew_c
            pcy = im.place_y + 0.5 * im.skew_b + 0.5 * im.drawn_h
        else:
            pcx, pcy = _visible_center(im)
        page_pen = 0.0 if im.page_index == slot.page_index else 1.0e12
        return page_pen + (pcx - tcx) ** 2 + (pcy - tcy) ** 2

    normal_idx = {i for i in remaining if not should_black_placeholder(drawn_list[i])}
    extreme_idx = remaining - normal_idx

    # 全局贪心：只把「够格」的正常图配到最近格，避免邻格被顺位抢走、极端图掉到页末
    pairs: list[tuple[float, int, int]] = []
    for si, slot in enumerate(slots):
        for i in normal_idx:
            ok, score = _normal_match_quality(
                drawn_list[i], slot, slide_w, slide_h
            )
            if ok:
                pairs.append((score, si, i))
    pairs.sort(key=lambda t: t[0])
    used_slots: set[int] = set()
    used_imgs: set[int] = set()
    for _score, si, i in pairs:
        if si in used_slots or i in used_imgs:
            continue
        used_slots.add(si)
        used_imgs.add(i)
        normal_idx.discard(i)
        remaining.discard(i)
        ordered[si] = drawn_list[i]

    # 极端图填空槽（保持 Keynote 格位）
    for si, slot in enumerate(slots):
        if ordered[si] is not None:
            continue
        best_i: int | None = None
        best_d = float("inf")
        for i in extreme_idx:
            d = score_extreme(drawn_list[i], slot)
            if d < best_d:
                best_d = d
                best_i = i
        if best_i is None:
            for i in remaining:
                d = score_extreme(drawn_list[i], slot)
                if d < best_d:
                    best_d = d
                    best_i = i
        if best_i is None:
            continue
        extreme_idx.discard(best_i)
        remaining.discard(best_i)
        ordered[si] = drawn_list[best_i]

    return ordered


def make_black_placeholder(
    slot: KeynoteSlot,
    page_w: float,
    page_h: float,
    slide_w: float,
    slide_h: float,
) -> Image.Image:
    """按幻灯片可见框比例生成黑色色块。"""
    _, _, tw, th = _slot_rect_pdf(slot, page_w, page_h, slide_w, slide_h)
    # ≈2 px/pt，与常见裁切输出量级接近
    w = max(64, int(round(tw * 2)))
    h = max(64, int(round(th * 2)))
    return Image.new("RGB", (w, h), (0, 0, 0))


def _xobject_to_pil(page, name: str) -> Image.Image:
    from pypdf.generic import NameObject

    resources = page.get("/Resources")
    if resources is None:
        raise RuntimeError("PDF 页缺少 Resources")
    xobjects = resources.get("/XObject")
    if xobjects is None:
        raise RuntimeError("PDF 页缺少 XObject")
    xobjects = xobjects.get_object()
    key = NameObject(name if name.startswith("/") else f"/{name}")
    if key not in xobjects:
        raise RuntimeError(f"找不到图像对象 {name}")
    obj = xobjects[key].get_object()

    width = int(obj.get("/Width"))
    height = int(obj.get("/Height"))
    data = obj.get_data()
    color_space = obj.get("/ColorSpace")
    cs_name = str(color_space) if color_space is not None else "/DeviceRGB"
    filter_ = obj.get("/Filter")
    filter_name = str(filter_) if filter_ is not None else ""

    if "DCT" in filter_name or (len(data) >= 2 and data[:2] == b"\xff\xd8"):
        im = Image.open(io.BytesIO(data))
        im.load()
        return im.convert("RGBA")

    if "RGB" in cs_name:
        mode = "RGB"
    elif "Gray" in cs_name:
        mode = "L"
    elif "CMYK" in cs_name:
        mode = "CMYK"
    else:
        mode = "RGB"

    try:
        im = Image.frombytes(mode, (width, height), data)
    except Exception:
        im = Image.open(io.BytesIO(data))
        im.load()
    if im.mode == "CMYK":
        im = im.convert("RGB")
    return im.convert("RGBA")


def _center_cover_crop(im: Image.Image, target_aspect: float) -> Image.Image:
    iw, ih = im.size
    src_aspect = iw / max(ih, 1)
    if abs(src_aspect - target_aspect) < 0.01:
        return im
    if src_aspect > target_aspect:
        new_w = int(round(ih * target_aspect))
        left = (iw - new_w) // 2
        return im.crop((left, 0, left + new_w, ih))
    new_h = int(round(iw / target_aspect))
    top = (ih - new_h) // 2
    return im.crop((0, top, iw, top + new_h))


def crop_visible(im: Image.Image, drawn: DrawnImage) -> Image.Image:
    """按 PDF 裁切框与完整 CTM，从原图像素裁出可见区域（支持旋转/大缩放）。"""
    iw, ih = im.size
    a, b, c, d = drawn.drawn_w, drawn.skew_b, drawn.skew_c, drawn.drawn_h
    e, f = drawn.place_x, drawn.place_y
    det = a * d - b * c
    if abs(det) < 1e-9:
        return _center_cover_crop(im, drawn.clip_w / max(drawn.clip_h, 1e-6))

    # 将页面空间裁切框四角逆变换到图像 UV（PDF：v 向上；PIL：y 向下）
    corners = [
        (drawn.clip_x, drawn.clip_y),
        (drawn.clip_x + drawn.clip_w, drawn.clip_y),
        (drawn.clip_x, drawn.clip_y + drawn.clip_h),
        (drawn.clip_x + drawn.clip_w, drawn.clip_y + drawn.clip_h),
    ]
    us: list[float] = []
    vs: list[float] = []
    for x, y in corners:
        u = (d * (x - e) - c * (y - f)) / det
        v = (-b * (x - e) + a * (y - f)) / det
        us.append(u)
        vs.append(v)

    u0, u1 = min(us), max(us)
    v0, v1 = min(vs), max(vs)
    # 与单位图像相交；放大很凶时裁切框可能只覆盖局部
    u0, u1 = max(0.0, min(1.0, u0)), max(0.0, min(1.0, u1))
    v0, v1 = max(0.0, min(1.0, v0)), max(0.0, min(1.0, v1))
    if u1 - u0 < 1e-6 or v1 - v0 < 1e-6:
        return _center_cover_crop(im, drawn.clip_w / max(drawn.clip_h, 1e-6))

    left = int(round(u0 * iw))
    right = int(round(u1 * iw))
    top = int(round((1.0 - v1) * ih))
    bottom = int(round((1.0 - v0) * ih))

    left = max(0, min(iw, left))
    right = max(0, min(iw, right))
    top = max(0, min(ih, top))
    bottom = max(0, min(ih, bottom))
    if right - left < 1 or bottom - top < 1:
        return im
    return im.crop((left, top, right, bottom))


def extract_cropped(key_path: Path, out_dir: Path, index_spec: str = "") -> int:
    from extract_indices import parse_index_spec

    _ensure_pypdf()
    from pypdf import PdfReader

    want_list = parse_index_spec(index_spec)
    want = set(want_list) if want_list is not None else None

    out_dir.mkdir(parents=True, exist_ok=True)
    for old in out_dir.glob("*.png"):
        old.unlink()

    tmp_dir = Path(tempfile.mkdtemp(prefix="keynote_crop_"))
    pdf_path = tmp_dir / "export.pdf"
    try:
        print(
            "正在通过 Keynote 读取画面位置并导出临时 PDF（不改写原文件）…",
            flush=True,
        )
        slide_w, slide_h, slots = export_keynote_pdf_and_slots(key_path, pdf_path)
        print("正在按幻灯片可见区域裁切原图像素…", flush=True)

        drawn_list = parse_drawn_images(pdf_path)
        if not drawn_list:
            raise RuntimeError("PDF 中没有解析到可裁切的图片。")

        # Keynote 与 PDF 点阵通常 1:1；若文档尺寸异常则回退到 PDF 页尺寸
        if slide_w < 1 or slide_h < 1:
            slide_w = drawn_list[0].page_width
            slide_h = drawn_list[0].page_height

        # 顺序以 Keynote「所见画面中心」为准；极端变换后匹配并可用黑块占位
        ordered = order_drawn_by_keynote_slots(
            drawn_list, slots, slide_w, slide_h
        )
        matched = sum(1 for d in ordered if d is not None)
        if matched < 1 and not slots:
            raise RuntimeError("没有可导出的图片。")

        total = len(slots)
        if want is not None and max(want) > total:
            raise RuntimeError(f"序号超出范围：文档共 {total} 张，请求了 {max(want)}。")

        reader = PdfReader(str(pdf_path), strict=False)
        saved = 0
        black_n = 0
        for order_i, (slot, drawn) in enumerate(zip(slots, ordered), 1):
            if want is not None and order_i not in want:
                continue

            # 始终用 Keynote 格子作可见裁切框，避免 PDF 整页 clip 导致「未裁切」
            if drawn is not None:
                drawn = apply_slot_clip(drawn, slot, slide_w, slide_h)

            use_black = drawn is None or should_black_placeholder(drawn)
            if use_black:
                page_w = drawn.page_width if drawn is not None else slide_w
                page_h = drawn.page_height if drawn is not None else slide_h
                out_im = make_black_placeholder(
                    slot, page_w, page_h, slide_w, slide_h
                )
                if drawn is None:
                    reason = "未匹配"
                elif _magnification(drawn) > _ZOOM_THRESHOLD:
                    reason = f"放大{_magnification(drawn):.1f}x"
                else:
                    reason = f"倾斜{_axis_tilt_deg(drawn):.0f}°>45°"
                black_n += 1
                note = f"黑块占位（{reason}）"
            else:
                page = reader.pages[drawn.page_index]
                pil = _xobject_to_pil(page, drawn.xobject_name)
                cropped = crop_visible(pil, drawn)
                if cropped.mode == "RGBA":
                    bg = Image.new("RGB", cropped.size, (255, 255, 255))
                    bg.paste(cropped, mask=cropped.split()[-1])
                    cropped = bg
                elif cropped.mode != "RGB":
                    cropped = cropped.convert("RGB")
                out_im = cropped
                note = "裁切"

            dest = out_dir / f"{order_i}.png"
            out_im.save(dest, format="PNG", optimize=True)
            saved += 1
            print(
                f"  已保存 {dest.name} ({out_im.size[0]}x{out_im.size[1]}) [{note}]",
                flush=True,
            )

        if black_n:
            print(f"其中 {black_n} 张因大旋转/大放大已用黑色色块代替。", flush=True)
        return saved
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


def main() -> None:
    if len(sys.argv) not in (3, 4):
        print(
            "用法: extract_cropped_from_keynote.py <file.key> <画稿目录> [序号规格]",
            file=sys.stderr,
        )
        raise SystemExit(2)
    index_spec = sys.argv[3] if len(sys.argv) >= 4 else ""
    n = extract_cropped(Path(sys.argv[1]), Path(sys.argv[2]), index_spec)
    print(f"完成：已按裁切可见区域导出 {n} 张 PNG 到 {sys.argv[2]}")


if __name__ == "__main__":
    main()
