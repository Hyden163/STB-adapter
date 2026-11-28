#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""分镜描述文本纠错：读写编号列表，调用本地 OpenAI 兼容接口（默认本机 Qwen2.5-1.5B）。"""

from __future__ import annotations

import json
import re
import subprocess
import tempfile
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

LINE_RE = re.compile(r"(?m)^\s*(\d+)\.\s*(.+?)\s*$")
# 单次提示里放入的条目数，避免上下文过长
BATCH_SIZE = 40

# 本地默认（与「启动本地纠错模型.command」一致）
DEFAULT_BASE_URL = "http://127.0.0.1:18780/v1"
DEFAULT_MODEL = (
    "/Users/Hyden/Working Space/WB Vibe coding/Matrix/LLM/"
    "qwen2.5-1.5b-instruct-q4_k_m.gguf"
)
DEFAULT_API_KEY = "local"
CONFIG_NAME = "llm_correct.json"

SYSTEM_PROMPT = (
    "你是中文校对助手。只修正明显的错别字、标点误用和基本语法错误。"
    "不改变原意，不润色，不增删事实信息，不改专有名词（除非明显打错）。"
    "你的整段回复必须是且仅是一个 JSON 数组，不要 Markdown，不要解释，不要代码块。"
)


def config_path(doc_dir: Path) -> Path:
    return doc_dir / CONFIG_NAME


def load_config(doc_dir: Path) -> dict[str, str]:
    defaults = {
        "api_key": DEFAULT_API_KEY,
        "base_url": DEFAULT_BASE_URL,
        "model": DEFAULT_MODEL,
    }
    path = config_path(doc_dir)
    if not path.is_file():
        return defaults
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return defaults
    return {
        "api_key": str(data.get("api_key", "") or DEFAULT_API_KEY).strip() or DEFAULT_API_KEY,
        "base_url": str(data.get("base_url", "") or DEFAULT_BASE_URL).strip().rstrip("/")
        or DEFAULT_BASE_URL,
        "model": str(data.get("model", "") or DEFAULT_MODEL).strip() or DEFAULT_MODEL,
    }


def save_config(
    doc_dir: Path,
    api_key: str,
    base_url: str = DEFAULT_BASE_URL,
    model: str = DEFAULT_MODEL,
) -> None:
    doc_dir.mkdir(parents=True, exist_ok=True)
    payload = {
        "api_key": (api_key or DEFAULT_API_KEY).strip() or DEFAULT_API_KEY,
        "base_url": (base_url or DEFAULT_BASE_URL).strip().rstrip("/") or DEFAULT_BASE_URL,
        "model": (model or DEFAULT_MODEL).strip() or DEFAULT_MODEL,
    }
    config_path(doc_dir).write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


# 兼容旧调用名（ui_server 曾用 load_keys）
def load_keys(doc_dir: Path) -> dict[str, str]:
    cfg = load_config(doc_dir)
    return {"api_key": cfg["api_key"], "secret_key": ""}


def read_description_text(path: Path) -> str:
    if not path.is_file():
        raise FileNotFoundError(f"找不到分镜描述文件：{path}")
    suffix = path.suffix.lower()
    if suffix == ".rtf":
        with tempfile.NamedTemporaryFile(suffix=".txt", delete=False) as tmp:
            tmp_path = Path(tmp.name)
        try:
            proc = subprocess.run(
                ["textutil", "-convert", "txt", "-output", str(tmp_path), str(path)],
                capture_output=True,
                text=True,
            )
            if proc.returncode != 0:
                err = (proc.stderr or proc.stdout or "").strip()
                raise RuntimeError(err or "textutil 转换 RTF 失败")
            return tmp_path.read_text(encoding="utf-8", errors="replace")
        finally:
            tmp_path.unlink(missing_ok=True)
    return path.read_text(encoding="utf-8", errors="replace")


def parse_numbered_items(text: str) -> list[tuple[int, str]]:
    items: list[tuple[int, str]] = []
    for match in LINE_RE.finditer(text):
        items.append((int(match.group(1)), match.group(2).strip()))
    if not items:
        raise ValueError("未找到编号描述（需要形如「1. 文案」的行）")
    return items


def format_numbered_text(items: list[tuple[int, str]]) -> str:
    lines = [f"{num}. {body}" for num, body in items]
    return "\n".join(lines) + "\n"


