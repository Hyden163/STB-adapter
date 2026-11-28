# 各板块「停止」按钮 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 每个板块主操作旁增加「停止」按钮；点下去会真杀掉当前后台任务进程，并立刻解锁界面。

**Architecture:** 抽出可取消的 `job_runner`（模块级当前进程 + `terminate`/`kill`）。长任务（osascript / 裁切 Python / 纠错预览子进程）都经它启动；新增 `POST /api/stop`。前端每个操作旁放灰态「停止」，忙时只启用对应那颗，点停止先调 `/api/stop` 再解除 `setBusy`。

**Tech Stack:** Python 3 `subprocess` + `ThreadingHTTPServer`；现有 `ui/index.html` / `app.js` / `styles.css`。

**Spec:** `docs/superpowers/specs/2026-11-28-stop-button-design.md`

---

## File map

| File | Role |
|------|------|
| Create `job_runner.py` | 当前任务登记、可取消 `run_cmd`、`stop_current`、`JobStopped` |
| Create `tests/test_job_runner.py` | 不依赖 Keynote 的单元测试 |
| Modify `ui_server.py` | 长任务改走 `job_runner`；纠错预览用子进程；加 `/api/stop` |
| Modify `ui/index.html` | 各主按钮旁加「停止」 |
| Modify `ui/styles.css` | `.btn-stop` 样式 |
| Modify `ui/app.js` | 停止按钮启用逻辑、调 `/api/stop`、把「已停止」当正常结束 |

---

### Task 1: `job_runner` + 单元测试

**Files:**
- Create: `job_runner.py`
- Create: `tests/test_job_runner.py`

- [ ] **Step 1: 写失败测试**

```python
# tests/test_job_runner.py
import subprocess
import sys
import threading
import time
import unittest

import job_runner


class JobRunnerTests(unittest.TestCase):
    def tearDown(self):
        job_runner.stop_current()

    def test_run_cmd_ok(self):
        out = job_runner.run_cmd([sys.executable, "-c", "print('hi')"], mode="test")
        self.assertIn("hi", out)
        self.assertIsNone(job_runner.current_proc())

    def test_stop_kills_long_job(self):
        errors = []

        def worker():
            try:
                job_runner.run_cmd(
                    [sys.executable, "-c", "import time; time.sleep(30)"],
                    mode="test",
                )
            except Exception as exc:  # noqa: BLE001
                errors.append(exc)

        t = threading.Thread(target=worker)
        t.start()
        deadline = time.time() + 5
        while job_runner.current_proc() is None and time.time() < deadline:
            time.sleep(0.05)
        self.assertIsNotNone(job_runner.current_proc())
        result = job_runner.stop_current()
        self.assertTrue(result["ok"])
        t.join(timeout=5)
        self.assertFalse(t.is_alive())
        self.assertTrue(errors)
        self.assertIsInstance(errors[0], job_runner.JobStopped)

    def test_stop_when_idle(self):
        result = job_runner.stop_current()
        self.assertTrue(result["ok"])
        self.assertIn("没有", result.get("message", ""))


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: 跑测试，确认失败**

Run:

```bash
cd "/Users/Hyden/Working Space/Vibe coding/Keynote sorter V2"
python3 -m unittest tests.test_job_runner -v
```

Expected: `ModuleNotFoundError: No module named 'job_runner'`（或 import 失败）

- [ ] **Step 3: 实现 `job_runner.py`**

```python
# job_runner.py
from __future__ import annotations

import subprocess
import threading
import time
from typing import Optional


class JobStopped(RuntimeError):
    """任务被用户点「停止」打断。"""

    def __init__(self) -> None:
        super().__init__("已停止")


_lock = threading.Lock()
_proc: Optional[subprocess.Popen] = None
_mode: Optional[str] = None
_stopped = False


def current_proc() -> Optional[subprocess.Popen]:
    return _proc


def current_mode() -> Optional[str]:
    return _mode


