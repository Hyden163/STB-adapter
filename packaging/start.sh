#!/bin/bash
# 分镜适配 — 应用内启动（由 .app 调用）
set -euo pipefail

RESOURCES="$(cd "$(dirname "$0")" && pwd)"
APP_SRC="$RESOURCES/app-src"
PORT=8766

echo "========================================"
echo "  分镜适配"
echo "========================================"
echo
echo "关闭本窗口即退出。"
echo

if [ ! -d "$APP_SRC" ]; then
  echo "找不到程序文件。请重新安装应用。"
  read -r -p "按回车键关闭…"
  exit 1
fi

cd "$APP_SRC"

PY="/usr/bin/python3"
if [ ! -x "$PY" ]; then
  echo "未找到 /usr/bin/python3。请先安装 macOS 自带的 Python 3。"
  read -r -p "按回车键关闭…"
  exit 1
fi

ensure_mod() {
  local mod="$1"
  local pkg="$2"
  if "$PY" -c "import ${mod}" >/dev/null 2>&1; then
    return 0
  fi
  echo "正在安装 ${pkg}（只需一次）…"
  "$PY" -m pip install --user "$pkg" || {
    echo "安装 ${pkg} 失败。请联网后再试。"
    read -r -p "按回车键关闭…"
    exit 1
  }
}

ensure_mod PIL Pillow
ensure_mod pypdf pypdf

echo "浏览器将打开：http://127.0.0.1:${PORT}/"
echo "----------------------------------------"
echo

exec "$PY" "$APP_SRC/ui_server.py"
