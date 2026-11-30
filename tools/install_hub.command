#!/bin/bash
# 双击本文件：把 dist/分镜适配.app 装进 Hyden's Vibecoding Hub
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
SRC="$ROOT/dist/分镜适配.app"
HUB="/Applications/Hyden's Vibecoding Hub"
HUB_APP="$HUB/分镜适配.app"

if [ ! -d "$SRC" ]; then
  echo "还没有打包好的应用，先运行："
  echo "  bash \"$ROOT/tools/build_dmg.sh\""
  echo "或双击项目里的「制作DMG.command」。"
  read -r -p "按回车关闭…"
  exit 1
fi

echo "正在安装到：$HUB_APP"
osascript -e 'tell application "分镜适配" to quit' >/dev/null 2>&1 || true
sleep 1
mkdir -p "$HUB"
rm -rf "$HUB_APP"
cp -R "$SRC" "$HUB_APP"
xattr -cr "$HUB_APP" 2>/dev/null || true

if [ -f "$ROOT/Doc/llm_correct.json" ]; then
  mkdir -p "$HUB_APP/Contents/Resources/app-src/Doc"
  cp "$ROOT/Doc/llm_correct.json" "$HUB_APP/Contents/Resources/app-src/Doc/llm_correct.json"
  echo "已拷入纠错密钥。"
fi

VER=$(defaults read "$HUB_APP/Contents/Info" CFBundleShortVersionString 2>/dev/null || echo "?")
echo "完成。Hub 版本：$VER"
echo "请从 Hub 重新打开「分镜适配」。"
read -r -p "按回车关闭…"
