"""
Keynote 填充：默认在 Keynote 内直接替换画稿/文字，保留模版比例与边框。
不经「导出 PPTX」桥接（该步骤会破坏 Mobil 模版画框与描边）。
仅当用户上传 bundled PPTX 模版时才走 python-pptx 填充。
"""
from __future__ import annotations

import re
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

from backend.fillers.keynote_text_style import (
    keynote_regular_font_handler_applescript,
    keynote_text_fill_applescript,
)
from backend.parsers.text_style import DESC_FONT_SIZE_PT
from backend.models import FillResult, Shot, StoryboardHeader
from backend.parsers.header_meta import (
    keynote_fill_header_table_lines,
    keynote_header_handlers_applescript,
    keynote_header_value_lines,
)
from backend.parsers.grid_layout import PER_PAGE, required_pages
from backend.parsers.shot_text import (
    apply_text_to_template_cell,
    template_cell_is_vo_only,
)

def _escape_applescript_string(s: str) -> str:
    return s.replace("\\", "\\\\").replace('"', '\\"')


@dataclass
class _ImageRef:
    page: int
    group: int  # 0 = slide 顶层
    index: int
    x: float
    y: float
    width: float | None = None
    height: float | None = None
    stroke_width: float | None = None


@dataclass
class _TextRef:
    page: int
    group_path: tuple[int, ...]
    index: int
    x: float
    y: float
    kind: str = "text"
    content: str = ""

    @property
    def group(self) -> int:
        return self.group_path[0] if len(self.group_path) == 1 else 0


_IMG_LINE = re.compile(
    r"^(\d+):(I|G):(\d+)(?::(\d+))?,\s*"
    r"([+-]?\d+(?:\.\d+)?),\s*([+-]?\d+(?:\.\d+)?)"
    r"(?:,\s*([+-]?\d+(?:\.\d+)?),\s*([+-]?\d+(?:\.\d+)?)"
    r"(?:,\s*([+-]?\d+(?:\.\d+)?))?)?\s*$"
)
_TEXT_LINE = re.compile(
    r"^(\d+):(TG|T|S|SG|SGP|TGP):(\d+(?:\.\d+)*|\d+)(?::(\d+))?,\s*"
    r"([+-]?\d+(?:\.\d+)?),\s*([+-]?\d+(?:\.\d+)?)"
    r"(?:\|(.*))?\s*$",
    re.DOTALL,
)
# 同一行 Y 容差（约 0.4 英寸）
_ROW_Y_GAP = 360000


def _parse_scan_output(
    raw: str,
) -> tuple[list[_ImageRef], dict[int, list[_TextRef]]]:
    images: list[_ImageRef] = []
    texts_by_page: dict[int, list[_TextRef]] = {}
    for line in raw.strip().splitlines():
        line = line.strip()
        if not line:
            continue
        m_img = _IMG_LINE.match(line)
        if m_img:
            page = int(m_img.group(1))
            kind = m_img.group(2)
            id_part = m_img.group(3)
            n2 = m_img.group(4)
            x, y = float(m_img.group(5)), float(m_img.group(6))
            w = float(m_img.group(7)) if m_img.group(7) else None
            h = float(m_img.group(8)) if m_img.group(8) else None
            sw = float(m_img.group(9)) if m_img.group(9) else None
            try:
                if kind == "G":
                    group = int(id_part)
                    img_idx = int(n2) if n2 is not None else 1
                    images.append(_ImageRef(page, group, img_idx, x, y, w, h, sw))
                elif kind == "I":
                    images.append(_ImageRef(page, 0, int(id_part), x, y, w, h, sw))
            except (ValueError, TypeError):
                pass
            continue

        m_txt = _TEXT_LINE.match(line)
        if not m_txt:
            continue
        page = int(m_txt.group(1))
        kind = m_txt.group(2)
        id_part = m_txt.group(3)
        n2 = m_txt.group(4)
        x, y = float(m_txt.group(5)), float(m_txt.group(6))
        content = (m_txt.group(7) or "").strip()
        try:
            if kind == "T":
                ref = _TextRef(page, (), int(id_part), x, y, "text", content)
            elif kind == "TG":
                ref = _TextRef(page, (int(id_part),), int(n2), x, y, "text", content)
            elif kind == "TGP":
                gpath = tuple(int(p) for p in id_part.split("."))
                ref = _TextRef(page, gpath, int(n2), x, y, "text", content)
            elif kind == "S":
                ref = _TextRef(page, (), int(id_part), x, y, "shape", content)
            elif kind == "SG":
                ref = _TextRef(page, (int(id_part),), int(n2), x, y, "shape", content)
            elif kind == "SGP":
                gpath = tuple(int(p) for p in id_part.split("."))
                ref = _TextRef(page, gpath, int(n2), x, y, "shape", content)
            else:
                continue
            texts_by_page.setdefault(page, []).append(ref)
        except (ValueError, TypeError):
            continue

    return images, texts_by_page


