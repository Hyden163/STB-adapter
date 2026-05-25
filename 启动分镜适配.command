#!/bin/bash
# 双击本文件即可在本地启动工作台（http://127.0.0.1:8765）
# 关闭此终端窗口或按 Ctrl+C 可停止服务

set -e
cd "$(dirname "$0")"

if ! command -v python3 >/dev/null 2>&1; then
  echo "未找到 python3，请先安装 Python 3。"
  read -r -p "按回车键关闭…" _
  exit 1
fi

echo "正在启动分镜适配（开发模式）…"
echo "浏览器将打开 http://127.0.0.1:8765"
echo "停止服务：在本窗口按 Ctrl+C"
echo ""

(sleep 2 && open "http://127.0.0.1:8765") &

chmod +x run.sh 2>/dev/null || true
exec ./run.sh
