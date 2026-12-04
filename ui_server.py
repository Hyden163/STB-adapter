#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""本地界面服务：莫兰迪蓝橙六板块（预备模版 + 描述整理 + 分镜替换 + 提取画稿 + 提取分镜描述 + 转换分镜排版）。V2 端口 8766。"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

import correct_descriptions
import extract_indices
import job_runner
import organize_descriptions
from job_runner import JobStopped

APP_DIR = Path(__file__).resolve().parent
UI_DIR = APP_DIR / "ui"
DOC_DIR = APP_DIR / "Doc"
PREPARE_SCRIPT = APP_DIR / "prepare_keynote_template.applescript"
REPLACE_SCRIPT = APP_DIR / "replace_keynote_images.applescript"
EXTRACT_SCRIPT = APP_DIR / "extract_keynote_images.applescript"
EXTRACT_DESC_SCRIPT = APP_DIR / "extract_keynote_descriptions.applescript"
PASTE_SCRIPT = APP_DIR / "paste_keynote_images.applescript"
EXTRACT_CROP_PY = APP_DIR / "extract_cropped_from_keynote.py"
EXTRACT_DESC_NAME = "提取分镜描述.rtf"
ORGANIZE_DESC_TEMPLATE = Path(
    "/Users/Hyden/Working Space/2026 Production/TVC Production Portfolio/"
    "4.Shootingboard/提取分镜描述.rtf"
)
HOST = "127.0.0.1"
PORT = 8766
CORRECT_LOCK = threading.Lock()


