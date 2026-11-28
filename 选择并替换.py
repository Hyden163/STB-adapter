#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Keynote 分镜替换 — 选择模版、PNG 文件夹、分镜描述后开始替换。"""

from __future__ import annotations

import os
import subprocess
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

APP_DIR = Path(__file__).resolve().parent
SCRIPT = APP_DIR / "replace_keynote_images.applescript"


class App(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("Keynote 分镜替换")
        self.minsize(640, 360)
        self.geometry("720x400")

        self.template_var = tk.StringVar()
        self.png_var = tk.StringVar()
        self.desc_var = tk.StringVar()
        self.status_var = tk.StringVar(value="请分别选择模版、PNG 文件夹和分镜描述文件，然后点击「开始替换」。")

        self._prefill_defaults()
        self._build_ui()

    def _prefill_defaults(self) -> None:
        doc = APP_DIR / "Doc"
        template = doc / "模版.key"
        png_dir = doc / "PNG"
        if template.is_file():
            self.template_var.set(str(template))
        if png_dir.is_dir():
            self.png_var.set(str(png_dir))
        for name in ("分镜描述.rtf", "分镜描述.txt", "分镜描述.text", "分镜描述.md"):
            p = doc / name
            if p.is_file():
                self.desc_var.set(str(p))
                break

    def _build_ui(self) -> None:
        pad = {"padx": 12, "pady": 8}
        root = ttk.Frame(self, padding=16)
        root.pack(fill=tk.BOTH, expand=True)

        ttk.Label(root, text="Keynote 分镜替换", font=("PingFang SC", 18)).pack(anchor=tk.W, pady=(0, 12))

        self._add_row(root, "模版文件（.key）", self.template_var, self._pick_template, pad)
        self._add_row(root, "PNG 文件夹", self.png_var, self._pick_png, pad)
        self._add_row(root, "分镜描述文件", self.desc_var, self._pick_desc, pad)

        btn_row = ttk.Frame(root)
        btn_row.pack(fill=tk.X, pady=(16, 8))
        self.run_btn = ttk.Button(btn_row, text="开始替换", command=self._start_run)
        self.run_btn.pack(side=tk.LEFT)
        ttk.Button(btn_row, text="退出", command=self.destroy).pack(side=tk.LEFT, padx=(8, 0))

        ttk.Label(root, textvariable=self.status_var, wraplength=680, justify=tk.LEFT).pack(
            anchor=tk.W, fill=tk.X, pady=(8, 0)
        )

        self.log = tk.Text(root, height=8, wrap=tk.WORD)
        self.log.pack(fill=tk.BOTH, expand=True, pady=(8, 0))
        self.log.configure(state=tk.DISABLED)

    def _add_row(self, parent, label, var, command, pad) -> None:
        frame = ttk.Frame(parent)
        frame.pack(fill=tk.X, **pad)
        ttk.Label(frame, text=label, width=18).pack(side=tk.LEFT)
        entry = ttk.Entry(frame, textvariable=var)
        entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 8))
        ttk.Button(frame, text="选择…", command=command, width=8).pack(side=tk.RIGHT)

    def _pick_template(self) -> None:
        initial = self.template_var.get() or str(APP_DIR)
        path = filedialog.askopenfilename(
            title="选择 Keynote 模版文件",
            initialdir=str(Path(initial).parent if Path(initial).suffix else initial),
            filetypes=[("Keynote 文件", "*.key"), ("所有文件", "*.*")],
        )
        if path:
            self.template_var.set(path)

    def _pick_png(self) -> None:
        initial = self.png_var.get() or str(APP_DIR)
        path = filedialog.askdirectory(title="选择 PNG 文件夹", initialdir=initial)
        if path:
            self.png_var.set(path)

    def _pick_desc(self) -> None:
        initial = self.desc_var.get() or str(APP_DIR)
        path = filedialog.askopenfilename(
            title="选择分镜描述文件",
            initialdir=str(Path(initial).parent if Path(initial).suffix else initial),
            filetypes=[
                ("文本/RTF", "*.rtf *.txt *.text *.md"),
                ("RTF", "*.rtf"),
                ("纯文本", "*.txt"),
                ("所有文件", "*.*"),
            ],
        )
        if path:
            self.desc_var.set(path)

    def _append_log(self, text: str) -> None:
        self.log.configure(state=tk.NORMAL)
        self.log.insert(tk.END, text + "\n")
        self.log.see(tk.END)
        self.log.configure(state=tk.DISABLED)

    def _set_status(self, text: str) -> None:
        self.status_var.set(text)

    def _start_run(self) -> None:
        template = self.template_var.get().strip()
        png_dir = self.png_var.get().strip()
        desc = self.desc_var.get().strip()

        if not template or not Path(template).is_file():
            messagebox.showerror("缺少模版", "请先选择有效的模版 .key 文件。")
            return
        if not png_dir or not Path(png_dir).is_dir():
            messagebox.showerror("缺少 PNG 文件夹", "请先选择有效的 PNG 文件夹。")
            return
        if not desc or not Path(desc).is_file():
            messagebox.showerror("缺少分镜描述", "请先选择有效的分镜描述文件。")
            return
        if not SCRIPT.is_file():
            messagebox.showerror("缺少脚本", f"找不到：{SCRIPT}")
            return

        self.run_btn.configure(state=tk.DISABLED)
        self._set_status("正在替换，请稍候（不要关闭 Keynote 弹出的窗口）…")
        self._append_log("—— 开始 ——")
        self._append_log(f"模版：{template}")
        self._append_log(f"PNG：{png_dir}")
        self._append_log(f"描述：{desc}")

        threading.Thread(
            target=self._run_worker,
            args=(template, png_dir, desc),
            daemon=True,
        ).start()

    def _run_worker(self, template: str, png_dir: str, desc: str) -> None:
        env = os.environ.copy()
        try:
            proc = subprocess.run(
                ["osascript", str(SCRIPT), template, png_dir, desc, str(APP_DIR)],
                capture_output=True,
                text=True,
                env=env,
            )
            out = (proc.stdout or "").strip()
            err = (proc.stderr or "").strip()
            if proc.returncode == 0:
                msg = out or "完成。"
                self.after(0, lambda: self._on_success(msg))
            else:
                detail = err or out or f"退出码 {proc.returncode}"
                self.after(0, lambda: self._on_failure(detail))
        except Exception as exc:  # noqa: BLE001
            self.after(0, lambda: self._on_failure(str(exc)))

    def _on_success(self, msg: str) -> None:
        self.run_btn.configure(state=tk.NORMAL)
        self._set_status(msg)
        self._append_log(msg)
        self._append_log("—— 结束 ——")
        messagebox.showinfo("完成", msg)

    def _on_failure(self, detail: str) -> None:
        self.run_btn.configure(state=tk.NORMAL)
        self._set_status("替换失败，请查看下方日志。")
        self._append_log("失败：" + detail)
        self._append_log("—— 结束 ——")
        messagebox.showerror(
            "替换失败",
            detail + "\n\n若提示权限，请到「系统设置 → 隐私与安全性 → 自动化」允许控制 Keynote。",
        )


def main() -> None:
    app = App()
    app.mainloop()


if __name__ == "__main__":
    main()