def run_cmd(cmd: list[str], mode: str, *, timeout: Optional[float] = None) -> str:
    """启动可取消子进程；被 stop 时抛 JobStopped。"""
    global _proc, _mode, _stopped
    with _lock:
        if _proc is not None and _proc.poll() is None:
            raise RuntimeError("已有任务在进行中，请先停止或等它结束。")
        _stopped = False
        _mode = mode
        _proc = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        proc = _proc

    try:
        stdout, stderr = proc.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        stop_current()
        raise
    finally:
        with _lock:
            if _proc is proc:
                _proc = None
                finished_mode = _mode
                was_stopped = _stopped
                _mode = None
                _stopped = False
            else:
                finished_mode = mode
                was_stopped = _stopped

    if was_stopped or proc.returncode in (-15, -9) or (proc.returncode and was_stopped):
        # terminate → 常为 -15；kill → -9
        raise JobStopped()
    # 若 stop 与自然结束竞态：优先看标志
    if was_stopped:
        raise JobStopped()

    out = (stdout or "").strip()
    err = (stderr or "").strip()
    if proc.returncode != 0:
        # 被信号杀掉且标志未及时看到
        if proc.returncode < 0:
            raise JobStopped()
        raise RuntimeError(err or out or f"退出码 {proc.returncode}")
    return out


def stop_current() -> dict:
    """终止当前任务。无任务时仍 ok。"""
    global _proc, _stopped
    with _lock:
        proc = _proc
        if proc is None or proc.poll() is not None:
            _proc = None
            return {"ok": True, "message": "没有进行中的操作"}
        _stopped = True
    try:
        proc.terminate()
        try:
            proc.wait(timeout=2)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=2)
    except Exception:  # noqa: BLE001
        pass
    return {"ok": True}
```

注意：实现时把 `was_stopped` 判断写清楚——`communicate` 返回后若 `_stopped` 曾为 True，或 `returncode < 0`，一律 `raise JobStopped()`。上面草稿里重复分支可在实现时收成一段。

- [ ] **Step 4: 再跑测试，确认通过**

```bash
python3 -m unittest tests.test_job_runner -v
```

Expected: 3 tests OK

- [ ] **Step 5: Commit**

```bash
git add job_runner.py tests/test_job_runner.py
git commit -m "Add cancellable job_runner for stop button."
```

---

### Task 2: `ui_server.py` 接上可取消任务与 `/api/stop`

**Files:**
- Modify: `ui_server.py`

- [ ] **Step 1: 在文件顶部增加 import**

在现有 import 旁加入：

```python
import job_runner
from job_runner import JobStopped
```

- [ ] **Step 2: 把各 `subprocess.run` 长任务改为 `job_runner.run_cmd`**

`run_prepare` 中：

```python
    try:
        out = job_runner.run_cmd(
            ["osascript", str(PREPARE_SCRIPT), template, str(count)],
            mode="prepare",
        )
    except JobStopped:
        raise
    return out or "完成。"
```

（删掉原来的 `proc = subprocess.run(...)` / returncode 检查；错误已由 `run_cmd` 抛出。）

`run_replace`：同样把 `subprocess.run(cmd, ...)` 换成 `job_runner.run_cmd(cmd, mode="replace" if mode=="match" else "sequential")`。

`run_extract`：两处 `subprocess.run` 都换成 `job_runner.run_cmd(..., mode="extract")`。

`run_extract_descriptions`：`mode="extract_desc"`。

`run_paste_images`：`mode="paste"`。

`_run_osascript` / `pick_path` **不要改**（选文件不纳入停止）。

- [ ] **Step 3: 纠错预览改为子进程，便于杀掉**

在 `ui_server.py` 增加：

```python
def run_correct_preview(path: str) -> dict:
    """在子进程里跑 preview，才能被停止按钮杀掉。"""
    script = (
        "import json,sys;"
        "import correct_descriptions as c;"
        f"cfg=c.load_config(r'{DOC_DIR}');"
        f"print(json.dumps(c.preview_corrections(r'{path}', config=cfg), ensure_ascii=False))"
    )
    # 路径可能含引号：改用环境变量或临时文件更稳。实现时用 tempfile 写参数 JSON：
    # {"path": "...", "doc_dir": "..."} 再 python -c 读该文件。
```

**实际采用（实现时用这段，避免路径注入）：**

```python
import tempfile

def run_correct_preview(path: str) -> dict:
    payload = {"path": path, "doc_dir": str(DOC_DIR)}
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False)
        arg_path = f.name
    worker = (
        "import json,sys;"
        "from pathlib import Path;"
        "import correct_descriptions as c;"
        f"p=json.loads(Path(r'{arg_path}').read_text(encoding='utf-8'));"
        "cfg=c.load_config(Path(p['doc_dir']));"
        "print(json.dumps(c.preview_corrections(p['path'], config=cfg), ensure_ascii=False))"
    )
    try:
        out = job_runner.run_cmd([sys.executable, "-c", worker], mode="correct_check")
        return json.loads(out)
    finally:
        Path(arg_path).unlink(missing_ok=True)