def _run_osascript(source: str) -> str:
    proc = subprocess.run(
        ["osascript", "-e", source],
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0:
        err = (proc.stderr or proc.stdout or "").strip()
        if "User canceled" in err or "-128" in err:
            return ""
        raise RuntimeError(err or f"osascript failed ({proc.returncode})")
    return (proc.stdout or "").strip()


def pick_path(kind: str) -> str:
    if kind == "template":
        src = (
            'POSIX path of (choose file with prompt "选择 Keynote 模版文件（.key）" '
            "without invisibles)"
        )
    elif kind == "png":
        src = 'POSIX path of (choose folder with prompt "选择 PNG 文件夹")'
    elif kind == "desc":
        src = (
            'POSIX path of (choose file with prompt "选择分镜描述文件（.rtf / .txt）" '
            "without invisibles)"
        )
    elif kind == "keynote":
        src = (
            'POSIX path of (choose file with prompt "选择要提取的 Keynote 文件（.key）" '
            "without invisibles)"
        )
    elif kind == "output":
        src = 'POSIX path of (choose folder with prompt "选择保存画稿的文件夹")'
    elif kind == "paste_source":
        src = (
            'POSIX path of (choose file with prompt "选择源 Keynote（从图里复制，含边框）" '
            "without invisibles)"
        )
    elif kind == "paste_target":
        src = (
            'POSIX path of (choose file with prompt "选择目标 Keynote（要贴进去的模版）" '
            "without invisibles)"
        )
    else:
        raise ValueError(f"unknown kind: {kind}")
    path = _run_osascript(src)
    return path.rstrip("/")


def default_paths() -> dict:
    out = {
        "prep_template": "",
        "template": "",
        "png": "",
        "desc": "",
        "correct_desc": "",
        "organize_desc": "",
        "keynote": "",
        "output": "",
        "desc_keynote": "",
        "paste_source": "",
        "paste_target": "",
    }
    doc = DOC_DIR
    template = doc / "模版.key"
    png = doc / "PNG"
    keynote = doc / "Summery.key"
    output = doc / "画稿"
    if template.is_file():
        out["prep_template"] = str(template)
        out["template"] = str(template)
        out["paste_target"] = str(template)
    if png.is_dir():
        out["png"] = str(png)
    for name in ("分镜描述.rtf", "分镜描述.txt", "分镜描述.text", "分镜描述.md"):
        p = doc / name
        if p.is_file():
            out["desc"] = str(p)
            out["correct_desc"] = str(p)
            break
    if ORGANIZE_DESC_TEMPLATE.is_file():
        out["organize_desc"] = str(ORGANIZE_DESC_TEMPLATE)
        out["correct_desc"] = str(ORGANIZE_DESC_TEMPLATE)
    if keynote.is_file():
        out["keynote"] = str(keynote)
        out["desc_keynote"] = str(keynote)
        out["paste_source"] = str(keynote)
    out["output"] = str(output)
    return out


def run_prepare(template: str, count: int) -> str:
    if not PREPARE_SCRIPT.is_file():
        raise FileNotFoundError(f"找不到脚本：{PREPARE_SCRIPT}")
    if not Path(template).is_file():
        raise FileNotFoundError(f"模版无效：{template}")
    if not isinstance(count, int) or count < 1:
        raise ValueError(f"分镜图片数量必须是 ≥ 1 的整数：{count}")

    out = job_runner.run_cmd(
        ["osascript", str(PREPARE_SCRIPT), template, str(count)],
        mode="prepare",
    )
    return out or "完成。"


def run_replace(template: str, png: str, desc: str, mode: str = "match") -> str:
    if not REPLACE_SCRIPT.is_file():
        raise FileNotFoundError(f"找不到脚本：{REPLACE_SCRIPT}")
    if not Path(template).is_file():
        raise FileNotFoundError(f"模版无效：{template}")

    png = (png or "").strip()
    desc = (desc or "").strip()
    mode = (mode or "match").strip()
    if mode not in {"match", "sequential"}:
        raise ValueError(f"替换方式无效：{mode}")
    if mode == "sequential":
        if not png and not desc:
            raise ValueError("顺序插入请选择 PNG 文件夹，或把 PNG 留空并选择分镜描述。")
        if png:
            desc = ""
    elif not png and not desc:
        raise ValueError("请至少指定 PNG 文件夹或分镜描述文件之一。")
    if png and not Path(png).is_dir():
        raise FileNotFoundError(f"PNG 文件夹无效：{png}")
    if desc and not Path(desc).is_file():
        raise FileNotFoundError(f"分镜描述无效：{desc}")

    cmd = ["osascript", str(REPLACE_SCRIPT), template, png, desc, str(APP_DIR)]
    if mode == "sequential":
        output = str(Path(template).resolve().parent / "分镜_已替换.key")
        cmd.extend([output, "sequential"])
    out = job_runner.run_cmd(
        cmd,
        mode="replace" if mode == "match" else "sequential",
    )
    return out or "完成。"


def run_extract(
    keynote: str,
    output: str,
    crop: bool = False,
    index_spec: str = "",
) -> str:
    key_path = Path(keynote)
    out_dir = Path(output)
    if not key_path.is_file():
        raise FileNotFoundError(f"分镜文件无效：{keynote}")
    out_dir.mkdir(parents=True, exist_ok=True)
    if not out_dir.is_dir():
        raise FileNotFoundError(f"保存文件夹无效：{output}")

    # 校验序号规格（空 = 全部）
    want = extract_indices.parse_index_spec(index_spec)
    spec_arg = ",".join(str(i) for i in want) if want is not None else ""

    if crop:
        if not EXTRACT_CROP_PY.is_file():
            raise FileNotFoundError(f"找不到脚本：{EXTRACT_CROP_PY}")
        cmd = [sys.executable, str(EXTRACT_CROP_PY), str(key_path), str(out_dir)]
        if spec_arg:
            cmd.append(spec_arg)
    else:
        if not EXTRACT_SCRIPT.is_file():
            raise FileNotFoundError(f"找不到脚本：{EXTRACT_SCRIPT}")
        cmd = [
            "osascript",
            str(EXTRACT_SCRIPT),
            str(key_path),
            str(out_dir),
            str(APP_DIR),
        ]
        if spec_arg:
            cmd.append(spec_arg)

    out = job_runner.run_cmd(cmd, mode="extract")
    if want is not None:
        scope = f"按序号 {extract_indices.format_index_list(want)}"
        return (out or "完成。") + f"（{scope}）"
    return out or "完成。"


def description_output_path(keynote: str) -> Path:
    """提取出的描述文件，放在分镜文件同一目录。"""
    key_path = Path(keynote).expanduser()
    if not key_path.is_file():
        raise FileNotFoundError(f"分镜文件无效：{keynote}")
    return key_path.resolve().parent / EXTRACT_DESC_NAME


def run_extract_descriptions(keynote: str) -> str:
    if not EXTRACT_DESC_SCRIPT.is_file():
        raise FileNotFoundError(f"找不到脚本：{EXTRACT_DESC_SCRIPT}")
    out_path = description_output_path(keynote)

    out = job_runner.run_cmd(
        ["osascript", str(EXTRACT_DESC_SCRIPT), str(Path(keynote).expanduser()), str(out_path)],
        mode="extract_desc",
    )
    return out or "完成。"


def run_paste_images(source: str, target: str) -> str:
    if not PASTE_SCRIPT.is_file():
        raise FileNotFoundError(f"找不到脚本：{PASTE_SCRIPT}")
    src_path = Path(source)
    tgt_path = Path(target)
    if not src_path.is_file():
        raise FileNotFoundError(f"源文件无效：{source}")
    if not tgt_path.is_file():
        raise FileNotFoundError(f"目标文件无效：{target}")
    if src_path.resolve() == tgt_path.resolve():
        raise ValueError("源文件与目标文件不能是同一个。")

    out = job_runner.run_cmd(
        ["osascript", str(PASTE_SCRIPT), str(src_path), str(tgt_path)],
        mode="paste",
    )
    return out or "完成。"


def run_correct_preview(path: str) -> dict:
    """在子进程里跑 preview，才能被停止按钮杀掉。"""
    payload = {"path": path, "doc_dir": str(DOC_DIR)}
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False)
        arg_path = f.name
    # 路径用参数传，不能写进单引号字符串。Hub 文件夹名是 Hyden's，撇号会把代码拆断。
    worker = (
        "import json,sys;"
        "from pathlib import Path;"
        "sys.path.insert(0, sys.argv[1]);"
        "import correct_descriptions as c;"
        "p=json.loads(Path(sys.argv[2]).read_text(encoding='utf-8'));"
        "cfg=c.load_config(Path(p['doc_dir']));"
        "print(json.dumps(c.preview_corrections(p['path'], config=cfg), ensure_ascii=False))"
    )
    try:
        out = job_runner.run_cmd(
            [sys.executable, "-c", worker, str(APP_DIR), arg_path],
            mode="correct_check",
        )
        return json.loads(out)
    finally:
        Path(arg_path).unlink(missing_ok=True)