def _sort_images_grid(refs: list[_ImageRef]) -> list[_ImageRef]:
    return sorted(refs, key=lambda r: (r.y, r.x))


def _sort_text_refs(refs: list[_TextRef]) -> list[_TextRef]:
    return sorted(refs, key=lambda r: (r.y, r.x))


def _dedupe_text_refs(refs: list[_TextRef]) -> list[_TextRef]:
    """仅去掉完全同坐标的重复扫描结果。"""
    seen: set[tuple[int, int, str]] = set()
    out: list[_TextRef] = []
    for ref in _sort_text_refs(refs):
        key = (int(ref.x), int(ref.y), ref.kind)
        if key in seen:
            continue
        seen.add(key)
        out.append(ref)
    return out


def _page_cell_images(refs: list[_ImageRef]) -> list[_ImageRef]:
    """优先使用分组内画稿（与 Mobil 模版一致），每页最多 8 格。"""
    grouped = [r for r in refs if r.group > 0]
    use = grouped if len(grouped) >= min(4, len(refs) // 2) else refs
    return _sort_images_grid(use)[:PER_PAGE]


def _cluster_text_rows(texts: list[_TextRef]) -> list[list[_TextRef]]:
    if not texts:
        return []
    ordered = _sort_text_refs(texts)
    rows: list[list[_TextRef]] = [[ordered[0]]]
    for t in ordered[1:]:
        if t.y - rows[-1][0].y <= _ROW_Y_GAP:
            rows[-1].append(t)
        else:
            rows.append([t])
    return rows


def _shot_description_texts(texts: list[_TextRef]) -> list[_TextRef]:
    """取 Shot/描述行（跳过纯 VO 行）。"""
    non_vo = [t for t in texts if not template_cell_is_vo_only(t.content)]
    if len(non_vo) >= 4:
        return sorted(non_vo, key=lambda t: (t.y, t.x))
    rows = _cluster_text_rows(texts)
    if len(rows) >= 2 and len(rows[-1]) >= 4:
        return sorted(rows[-1], key=lambda t: t.x)
    if len(rows) == 1:
        return sorted(rows[0], key=lambda t: t.x)
    return sorted(texts, key=lambda t: (t.y, t.x))


def _pair_shot_text_to_images(
    images: list[_ImageRef], texts: list[_TextRef]
) -> list[_TextRef | None]:
    """按列（X）将描述框与画稿一一配对，与 PPTX 模版 VO/Shot 双行逻辑一致。"""
    imgs = _sort_images_grid(images)[:PER_PAGE]
    shot_texts = _shot_description_texts(texts)
    used: set[int] = set()
    paired: list[_TextRef | None] = []
    for img in imgs:
        best_i: int | None = None
        best_dx: float | None = None
        for i, t in enumerate(shot_texts):
            if i in used:
                continue
            dx = abs(t.x - img.x)
            if best_dx is None or dx < best_dx:
                best_dx = dx
                best_i = i
        if best_i is not None:
            used.add(best_i)
            paired.append(shot_texts[best_i])
        else:
            paired.append(None)
    return paired


def _container_chain(group_path: tuple[int, ...]) -> str:
    if not group_path:
        return ""
    return " of ".join(f"group {g}" for g in reversed(group_path)) + " of "


def _scan_has_enough_images(image_orders: dict[int, list[_ImageRef]], pages: int) -> bool:
    total = sum(len(v) for v in image_orders.values())
    return total >= min(4, pages * 4)


def _escape_scan_text(s: str) -> str:
    return s.replace("\\", "\\\\").replace("|", "/").replace("\n", " ").replace("\r", "")[:200]


def _build_scan_applescript(template_path: Path, num_pages: int, *, scan_fonts: bool = True) -> str:
    path = _escape_applescript_string(str(template_path.resolve()))
    font_handlers = ""
    if scan_fonts:
        font_handlers = """
    global out

    on appendStyleLine(pg, kindTag, idStr, role, fName, fSize, fBold)
        global out
        set boldFlag to "0"
        if fBold then set boldFlag to "1"
        set fn to my escapeScanText(fName as text)
        set out to out & pg & ":TF:" & kindTag & ":" & idStr & "|" & role & "|" & fn & "|" & fSize & "|" & boldFlag & linefeed
    end appendStyleLine

    on scanFontsInContext(pg, kindTag, idStr, objRef)
        global out
        try
            set tText to object text of objRef
            if tText is missing value or tText is "" then return
            set charIdx to 1
            set AppleScript's text item delimiters to linefeed
            set paraList to paragraphs of tText
            set AppleScript's text item delimiters to ""
            repeat with paraText in paraList
                set p to paraText as text
                if p is not "" then
                    set f to font of character charIdx of objRef
                    set fs to size of character charIdx of objRef
                    set fb to bold of character charIdx of objRef
                    if (p contains "VO") and (p does not contain "Shot") then
                    else if p begins with "Shot" then
                        my appendStyleLine(pg, kindTag, idStr, "shot", f, fs, fb)
                        set colonPos to offset of ":" in p
                        if colonPos > 0 and colonPos < (length of p) then
                            set dIdx to charIdx + colonPos
                            if dIdx < (charIdx + (length of p)) then
                                set df to font of character dIdx of objRef
                                set dfs to size of character dIdx of objRef
                                set dfb to bold of character dIdx of objRef
                                my appendStyleLine(pg, kindTag, idStr, "desc", df, dfs, dfb)
                            end if
                        end if
                    else
                        my appendStyleLine(pg, kindTag, idStr, "desc", f, fs, fb)
                    end if
                    set charIdx to charIdx + (length of p) + 1
                else
                    set charIdx to charIdx + 1
                end if
            end repeat
        end try
    end scanFontsInContext
"""
    scan_t = (
        """
                        set scanRef to text item i
                        my scanFontsInContext(p, "T", (i as text), scanRef)"""
        if scan_fonts
        else ""
    )
    scan_s = (
        """
                        set scanRef to shape i
                        my scanFontsInContext(p, "S", (i as text), scanRef)"""
        if scan_fonts
        else ""
    )
    scan_tg = (
        """
                                set scanRef to text item i
                                my scanFontsInContext(p, "TG", (g1 as text) & ":" & (i as text), scanRef)"""
        if scan_fonts
        else ""
    )
    scan_sg = (
        """
                                set scanRef to shape i
                                my scanFontsInContext(p, "SG", (g1 as text) & ":" & (i as text), scanRef)"""
        if scan_fonts
        else ""
    )
    scan_tgp = (
        """
                                        set scanRef to text item i
                                        my scanFontsInContext(p, "TGP", (g1 as text) & "." & (g2 as text) & ":" & (i as text), scanRef)"""
        if scan_fonts
        else ""
    )
    scan_sgp = (
        """
                                        set scanRef to shape i
                                        my scanFontsInContext(p, "SGP", (g1 as text) & "." & (g2 as text) & ":" & (i as text), scanRef)"""
        if scan_fonts
        else ""
    )
    global_decl = "    global out\n" if scan_fonts else ""
    return f'''
    on escapeScanText(t)
        if t is missing value then return ""
        try
            if (count of t) is 0 then return ""
        end try
        set t to t as text
        if (length of t) > 200 then set t to text 1 thru 200 of t
        set t to my replaceChars(t, "|", "/")
        set t to my replaceChars(t, return, " ")
        set t to my replaceChars(t, linefeed, " ")
        return t
    end escapeScanText

    on replaceChars(theText, findStr, replaceStr)
        set AppleScript's text item delimiters to findStr
        set theItems to every text item of theText
        set AppleScript's text item delimiters to replaceStr
        set theText to theItems as string
        set AppleScript's text item delimiters to ""
        return theText
    end replaceChars
{font_handlers}
{global_decl}    set out to ""
    tell application "Keynote"
        set docRef to open POSIX file "{path}"
        delay 0.5
        repeat with p from 1 to {num_pages}
            tell slide p of docRef
                repeat with i from 1 to (count of images)
                    try
                        set pos to position of image i
                        set iw to width of image i
                        set ih to height of image i
                        set out to out & p & ":I:" & i & "," & (item 1 of pos) & "," & (item 2 of pos) & "," & iw & "," & ih & ",0" & linefeed
                    end try
                end repeat
                try
                    set tn to count of text items
                on error
                    set tn to 0
                end try
                repeat with i from 1 to tn
                    try
                        set pos to position of text item i
                        set txtRaw to ""
                        try
                            set txtRaw to object text of text item i
                        end try
                        set out to out & p & ":T:" & i & "," & (item 1 of pos) & "," & (item 2 of pos) & "|" & my escapeScanText(txtRaw) & linefeed{scan_t}
                    end try
                end repeat
                try
                    set sn to count of shapes
                on error
                    set sn to 0
                end try
                repeat with i from 1 to sn
                    try
                        set pos to position of shape i
                        set txtRaw to ""
                        try
                            set txtRaw to object text of shape i
                        end try
                        set out to out & p & ":S:" & i & "," & (item 1 of pos) & "," & (item 2 of pos) & "|" & my escapeScanText(txtRaw) & linefeed{scan_s}
                    end try
                end repeat
                repeat with g1 from 1 to (count of groups)
                    tell group g1
                        repeat with i from 1 to (count of images)
                            try
                                set pos to position of image i
                                set iw to width of image i
                                set ih to height of image i
                                set out to out & p & ":G:" & g1 & ":" & i & "," & (item 1 of pos) & "," & (item 2 of pos) & "," & iw & "," & ih & ",0" & linefeed
                            end try
                        end repeat
                        try
                            set tn to count of text items
                        on error
                            set tn to 0
                        end try
                        repeat with i from 1 to tn
                            try
                                set pos to position of text item i
                                set txtRaw to ""
                                try
                                    set txtRaw to object text of text item i
                                end try
                                set out to out & p & ":TG:" & g1 & ":" & i & "," & (item 1 of pos) & "," & (item 2 of pos) & "|" & my escapeScanText(txtRaw) & linefeed{scan_tg}
                            end try
                        end repeat
                        repeat with i from 1 to (count of shapes)
                            try
                                set pos to position of shape i
                                set txtRaw to ""
                                try
                                    set txtRaw to object text of shape i
                                end try
                                set out to out & p & ":SG:" & g1 & ":" & i & "," & (item 1 of pos) & "," & (item 2 of pos) & "|" & my escapeScanText(txtRaw) & linefeed{scan_sg}
                            end try
                        end repeat
                        repeat with g2 from 1 to (count of groups)
                            tell group g2
                                try
                                    set tn2 to count of text items
                                on error
                                    set tn2 to 0
                                end try
                                repeat with i from 1 to tn2
                                    try
                                        set pos to position of text item i
                                        set txtRaw to ""
                                        try
                                            set txtRaw to object text of text item i
                                        end try
                                        set out to out & p & ":TGP:" & g1 & "." & g2 & ":" & i & "," & (item 1 of pos) & "," & (item 2 of pos) & "|" & my escapeScanText(txtRaw) & linefeed{scan_tgp}
                                    end try
                                end repeat
                                repeat with i from 1 to (count of shapes)
                                    try
                                        set pos to position of shape i
                                        set txtRaw to ""
                                        try
                                            set txtRaw to object text of shape i
                                        end try
                                        set out to out & p & ":SGP:" & g1 & "." & g2 & ":" & i & "," & (item 1 of pos) & "," & (item 2 of pos) & "|" & my escapeScanText(txtRaw) & linefeed{scan_sgp}
                                    end try
                                end repeat
                            end tell
                        end repeat
                    end tell
                end repeat
            end tell
        end repeat
        close docRef saving no
    end tell
    return out
    '''


def _run_osascript(script: str, timeout: int = 120) -> subprocess.CompletedProcess:
    import os
    import signal
    import tempfile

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


def _scan_keynote_layout(
    template_path: Path, num_pages: int
) -> tuple[dict[int, list[_ImageRef]], dict[int, list[_TextRef]], list[str]]:
    scan_warnings: list[str] = []
    # 字体采样需 tell text item 上下文，不能通过变量引用；扫描仅用简化脚本保证可编译。
    script = _build_scan_applescript(template_path, num_pages, scan_fonts=False)
    try:
        result = _run_osascript(script, timeout=120)
        if result.returncode != 0:
            err = (result.stderr or result.stdout or "未知错误").strip()
            scan_warnings.append(f"Keynote 扫描失败: {err}")
            if "not authorized" in err.lower() or "-1743" in err:
                scan_warnings.append(
                    "请在 系统设置 → 隐私与安全性 → 自动化 中允许终端/Python 控制 Keynote"
                )
            return {}, {}, scan_warnings
        raw = result.stdout or ""
        if not raw.strip():
            scan_warnings.append("Keynote 扫描返回为空")
            return {}, {}, scan_warnings
    except subprocess.TimeoutExpired:
        scan_warnings.append("Keynote 扫描超时")
        return {}, {}, scan_warnings
    except FileNotFoundError:
        scan_warnings.append("osascript 不可用")
        return {}, {}, scan_warnings

    all_images, texts_raw = _parse_scan_output(raw)
    by_page: dict[int, list[_ImageRef]] = {}
    for ref in all_images:
        by_page.setdefault(ref.page, []).append(ref)
    image_ordered = {p: _page_cell_images(refs) for p, refs in by_page.items()}
    text_ordered = {p: _dedupe_text_refs(items) for p, items in texts_raw.items()}
    return image_ordered, text_ordered, scan_warnings


def _image_target_lines(ref: _ImageRef, art_path: str) -> list[str]:
    """直接替换媒体文件并恢复模版扫描到的位置与尺寸（由 Keynote 保持框内比例）。"""
    img = _escape_applescript_string(art_path)
    chain = _container_chain((ref.group,) if ref.group else ())
    target = f"image {ref.index} of {chain}" if chain else f"image {ref.index}"
    lines = ["            try"]
    lines.append(f'                set file name of {target} to POSIX file "{img}" as alias')
    if ref.width and ref.height:
        lines.append(f"                set position of {target} to {{{ref.x}, {ref.y}}}")
        lines.append(f"                set width of {target} to {int(ref.width)}")
        lines.append(f"                set height of {target} to {int(ref.height)}")
    lines.append("            end try")
    return lines


def _text_target_lines(
    ref: _TextRef, fill_text: str, shot_num: int
) -> list[str]:
    chain = _container_chain(ref.group_path)
    if ref.kind == "shape":
        target = f"shape {ref.index} of {chain}" if chain else f"shape {ref.index}"
    else:
        target = (
            f"text item {ref.index} of {chain}"
            if chain
            else f"text item {ref.index}"
        )
    return keynote_text_fill_applescript(
        target,
        fill_text,
        shot_num,
        ref.content,
        _escape_applescript_string,
    )


def _fill_via_keynote_script(
    template_path: Path,
    output_path: Path,
    image_orders: dict[int, list[_ImageRef]],
    text_orders: dict[int, list[_TextRef]],
    shots: list[Shot],
    artwork_index: dict[int, Path],
    header: StoryboardHeader,
) -> FillResult:
    warnings: list[str] = []
    filled_images = 0
    filled_texts = 0
    filled_header_fields = 0
    shot_map = {s.shot_number: s for s in shots}

    tpl = _escape_applescript_string(str(template_path.resolve()))
    out = _escape_applescript_string(str(output_path.resolve()))

    lines = [
        keynote_regular_font_handler_applescript(),
        keynote_header_handlers_applescript(),
        'tell application "Keynote"',
        f'    set docRef to open POSIX file "{tpl}"',
        "    delay 0.5",
        "    tell docRef",
    ]
    lines.extend(keynote_header_value_lines(header, _escape_applescript_string))

    for page_num in sorted(image_orders.keys()):
        refs = image_orders[page_num]
        page_texts = text_orders.get(page_num, [])
        shot_texts = _shot_description_texts(page_texts)
        if len(shot_texts) < len(refs):
            warnings.append(
                f"第 {page_num} 页：扫描到 {len(shot_texts)} 个描述框，"
                f"画稿 {len(refs)} 格；部分镜头可能无法写入描述"
            )
        paired = _pair_shot_text_to_images(refs, page_texts)

        lines.append(f"        tell slide {page_num}")
        lines.extend(keynote_fill_header_table_lines())
        for cell_i, ref in enumerate(refs[:PER_PAGE]):
            shot_num = (page_num - 1) * PER_PAGE + cell_i + 1
            art = artwork_index.get(shot_num)
            if art:
                lines.extend(
                    _image_target_lines(ref, str(art.resolve()))
                )
                filled_images += 1
            else:
                warnings.append(f"shot{shot_num:02d}: 缺少画稿/占位图")

            tref = paired[cell_i] if cell_i < len(paired) else None
            if tref is None:
                continue
            body = apply_text_to_template_cell(shot_num, shot_map, tref.content)
            if body is None:
                continue
            lines.extend(_text_target_lines(tref, body, shot_num))
            filled_texts += 1

        lines.append("        end tell")

    lines.extend(
        [
            f'        save docRef in POSIX file "{out}"',
            "        close docRef saving no",
            "    end tell",
            "end tell",
        ]
    )

    try:
        result = _run_osascript("\n".join(lines), timeout=300)
        if result.returncode != 0:
            err = (result.stderr or result.stdout or "未知错误").strip()
            warnings.append(f"Keynote 填充失败: {err}")
            return FillResult(warnings=warnings, filled_image_count=0, filled_text_count=0)
        if not output_path.exists():
            warnings.append("Keynote 脚本已执行但未生成输出文件")
            return FillResult(warnings=warnings, filled_image_count=0, filled_text_count=0)
    except subprocess.TimeoutExpired:
        warnings.append("Keynote 填充超时")
        return FillResult(warnings=warnings, filled_image_count=0, filled_text_count=0)

    if any((header.client, header.title, header.spot, header.date)):
        filled_header_fields = len(image_orders) * 4

    return FillResult(
        warnings=warnings,
        filled_image_count=filled_images,
        filled_text_count=filled_texts,
        filled_header_fields=filled_header_fields,
    )


def fill_keynote(
    template_path: Path,
    shots: list[Shot],
    artwork_index: dict[int, Path],
    output_path: Path,
    header: StoryboardHeader | None = None,
) -> FillResult:
    header = header or StoryboardHeader()
    """Keynote 内直接填充 → working.key；不导出、不经过 PPTX。"""
    template_path = template_path.resolve()
    output_path = output_path.resolve()
    output_path.parent.mkdir(parents=True, exist_ok=True)

    max_shot = max(artwork_index.keys()) if artwork_index else 0
    pages = required_pages(max_shot)
    working_key = (
        output_path
        if output_path.suffix.lower() == ".key"
        else output_path.with_suffix(".key")
    )

    image_orders, text_orders, scan_warnings = _scan_keynote_layout(
        template_path, pages
    )
    warnings: list[str] = list(scan_warnings)

    if not _scan_has_enough_images(image_orders, pages):
        warnings.append(
            "无法在 Keynote 模版中定位画稿占位符。"
            "请授予 Keynote 自动化权限，并确认每格图片已设为「媒体占位符」。"
        )
        return FillResult(warnings=warnings, filled_image_count=0, filled_text_count=0)

    warnings.append(
        "已使用 Keynote 原生填充（未导出 PPTX），以保留模版画稿比例与边框。"
    )
    warnings.append(
        f"分镜描述为常规体、{DESC_FONT_SIZE_PT} 磅；镜号/正文黑色、VO 绛红（Keynote 无法脚本改页底，请使用黑底模版）。"
    )
    result = _fill_via_keynote_script(
        template_path,
        working_key,
        image_orders,
        text_orders,
        shots,
        artwork_index,
        header,
    )
    warnings.extend(result.warnings)

    if result.ok and working_key.exists() and working_key != output_path:
        shutil.copy2(working_key, output_path)

    return FillResult(
        warnings=warnings,
        filled_image_count=result.filled_image_count,
        filled_text_count=result.filled_text_count,
    )


def _export_keynote_to_pptx(key_path: Path, pptx_path: Path) -> list[str]:
    """仅供手动/调试；主流程不再调用。"""
    warnings: list[str] = []
    k = _escape_applescript_string(str(key_path.resolve()))
    p = _escape_applescript_string(str(pptx_path.resolve()))
    script = f'''
    tell application "Keynote"
        set docRef to open POSIX file "{k}"
        delay 0.5
        export docRef to POSIX file "{p}" as Microsoft PowerPoint
        close docRef saving no
    end tell
    '''
    try:
        result = _run_osascript(script, timeout=90)
        if result.returncode != 0 or not pptx_path.exists():
            err = (result.stderr or result.stdout or "").strip()
            warnings.append(f"Keynote 导出 PPTX 失败: {err}")
    except subprocess.TimeoutExpired:
        warnings.append("Keynote 导出 PPTX 超时")
    except Exception as e:
        warnings.append(f"Keynote 导出 PPTX 异常: {e}")
    return warnings


def _save_pptx_as_keynote(pptx_path: Path, key_path: Path) -> list[str]:
    warnings: list[str] = []
    p = _escape_applescript_string(str(pptx_path.resolve()))
    k = _escape_applescript_string(str(key_path.resolve()))
    script = f'''
    tell application "Keynote"
        set docRef to open POSIX file "{p}"
        delay 0.5
        save docRef in POSIX file "{k}"
        close docRef saving no
    end tell
    '''
    try:
        result = _run_osascript(script, timeout=120)
        if result.returncode != 0 or not key_path.exists():
            err = (result.stderr or result.stdout or "").strip()
            warnings.append(f"保存为 Keynote 失败: {err}")
    except Exception as e:
        warnings.append(f"保存 Keynote 异常: {e}")
    return warnings


def export_pptx_to_keynote(pptx_path: Path, key_path: Path) -> list[str]:
    return _save_pptx_as_keynote(pptx_path.resolve(), key_path.resolve())