```

`apply` 很快，可继续进程内调用；若也要可停，同样可包一层，但本计划 **apply 仍进程内**（规格允许主按钮旁有停止；点停止时若已结束则返回「没有进行中的操作」）。

`/api/correct-desc/preview` 改为调用 `run_correct_preview`，并：

```python
            except JobStopped:
                self._send(499, {"error": "已停止", "stopped": True})
            except Exception as exc:
                ...
```

对 prepare/run/extract/extract-desc/paste 的 `except` 同样捕获 `JobStopped` → `499` + `stopped: true`。

- [ ] **Step 4: 增加 `POST /api/stop`**

在 `do_POST` 里、`/api/pick` 之前或之后：

```python
        if parsed.path == "/api/stop":
            self._send(200, job_runner.stop_current())
            return
```

- [ ] **Step 5: 语法检查**

```bash
python3 -m py_compile ui_server.py job_runner.py
python3 -m unittest tests.test_job_runner -v
```

Expected: 无报错，测试通过。

- [ ] **Step 6: Commit**

```bash
git add ui_server.py
git commit -m "Wire long jobs to job_runner and add /api/stop."
```

---

### Task 3: HTML + CSS 停止按钮

**Files:**
- Modify: `ui/index.html`
- Modify: `ui/styles.css`

- [ ] **Step 1: 每个 `.actions` 主按钮旁插入停止**

模式（预备模版为例）：把单独的 primary 包进 `action-row`：

```html
      <div class="actions">
        <div class="action-row">
          <button type="button" class="btn btn-primary" id="btn-prepare">
            <span class="btn-label">开始预备</span>
            <span class="btn-spinner" hidden aria-hidden="true"></span>
          </button>
          <button type="button" class="btn btn-stop" id="btn-stop-prepare" disabled>停止</button>
        </div>
        <p class="footnote">…</p>
      </div>
```

各 id：

| 操作 | 停止按钮 id |
|------|-------------|
| prepare | `btn-stop-prepare` |
| correct_check | `btn-stop-correct-check` |
| correct_apply | `btn-stop-correct-apply` |
| replace (`btn-run`) | `btn-stop-run` |
| sequential (`btn-insert`) | `btn-stop-insert` |
| extract | `btn-stop-extract` |
| extract_desc | `btn-stop-extract-desc` |
| paste | `btn-stop-paste` |

板块三已有 `action-row`（开始替换 + 顺序插入）：在两个主按钮后各跟一颗停止，或做成「替换+停」「插入+停」两组。采用：

```html
        <div class="action-row">
          <button ... id="btn-run">...</button>
          <button type="button" class="btn btn-stop" id="btn-stop-run" disabled>停止</button>
          <button ... id="btn-insert">...</button>
          <button type="button" class="btn btn-stop" id="btn-stop-insert" disabled>停止</button>
        </div>
```

描述修正：检查按钮旁一颗；「确认更新」旁一颗（在 `#correct-result` 内 apply 按钮旁）。

- [ ] **Step 2: CSS**

```css
.btn-stop {
  min-width: 88px;
  padding: 14px 20px;
  color: var(--blue-deep);
  background: rgba(231, 238, 244, 0.95);
  box-shadow: inset 0 0 0 1px rgba(143, 164, 184, 0.35);
}

.btn-stop:hover:not(:disabled) {
  background: #d4dee8;
}
```

- [ ] **Step 3: Commit**

```bash
git add ui/index.html ui/styles.css
git commit -m "Add stop buttons beside each panel action."
```

---

### Task 4: 前端 `app.js` 接线

**Files:**
- Modify: `ui/app.js`

- [ ] **Step 1: 取得停止按钮引用**

在现有 `pasteBtn` 等声明后：

```javascript
  const stopButtons = {
    prepare: $("btn-stop-prepare"),
    correct_check: $("btn-stop-correct-check"),
    correct_apply: $("btn-stop-correct-apply"),
    replace: $("btn-stop-run"),
    sequential: $("btn-stop-insert"),
    extract: $("btn-stop-extract"),
    extract_desc: $("btn-stop-extract-desc"),
    paste: $("btn-stop-paste"),
  };
  let activeMode = null;
```