class Handler(BaseHTTPRequestHandler):
    server_version = "KeynoteSorterUI/6.0"

    def log_message(self, fmt: str, *args) -> None:
        sys.stderr.write("[%s] %s\n" % (self.log_date_time_string(), fmt % args))

    def _send(self, code: int, payload: dict, content_type: str = "application/json") -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", f"{content_type}; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _read_json(self) -> dict:
        length = int(self.headers.get("Content-Length", "0") or 0)
        raw = self.rfile.read(length) if length else b"{}"
        if not raw:
            return {}
        return json.loads(raw.decode("utf-8"))

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path == "/api/defaults":
            self._send(200, default_paths())
            return
        if parsed.path == "/api/correct-desc/progress":
            self._send(200, correct_descriptions.read_progress())
            return
        if parsed.path in ("/", "/index.html"):
            self._serve_file(UI_DIR / "index.html", "text/html")
            return
        rel = parsed.path.lstrip("/")
        target = (UI_DIR / rel).resolve()
        if not str(target).startswith(str(UI_DIR.resolve())):
            self._send(403, {"error": "forbidden"})
            return
        if not target.is_file():
            self._send(404, {"error": "not found"})
            return
        ctype = {
            ".css": "text/css",
            ".js": "application/javascript",
            ".html": "text/html",
            ".svg": "image/svg+xml",
        }.get(target.suffix.lower(), "application/octet-stream")
        self._serve_file(target, ctype)

    def _serve_file(self, path: Path, ctype: str) -> None:
        data = path.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", f"{ctype}; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        try:
            body = self._read_json()
        except Exception:
            self._send(400, {"error": "无效 JSON"})
            return

        if parsed.path == "/api/stop":
            self._send(200, job_runner.stop_current())
            return

        if parsed.path == "/api/pick":
            kind = body.get("kind")
            if kind not in {
                "template",
                "png",
                "desc",
                "keynote",
                "output",
                "paste_source",
                "paste_target",
            }:
                self._send(400, {"error": "kind 无效"})
                return
            try:
                path = pick_path(kind)
                self._send(200, {"path": path})
            except Exception as exc:  # noqa: BLE001
                self._send(500, {"error": str(exc)})
            return

        if parsed.path == "/api/prepare":
            try:
                raw_count = body.get("count", 0)
                try:
                    count = int(raw_count)
                except (TypeError, ValueError) as exc:
                    raise ValueError(f"分镜图片数量无效：{raw_count}") from exc
                message = run_prepare(body.get("template", ""), count)
                self._send(200, {"message": message})
            except JobStopped:
                self._send(499, {"error": "已停止", "stopped": True})
            except Exception as exc:  # noqa: BLE001
                self._send(500, {"error": str(exc)})
            return

        if parsed.path == "/api/run":
            try:
                message = run_replace(
                    body.get("template", ""),
                    body.get("png", ""),
                    body.get("desc", ""),
                    body.get("mode", "match"),
                )
                self._send(200, {"message": message})
            except JobStopped:
                self._send(499, {"error": "已停止", "stopped": True})
            except Exception as exc:  # noqa: BLE001
                self._send(500, {"error": str(exc)})
            return

        if parsed.path == "/api/extract":
            try:
                scope = str(body.get("scope", "all") or "all").strip().lower()
                index_spec = str(body.get("indices", "") or "").strip()
                if scope == "all":
                    index_spec = ""
                elif scope in {"range", "indices", "selected"}:
                    if not index_spec:
                        raise ValueError("请填写要提取的序号（如 3，或 1,3,5，或 12-38）。")
                else:
                    raise ValueError("提取范围无效，请选择「全部」或「按序号」。")
                message = run_extract(
                    body.get("keynote", ""),
                    body.get("output", ""),
                    bool(body.get("crop", False)),
                    index_spec,
                )
                self._send(200, {"message": message})
            except JobStopped:
                self._send(499, {"error": "已停止", "stopped": True})
            except Exception as exc:  # noqa: BLE001
                self._send(500, {"error": str(exc)})
            return

        if parsed.path == "/api/extract-desc":
            try:
                message = run_extract_descriptions(body.get("keynote", ""))
                self._send(200, {"message": message})
            except JobStopped:
                self._send(499, {"error": "已停止", "stopped": True})
            except Exception as exc:  # noqa: BLE001
                self._send(500, {"error": str(exc)})
            return

        if parsed.path == "/api/paste-images":
            try:
                message = run_paste_images(
                    body.get("source", ""),
                    body.get("target", ""),
                )
                self._send(200, {"message": message})
            except JobStopped:
                self._send(499, {"error": "已停止", "stopped": True})
            except Exception as exc:  # noqa: BLE001
                self._send(500, {"error": str(exc)})
            return

        if parsed.path == "/api/correct-desc/preview":
            if not CORRECT_LOCK.acquire(blocking=False):
                self._send(429, {"error": "正在检查中，请勿重复点击「开始检查」。"})
                return
            try:
                path = str(body.get("path", "") or "").strip()
                if not path:
                    raise ValueError("请先选择分镜描述文件")
                result = run_correct_preview(path)
                self._send(200, result)
            except JobStopped:
                self._send(499, {"error": "已停止", "stopped": True})
            except Exception as exc:  # noqa: BLE001
                self._send(500, {"error": str(exc)})
            finally:
                CORRECT_LOCK.release()
            return

        if parsed.path == "/api/organize-desc/lookup":
            try:
                path = str(body.get("path", "") or "").strip()
                label = str(body.get("label", "") or "").strip()
                if not path:
                    raise ValueError("请先选择分镜描述文件")
                if not label:
                    raise ValueError("请先填写镜头号")
                result = organize_descriptions.lookup_description(path, label)
                self._send(200, result)
            except Exception as exc:  # noqa: BLE001
                self._send(500, {"error": str(exc)})
            return

        if parsed.path == "/api/organize-desc/update":
            try:
                path = str(body.get("path", "") or "").strip()
                label = str(body.get("label", "") or "").strip()
                text = str(body.get("text", "") or "")
                if not path:
                    raise ValueError("请先选择分镜描述文件")
                if not label:
                    raise ValueError("请先填写镜头号")
                result = organize_descriptions.update_description(path, label, text)
                self._send(200, result)
            except Exception as exc:  # noqa: BLE001
                self._send(500, {"error": str(exc)})
            return

        if parsed.path == "/api/correct-desc/apply":
            try:
                path = str(body.get("path", "") or "").strip()
                items = body.get("items")
                if not isinstance(items, list):
                    raise ValueError("缺少要写入的描述条目")
                message = correct_descriptions.apply_corrections(path, items)
                self._send(200, {"message": message})
            except Exception as exc:  # noqa: BLE001
                self._send(500, {"error": str(exc)})
            return

        self._send(404, {"error": "not found"})


