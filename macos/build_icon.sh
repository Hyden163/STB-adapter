#!/bin/bash
# 从 macos/AppIcon-1024.png 生成 AppIcon.icns（强制 1:1 正方形，避免 Dock 图标变形）
set -e
MACOS="$(cd "$(dirname "$0")" && pwd)"
SRC="$MACOS/AppIcon-1024.png"
SQUARE="$MACOS/.AppIcon-square.png"
ICONSET="$MACOS/AppIcon.iconset"

if [ ! -f "$SRC" ]; then
  echo "缺少 $SRC，请先放置正方形或接近正方形的源图。" >&2
  exit 1
fi

ROOT_DIR="$(cd "$MACOS/.." && pwd)"

W=$(sips -g pixelWidth "$SRC" | awk '/pixelWidth:/ {print $2}')
H=$(sips -g pixelHeight "$SRC" | awk '/pixelHeight:/ {print $2}')
WORK="$SRC"
if [ "$W" != "$H" ]; then
  echo "源图 ${W}×${H}，居中裁切为正方形 …"
  if [ "$W" -gt "$H" ]; then
    SIDE=$H
  else
    SIDE=$W
  fi
  sips -c "$SIDE" "$SIDE" "$SRC" --out "$SQUARE"
  WORK="$SQUARE"
fi

if [ -x "$ROOT_DIR/.venv/bin/python" ]; then
  "$ROOT_DIR/.venv/bin/python" "$MACOS/icon_remove_bg.py" "$WORK"
fi

rm -rf "$ICONSET"
mkdir -p "$ICONSET"
sips -z 16 16     "$WORK" --out "$ICONSET/icon_16x16.png" >/dev/null
sips -z 32 32     "$WORK" --out "$ICONSET/icon_16x16@2x.png" >/dev/null
sips -z 32 32     "$WORK" --out "$ICONSET/icon_32x32.png" >/dev/null
sips -z 64 64     "$WORK" --out "$ICONSET/icon_32x32@2x.png" >/dev/null
sips -z 128 128   "$WORK" --out "$ICONSET/icon_128x128.png" >/dev/null
sips -z 256 256   "$WORK" --out "$ICONSET/icon_128x128@2x.png" >/dev/null
sips -z 256 256   "$WORK" --out "$ICONSET/icon_256x256.png" >/dev/null
sips -z 512 512   "$WORK" --out "$ICONSET/icon_256x256@2x.png" >/dev/null
sips -z 512 512   "$WORK" --out "$ICONSET/icon_512x512.png" >/dev/null
sips -z 1024 1024 "$WORK" --out "$ICONSET/icon_512x512@2x.png" >/dev/null
iconutil -c icns "$ICONSET" -o "$MACOS/AppIcon.icns"
rm -rf "$ICONSET"
rm -f "$SQUARE"

sips -z 1024 1024 "$WORK" --out "$SRC" >/dev/null
echo "已生成: $MACOS/AppIcon.icns（$(sips -g pixelWidth "$SRC" | awk '/pixelWidth:/ {print $2}')×$(sips -g pixelHeight "$SRC" | awk '/pixelHeight:/ {print $2}')）"