def write_description_file(path: Path, items: list[tuple[int, str]]) -> None:
    text = format_numbered_text(items)
    suffix = path.suffix.lower()
    if suffix == ".rtf":
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_dir = Path(tmpdir)
            tmp_txt = tmp_dir / "desc.txt"
            tmp_rtf = tmp_dir / "desc.rtf"
            tmp_txt.write_text(text, encoding="utf-8")
            proc = subprocess.run(
                ["textutil", "-convert", "rtf", "-output", str(tmp_rtf), str(tmp_txt)],
                capture_output=True,
                text=True,
            )
            if proc.returncode != 0:
                err = (proc.stderr or proc.stdout or "").strip()
                raise RuntimeError(err or "textutil 写成 RTF 失败")
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp_rtf.replace(path)
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _http_json(url: str, data: bytes, headers: dict[str, str]) -> dict:
    req = urllib.request.Request(url, data=data, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=180) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"纠错接口 HTTP {exc.code}：{body or exc.reason}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(
            "无法连接本地纠错模型。"
            "请先双击「启动本地纠错模型.command」，等窗口提示就绪后再点「开始检查」。"
            f"（详情：{exc.reason}）"
        ) from exc
    try:
        return json.loads(raw)
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"纠错接口返回非 JSON：{raw[:200]}") from exc


def _message_text(message: dict[str, Any]) -> str:
    """从 chat message 中取出文本（兼容 content / 多段 content）。"""
    content = message.get("content")
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: list[str] = []
        for part in content:
            if isinstance(part, str):
                parts.append(part)
            elif isinstance(part, dict):
                if part.get("type") == "text" and part.get("text"):
                    parts.append(str(part["text"]))
                elif part.get("text"):
                    parts.append(str(part["text"]))
        return "".join(parts)
    for key in ("reasoning_content", "output_text"):
        val = message.get(key)
        if isinstance(val, str) and val.strip():
            return val
    return ""


def _extract_json_array(text: str) -> list[Any]:
    """从模型回复中稳健提取 JSON 数组（容忍前后多余说明/代码块）。"""
    text = (text or "").strip()
    if not text:
        return []

    fence = re.search(r"```(?:json)?\s*([\s\S]*?)\s*```", text, re.I)
    if fence:
        text = fence.group(1).strip()

    text = re.sub(r"<think>[\s\S]*?</think>", "", text, flags=re.I).strip()
    text = re.sub(r"<thinking>[\s\S]*?</thinking>", "", text, flags=re.I).strip()

    decoder = json.JSONDecoder()

    pos = 0
    while True:
        idx = text.find("[", pos)
        if idx < 0:
            break
        try:
            data, _ = decoder.raw_decode(text, idx)
            if isinstance(data, list):
                return data
        except json.JSONDecodeError:
            pass
        pos = idx + 1

    pos = 0
    while True:
        idx = text.find("{", pos)
        if idx < 0:
            break
        try:
            data, _ = decoder.raw_decode(text, idx)
            if isinstance(data, dict) and isinstance(data.get("changes"), list):
                return data["changes"]
        except json.JSONDecodeError:
            pass
        pos = idx + 1

    if re.search(r"(无需修改|没有修改|无修改|没有需要|全部正确)", text):
        return []

    raise RuntimeError(f"模型未返回可解析的 JSON 修改列表：{text[:200]}")


def _chat_correct_batch(
    batch: list[tuple[int, str]],
    api_key: str,
    base_url: str,
    model: str,
) -> dict[int, dict[str, str]]:
    """返回 {序号: {"corrected": 文本, "reason": 原因}}。"""
    lines = "\n".join(f"{num}. {text}" for num, text in batch)
    user_prompt = (
        "请校对下列分镜描述。只修正错别字、标点和基本语法；不改原意。\n"
        "只输出一个 JSON 数组，不要其它任何文字。格式示例："
        '[{"index":1,"corrected":"修正后全文","reason":"简要修改原因"}]\n'
        "reason 用简短中文说明（如：错别字、标点误用、语法不通）。\n"
        "若全部无需修改，只输出：[]\n\n"
        f"{lines}"
    )
    url = f"{base_url.rstrip('/')}/chat/completions"
    payload = {
        "model": model,
        "temperature": 0.1,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt},
        ],
    }
    data = _http_json(
        url,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
        },
    )
    if data.get("error"):
        err = data["error"]
        if isinstance(err, dict):
            raise RuntimeError(f"纠错接口错误：{err.get('message') or err}")
        raise RuntimeError(f"纠错接口错误：{err}")
    try:
        message = data["choices"][0]["message"]
    except (KeyError, IndexError, TypeError) as exc:
        raise RuntimeError(f"纠错接口返回格式异常：{str(data)[:200]}") from exc

    content = _message_text(message if isinstance(message, dict) else {})
    try:
        changes = _extract_json_array(content)
    except Exception as exc:  # noqa: BLE001
        raise RuntimeError(f"解析模型回复失败：{exc}；原文片段：{content[:180]}") from exc

    out: dict[int, dict[str, str]] = {}
    for row in changes:
        if not isinstance(row, dict):
            continue
        try:
            idx = int(row.get("index"))
        except (TypeError, ValueError):
            continue
        corrected = str(row.get("corrected", "")).strip()
        if not corrected:
            continue
        reason = str(
            row.get("reason")
            or row.get("why")
            or row.get("explain")
            or "语法/错别字修正"
        ).strip()
        out[idx] = {"corrected": corrected, "reason": reason or "语法/错别字修正"}
    return out