- [ ] **Step 2: 改 `setBusy`**

在 `setBusy(busy, mode)` 开头/末尾维护停止按钮：

```javascript
  function setBusy(busy, mode) {
    // ...现有主按钮 disabled 逻辑保留...
    if (busy) {
      activeMode = mode || null;
    } else {
      activeMode = null;
    }
    Object.keys(stopButtons).forEach((key) => {
      const btn = stopButtons[key];
      if (!btn) return;
      btn.disabled = !busy || key !== activeMode;
    });
    // ...现有 spinner / label 逻辑...
  }
```

- [ ] **Step 3: `api` 识别 stopped**

```javascript
  async function api(path, options) {
    const res = await fetch(path, {
      headers: { "Content-Type": "application/json" },
      ...options,
    });
    const data = await res.json().catch(() => ({}));
    if (data && data.stopped) {
      const err = new Error("已停止");
      err.stopped = true;
      throw err;
    }
    if (!res.ok) {
      throw new Error(data.error || `请求失败（${res.status}）`);
    }
    return data;
  }
```

各操作的 `catch` 里：

```javascript
      if (err.stopped) {
        setStatus("已停止。");
      } else {
        setStatus(`失败：${err.message}`, true);
      }
```

（每个现有 `catch` 都改成这样，避免「已停止」显示成红色失败。）

- [ ] **Step 4: 停止点击**

```javascript
  async function requestStop() {
    try {
      await api("/api/stop", { method: "POST", body: "{}" });
    } catch (_) {
      /* stop 接口本身应总是 200 */
    }
    setBusy(false);
    setStatus("已停止。");
  }

  Object.values(stopButtons).forEach((btn) => {
    if (btn) btn.addEventListener("click", () => requestStop());
  });
```

说明：先 `/api/stop` 再 `setBusy(false)`；随后原 `fetch` 可能返回 499，`catch` 再设一次「已停止」无妨。

- [ ] **Step 5: Commit**

```bash
git add ui/app.js
git commit -m "Enable stop buttons to cancel the active panel job."
```

---

### Task 5: 手工验收

- [ ] **Step 1: 启动服务**

```bash
cd "/Users/Hyden/Working Space/Vibe coding/Keynote sorter V2"
python3 ui_server.py
```

浏览器打开 `http://127.0.0.1:8766/`（若端口占用先关掉旧进程）。

- [ ] **Step 2: 核对空闲态**

所有「停止」应为灰、不可点。

- [ ] **Step 3: 跑一项可长跑的操作再停**

例如「提取画稿」或「开始替换」（需已有文件）。点开始后：

1. 对应「停止」可点，其它停止仍灰  
2. 点「停止」后数秒内主按钮恢复  
3. 状态栏为「已停止。」  
4. 终端里该次 osascript/python 应已退出（可用 Activity Monitor 或再点开始确认未卡死）

- [ ] **Step 4: 测 `/api/stop` 空闲**

```bash
curl -s -X POST http://127.0.0.1:8766/api/stop -H 'Content-Type: application/json' -d '{}'
```

Expected: `{"ok": true, "message": "没有进行中的操作"}`（字段名以实现为准）

- [ ] **Step 5: 单元测试再跑一遍**

```bash
python3 -m unittest tests.test_job_runner -v
```

Expected: OK

---

## Spec coverage checklist

| Spec 项 | Task |
|---------|------|
| 各板块旁停止、平时灰、忙时可点 | Task 3–4 |
| 真停止杀子进程 | Task 1–2 |
| `/api/stop` | Task 2 |
| 状态「已停止」、不当红错 | Task 4 |
| 不强制退 Keynote | 未加 quit Keynote |
| pick 不纳入 | Task 2 明确不改 `_run_osascript` |
| correct preview 可停 | Task 2 子进程 |
| 单任务 | `job_runner` 互斥 |

## Self-review notes

- 无 TBD /「类似 Task N」省略。  
- `mode` 名与前端 `setBusy` 一致：`prepare` / `correct_check` / `correct_apply` / `replace` / `sequential` / `extract` / `extract_desc` / `paste`。  
- apply 进程内：停止按钮仍在，无进程时 stop 返回「没有进行中的操作」并解锁（`requestStop` 总会 `setBusy(false)`）。
