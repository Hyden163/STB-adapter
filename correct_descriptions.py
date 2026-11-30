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


def parse_numbered_items(text: str) -> list[tuple[str, str]]:
    """读出 1. / 2A. / 3B. / 32_1. 这种行。带字母的镜头也要查。"""
    import parse_descriptions

    items = parse_descriptions.parse_numbered_descriptions(text)
    if not items:
        raise ValueError("未找到编号描述（需要形如「1. 文案」或「3B. 文案」的行）")
    return items


# 文件里一眼能确定的问题，不交给小模型，避免它漏掉。
_DUP_RE = re.compile(r"(的|了|地|得)\1+")
_LATIN_RE = re.compile(r"[A-Za-z]{3,}")
_LATIN_OK = {"logo", "slogan"}
_IGNORE_REASON_RE = re.compile(r"无误|无需|没有错误|没有问题|本身正确|原句正确")


def obvious_fix(text: str) -> tuple[str, str] | None:
    """重复的「的/了/地/得」，以及句子里多出来的小写英文。没有就返回 None。"""
    fixed = text
    reasons: list[str] = []
    duplicated: list[str] = []

    def collapse(match: re.Match[str]) -> str:
        char = match.group(1)
        if char not in duplicated:
            duplicated.append(char)
        return char

    collapsed = _DUP_RE.sub(collapse, fixed)
    if collapsed != fixed:
        fixed = collapsed
        shown = "、".join(f"「{char}」" for char in duplicated)
        reasons.append(f"{shown}写重复了")

    stray: list[str] = []
    for word in _LATIN_RE.findall(fixed):
        if word.islower() and word not in _LATIN_OK and word not in stray:
            stray.append(word)
    if stray:
        for word in stray:
            fixed = re.sub(rf"[ \t]*{re.escape(word)}[ \t]*", "", fixed)
        fixed = re.sub(r"[ \t]{2,}", " ", fixed)
        fixed = re.sub(r"[ \t]+([，。！？、；：])", r"\1", fixed).strip()
        reasons.append("多写了英文：" + "、".join(stray))

    if not reasons or not fixed or fixed == text:
        return None
    return fixed, "；".join(reasons)


def _strip_echoed_label(label: str, text: str) -> str:
    """模型有时把「3B. 正文」整行写回来。正文里不能再带镜头号。"""
    cleaned = text.strip()
    pattern = re.compile(rf"^{re.escape(label)}\s*[\.。:：]\s*", re.I)
    return pattern.sub("", cleaned).strip()


def _only_space_diff(left: str, right: str) -> bool:
    return re.sub(r"\s+", "", left) == re.sub(r"\s+", "", right)


def accept_model_fix(label: str, original: str, corrected: str, reason: str) -> str | None:
    """丢掉「只是加了空格」和「模型自己说无需修改」的建议。"""
    text = _strip_echoed_label(label, corrected)
    if not text or text == original:
        return None
    if _IGNORE_REASON_RE.search(reason or ""):
        return None
    if _only_space_diff(original, text):
        return None
    return text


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


def _match_batch_label(raw: Any, batch: list[tuple[str, str]]) -> str | None:
    """模型返回的编号对上这一批里的标签。对不上就返回 None。"""
    import organize_descriptions

    text = str(raw).strip().rstrip(".")
    if not text:
        return None
    labels = [label for label, _ in batch]
    if text in labels:
        return text
    try:
        canon = organize_descriptions.canonical_label(text)
    except ValueError:
        return None
    for label in labels:
        try:
            if organize_descriptions.canonical_label(label) == canon:
                return label
        except ValueError:
            continue
    return None


def _chat_correct_batch(
    batch: list[tuple[str, str]],
    api_key: str,
    base_url: str,
    model: str,
) -> dict[str, dict[str, str]]:
    """返回 {标签: {"corrected": 文本, "reason": 原因}}。"""
    lines = "\n".join(f"{label}. {text}" for label, text in batch)
    user_prompt = (
        "请校对下列分镜描述。只修正错别字、标点和基本语法；不改原意。\n"
        "corrected 是改完后的整句，用正确的字替换错字，不要把错字和正确的字叠在一起。\n"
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
        "max_tokens": 180,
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

    out: dict[str, dict[str, str]] = {}
    unmatched: list[dict[str, str]] = []
    for row in changes:
        if not isinstance(row, dict):
            continue
        corrected = str(row.get("corrected", "")).strip()
        if not corrected:
            continue
        reason = str(
            row.get("reason")
            or row.get("why")
            or row.get("explain")
            or "语法/错别字修正"
        ).strip() or "语法/错别字修正"
        payload = {"corrected": corrected, "reason": reason}
        label = _match_batch_label(row.get("index"), batch)
        if label is None:
            unmatched.append(payload)
            continue
        out[label] = payload
    # 只送了一句时，模型常把编号写成 1。这句话仍然算它的修改。
    if len(batch) == 1 and batch[0][0] not in out and len(unmatched) == 1:
        out[batch[0][0]] = unmatched[0]
    return out


def progress_path() -> Path:
    return Path(tempfile.gettempdir()) / "keynote-sorter-v2-correct-progress.json"


def write_progress(done: int, total: int, label: str = "") -> None:
    progress_path().write_text(
        json.dumps(
            {"done": done, "total": total, "label": label},
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )


def read_progress() -> dict[str, Any]:
    path = progress_path()
    if not path.is_file():
        return {"done": 0, "total": 0, "label": ""}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {"done": 0, "total": 0, "label": ""}
    return {
        "done": int(data.get("done") or 0),
        "total": int(data.get("total") or 0),
        "label": str(data.get("label") or ""),
    }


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
    if not file_path.is_file():
        raise FileNotFoundError(f"找不到分镜描述文件：{file_path}")
    items = parse_numbered_items(read_description_text(file_path))
    # 本机 1.5B 会把通顺的句子改掉，例如「中全景」改成「中远景」。
    # 文件检查只标能确定的问题：重复的「的/了/地/得」，以及多写的小写英文。
    del api_key, secret_key, config, base_url, model

    change_list: list[dict[str, Any]] = []
    write_progress(0, len(items), items[0][0] if items else "")
    try:
        for done, (label, original) in enumerate(items):
            write_progress(done, len(items), label)
            local = obvious_fix(original)
            if local is None:
                continue
            fixed, reason = local
            if fixed == original:
                continue
            change_list.append(
                {
                    "index": label,
                    "original": original,
                    "corrected": fixed,
                    "reason": reason,
                }
            )
    finally:
        write_progress(len(items), len(items), "")

    return {
        "path": str(file_path),
        "total": len(items),
        "change_count": len(change_list),
        "changes": change_list,
        "items": [
            {"index": row["index"], "text": row["corrected"]} for row in change_list
        ],
    }


def apply_corrections(path: str | Path, items: list[dict[str, Any]]) -> str:
    file_path = Path(path).expanduser()
    if not file_path.is_file():
        raise FileNotFoundError(f"找不到分镜描述文件：{file_path}")
    if not items:
        raise ValueError("没有可写入的描述条目")

    numbered: list[tuple[str, str]] = []
    for row in items:
        label = str(row.get("index", "")).strip()
        text = str(row.get("text", "")).strip()
        if not text:
            raise ValueError(f"镜头 {label or '（空）'} 的修正文本为空")
        numbered.append((label, text))

    import organize_descriptions

    organize_descriptions.write_updates(file_path, numbered)
    return f"完成：已更新 {len(numbered)} 条描述 → {file_path}"