def preview_corrections(
    path: str | Path,
    api_key: str = "",
    secret_key: str = "",  # 兼容旧签名，忽略
    *,
    config: dict[str, str] | None = None,
    base_url: str = "",
    model: str = "",
) -> dict[str, Any]:
    file_path = Path(path).expanduser()
    items = parse_numbered_items(read_description_text(file_path))

    if config is None:
        cfg = {
            "api_key": (api_key or DEFAULT_API_KEY).strip() or DEFAULT_API_KEY,
            "base_url": (base_url or DEFAULT_BASE_URL).strip().rstrip("/") or DEFAULT_BASE_URL,
            "model": (model or DEFAULT_MODEL).strip() or DEFAULT_MODEL,
        }
    else:
        cfg = {
            "api_key": str(config.get("api_key", "") or DEFAULT_API_KEY).strip() or DEFAULT_API_KEY,
            "base_url": str(config.get("base_url", "") or DEFAULT_BASE_URL).strip().rstrip("/")
            or DEFAULT_BASE_URL,
            "model": str(config.get("model", "") or DEFAULT_MODEL).strip() or DEFAULT_MODEL,
        }

    if not cfg["model"]:
        raise ValueError(
            "尚未配置本地模型。请双击「启动本地纠错模型.command」，它会自动写入 Doc/llm_correct.json。"
        )

    fixed_map: dict[int, str] = {num: text for num, text in items}
    reason_map: dict[int, str] = {}
    for start in range(0, len(items), BATCH_SIZE):
        batch = items[start : start + BATCH_SIZE]
        changes = _chat_correct_batch(batch, cfg["api_key"], cfg["base_url"], cfg["model"])
        for num, payload in changes.items():
            corrected = payload.get("corrected", "")
            if num in fixed_map and corrected and corrected != fixed_map[num]:
                fixed_map[num] = corrected
                reason_map[num] = payload.get("reason") or "语法/错别字修正"

    corrected_items: list[dict[str, Any]] = []
    change_list: list[dict[str, Any]] = []
    for num, original in items:
        fixed = fixed_map.get(num, original)
        if fixed != original:
            change_list.append(
                {
                    "index": num,
                    "original": original,
                    "corrected": fixed,
                    "reason": reason_map.get(num, "语法/错别字修正"),
                }
            )
        corrected_items.append({"index": num, "text": fixed})

    return {
        "path": str(file_path),
        "total": len(items),
        "change_count": len(change_list),
        "changes": change_list,
        "items": corrected_items,
    }


def apply_corrections(path: str | Path, items: list[dict[str, Any]]) -> str:
    file_path = Path(path).expanduser()
    if not file_path.is_file():
        raise FileNotFoundError(f"找不到分镜描述文件：{file_path}")
    if not items:
        raise ValueError("没有可写入的描述条目")

    numbered: list[tuple[int, str]] = []
    for row in items:
        try:
            num = int(row.get("index"))
        except (TypeError, ValueError) as exc:
            raise ValueError(f"无效序号：{row.get('index')}") from exc
        text = str(row.get("text", "")).strip()
        if not text:
            raise ValueError(f"序号 {num} 的修正文本为空")
        numbered.append((num, text))

    write_description_file(file_path, numbered)
    return f"完成：已更新 {len(numbered)} 条描述 → {file_path}"
