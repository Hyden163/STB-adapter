#!/usr/bin/env python3
"""按文件名顺序从 .key（zip）的 Data/ 取出原图，另存为 画稿/1.png、2.png…"""

from __future__ import annotations

import re
import shutil
import subprocess
import sys
import zipfile
from collections import defaultdict
from pathlib import Path


def decode_zip_name(info: zipfile.ZipInfo) -> str:
    # iWork 常把 UTF-8 文件名误标成 CP437
    raw = info.filename.encode("cp437", errors="replace")
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        return info.filename


def build_stem_index(zf: zipfile.ZipFile) -> dict[str, list[tuple]]:
    """stem -> list of (decoded_name, zip_name, size, ext, is_small)"""
    by_stem: dict[str, list[tuple]] = defaultdict(list)
    for info in zf.infolist():
        if not info.filename.startswith("Data/") or info.is_dir():
            continue
        decoded = decode_zip_name(info)
        base = Path(decoded).name
        m = re.match(r"^(.+)-(\d+)\.([A-Za-z0-9]+)$", base)
        if m:
            stem, _did, ext = m.group(1), m.group(2), m.group(3).lower()
            is_small = "-small-" in base.lower()
            by_stem[stem].append((decoded, info.filename, info.file_size, ext, is_small))
        else:
            stem = Path(base).stem
            ext = Path(base).suffix.lstrip(".").lower()
            is_small = "-small-" in base.lower()
            by_stem[stem].append((decoded, info.filename, info.file_size, ext, is_small))
    return by_stem


def pick_candidate(
    cands: list[tuple],
    want_ext: str,
    used: set[str],
) -> tuple | None:
    unused = [c for c in cands if c[1] not in used]
    pool = unused if unused else list(cands)
    if not pool:
        return None
    # 优先：非 small、扩展名匹配、体积更大
    pool.sort(key=lambda t: (t[4], 0 if t[3] == want_ext else 1, -t[2]))
    return pool[0]


def to_png(src: Path, dest: Path) -> None:
    ext = src.suffix.lower()
    if ext == ".png":
        shutil.copy2(src, dest)
        return
    # jpeg/jpg 等：只转容器，不缩放
    result = subprocess.run(
        ["sips", "-s", "format", "png", str(src), "--out", str(dest)],
        capture_output=True,
        text=True,
    )
    if result.returncode != 0 or not dest.exists():
        raise SystemExit(
            f"无法将 {src.name} 转为 PNG（sips 退出码 {result.returncode}）：{result.stderr or result.stdout}"
        )


def _parse_want(spec: str, total: int) -> set[int] | None:
    from extract_indices import parse_index_spec

    want = parse_index_spec(spec)
    if want is None:
        return None
    if want[-1] > total:
        raise SystemExit(f"序号超出范围：文档共 {total} 张，请求了 {want[-1]}。")
    return set(want)


def extract(
    key_path: Path,
    order_path: Path,
    out_dir: Path,
    index_spec: str = "",
) -> int:
    names = [ln.strip() for ln in order_path.read_text(encoding="utf-8").splitlines() if ln.strip()]
    if not names:
        raise SystemExit("顺序文件为空，没有可提取的图片。")

    want = _parse_want(index_spec, len(names))

    out_dir.mkdir(parents=True, exist_ok=True)
    for old in out_dir.glob("*.png"):
        old.unlink()

    used: set[str] = set()
    count = 0
    # 临时目录放在输出目录旁，避免系统 Temp 权限问题
    tmp_dir = out_dir / ".extract_tmp"
    if tmp_dir.exists():
        shutil.rmtree(tmp_dir)
    tmp_dir.mkdir(parents=True, exist_ok=True)

    try:
        with zipfile.ZipFile(key_path) as zf:
            by_stem = build_stem_index(zf)

            for i, fn in enumerate(names, 1):
                if want is not None and i not in want:
                    continue

                stem = Path(fn).stem
                want_ext = Path(fn).suffix.lstrip(".").lower()
                cands = by_stem.get(stem, [])
                if not cands:
                    raise SystemExit(f"无法在 Data/ 中找到与「{fn}」对应的原图（第 {i} 张）。")

                best = pick_candidate(cands, want_ext, used)
                if best is None:
                    raise SystemExit(f"无法为「{fn}」分配原图（第 {i} 张）。")

                _decoded, zip_name, _size, _ext, _small = best
                used.add(zip_name)

                raw_path = tmp_dir / f"src_{i}{Path(zip_name).suffix}"
                with zf.open(zip_name) as src, open(raw_path, "wb") as dst:
                    shutil.copyfileobj(src, dst)

                dest = out_dir / f"{i}.png"
                to_png(raw_path, dest)
                count += 1
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)

    return count


def main() -> None:
    if len(sys.argv) not in (4, 5):
        print(
            "用法: extract_from_keynote_zip.py <Summery.key> <order.txt> <画稿目录> [序号规格]",
            file=sys.stderr,
        )
        raise SystemExit(2)
    key_path = Path(sys.argv[1])
    order_path = Path(sys.argv[2])
    out_dir = Path(sys.argv[3])
    index_spec = sys.argv[4] if len(sys.argv) >= 5 else ""
    n = extract(key_path, order_path, out_dir, index_spec)
    print(f"完成：已按序导出 {n} 张 PNG 到 {out_dir}")


if __name__ == "__main__":
    main()
