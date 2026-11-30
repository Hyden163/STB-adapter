#!/bin/bash
# 双击打开莫兰迪蓝橙风格的网页界面（Keynote Sorter V2，端口 8766）
cd "$(dirname "$0")"
DIR="$(pwd)"

echo "正在启动 Keynote Sorter V2 界面…"
echo "浏览器将打开：http://127.0.0.1:8766/ （含板块六：转换分镜排版）"
echo "关闭本窗口即退出。"
echo ""

/usr/bin/python3 "$DIR/ui_server.py"
status=$?
if [ "$status" -ne 0 ]; then
  echo ""
  echo "启动出错（退出码 $status）。请把上方红色英文错误发给助手。"
  echo "常见原因：端口被占用——关掉其他「开始替换」窗口后再试。"
  read -r -p "按回车键关闭…"
fi
exit "$status"