def _open_browser(url: str) -> None:
    """用系统 open 打开浏览器（比 webbrowser 在 .command 里更稳）。"""
    try:
        subprocess.Popen(
            ["/usr/bin/open", url],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    except Exception:
        try:
            webbrowser.open(url)
        except Exception:
            pass


def main() -> None:
    if not UI_DIR.is_dir():
        print(f"找不到界面目录：{UI_DIR}", file=sys.stderr)
        sys.exit(1)

    url = f"http://{HOST}:{PORT}/"
    try:
        httpd = ThreadingHTTPServer((HOST, PORT), Handler)
    except OSError as exc:
        # 常见：上次窗口没关，端口仍被占用 → 启动失败且不会打开网页
        err = str(exc)
        if "Address already in use" in err or getattr(exc, "errno", None) == 48:
            print(f"端口 {PORT} 已被占用：界面可能已经在运行。")
            print(f"正在打开网页：{url}")
            _open_browser(url)
            print("若网页是空白或打不开：先关掉其他「开始替换」黑色终端窗口，再双击一次。")
            try:
                input("按回车键关闭本窗口…")
            except EOFError:
                time.sleep(3)
            sys.exit(0)
        print(f"启动失败：{exc}", file=sys.stderr)
        try:
            input("按回车键关闭本窗口…")
        except EOFError:
            time.sleep(3)
        sys.exit(1)

    print(f"界面已启动：{url}")
    print("关闭本窗口即可退出服务。")

    def _open() -> None:
        time.sleep(0.4)
        _open_browser(url)

    threading.Thread(target=_open, daemon=True).start()
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\n已退出。")
    finally:
        httpd.server_close()


if __name__ == "__main__":
    main()
