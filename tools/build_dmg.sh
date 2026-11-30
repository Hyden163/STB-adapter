#!/bin/bash
# 打包「分镜适配」为 Mac .app + .dmg，并替换本机 Hub 里的旧版
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PKG="$ROOT/packaging"
DIST="$ROOT/dist"
APP_NAME="分镜适配"
APP="$DIST/${APP_NAME}.app"
DMG="$DIST/${APP_NAME}.dmg"
STAGE="$DIST/dmg-stage"
HUB="/Applications/Hyden's Vibecoding Hub"
HUB_APP="$HUB/${APP_NAME}.app"
VERSION_SHORT="V3_26_11"
VERSION_NUM="3.26.11"

echo "==> 项目：$ROOT"
echo "==> 输出：$DIST"

if [ ! -f "$PKG/AppIcon.icns" ]; then
  echo "缺少 packaging/AppIcon.icns"
  exit 1
fi
if [ ! -f "$PKG/macos_launcher.sh" ] || [ ! -f "$PKG/start.sh" ]; then
  echo "缺少 packaging 启动脚本"
  exit 1
fi

mkdir -p "$DIST"
rm -rf "$APP" "$STAGE" "$DMG"

echo "==> 组装 ${APP_NAME}.app …"
mkdir -p "$APP/Contents/MacOS" "$APP/Contents/Resources/app-src"

cat > "$APP/Contents/Info.plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>CFBundleDevelopmentRegion</key>
  <string>zh_CN</string>
  <key>CFBundleDisplayName</key>
  <string>${APP_NAME}</string>
  <key>CFBundleExecutable</key>
  <string>${APP_NAME}</string>
  <key>CFBundleIconFile</key>
  <string>AppIcon</string>
  <key>CFBundleIconName</key>
  <string>AppIcon</string>
  <key>CFBundleIdentifier</key>
  <string>com.hyden.stb-adapter</string>
  <key>CFBundleInfoDictionaryVersion</key>
  <string>6.0</string>
  <key>CFBundleName</key>
  <string>${APP_NAME}</string>
  <key>CFBundlePackageType</key>
  <string>APPL</string>
  <key>CFBundleShortVersionString</key>
  <string>${VERSION_SHORT}</string>
  <key>CFBundleVersion</key>
  <string>${VERSION_NUM}</string>
  <key>LSMinimumSystemVersion</key>
  <string>10.15</string>
  <key>NSHighResolutionCapable</key>
  <true/>
  <key>NSAppleEventsUsageDescription</key>
  <string>需要控制 Keynote 以自动填充分镜画稿与描述。</string>
</dict>
</plist>
PLIST

printf 'APPL????' > "$APP/Contents/PkgInfo"
cp "$PKG/AppIcon.icns" "$APP/Contents/Resources/AppIcon.icns"
cp "$PKG/start.sh" "$APP/Contents/Resources/start.sh"
cp "$PKG/macos_launcher.sh" "$APP/Contents/MacOS/${APP_NAME}"
chmod +x "$APP/Contents/MacOS/${APP_NAME}" "$APP/Contents/Resources/start.sh"

rsync -a \
  --exclude '.git' \
  --exclude '.gitignore' \
  --exclude '.DS_Store' \
  --exclude '__pycache__' \
  --exclude '*.pyc' \
  --exclude 'dist' \
  --exclude 'packaging' \
  --exclude 'tools' \
  --exclude '制作DMG.command' \
  --exclude 'Doc/Temp files' \
  --exclude 'Doc/PNG' \
  --exclude 'Doc/画稿' \
  --exclude 'Doc/llm_correct.json' \
  --exclude 'Doc/分镜_已粘贴.key' \
  "$ROOT/" "$APP/Contents/Resources/app-src/"

mkdir -p "$APP/Contents/Resources/app-src/Doc/PNG" "$APP/Contents/Resources/app-src/Doc/画稿"

echo "==> 制作 DMG …"
mkdir -p "$STAGE"
cp -R "$APP" "$STAGE/"
ln -s /Applications "$STAGE/Applications"
cat > "$STAGE/使用说明.txt" <<'TXT'
分镜适配 — 安装说明
====================

1. 打开本磁盘，把「分镜适配」拖到「Applications」（应用程序）。
2. 若你平时把应用放在「Hyden's Vibecoding Hub」文件夹，请拖到那个文件夹里覆盖旧版。
3. 本机需要 python3（macOS 自带即可）。
4. 双击打开 → 会弹出「终端」窗口 → 浏览器打开 http://127.0.0.1:8766/
5. 首次使用纠错功能：在终端里运行应用内的「设定纠错密钥.command」，或把密钥文件放到应用里的 Doc/llm_correct.json。

用完后关闭终端窗口即退出。
TXT

TMP_DMG="$DIST/_temp.dmg"
rm -f "$TMP_DMG" "$DMG"
if hdiutil create -volname "$APP_NAME" -srcfolder "$STAGE" -ov -format UDZO -imagekey zlib-level=9 "$DMG"; then
  echo "DMG 已生成：$DMG"
else
  echo "hdiutil 失败，改为生成 ZIP …"
  ZIP_FILE="$DIST/${APP_NAME}-安装包.zip"
  rm -f "$ZIP_FILE"
  ditto -c -k --sequesterRsrc --keepParent "$STAGE" "$ZIP_FILE"
  echo "ZIP 已生成：$ZIP_FILE"
fi
rm -rf "$STAGE"

echo "==> 安装到本机 Hub …"
osascript -e 'tell application "分镜适配" to quit' >/dev/null 2>&1 || true
sleep 1
if pgrep -f "ui_server.py" >/dev/null 2>&1; then
  pkill -f "/ui_server.py" >/dev/null 2>&1 || true
  sleep 1
fi

mkdir -p "$HUB"
rm -rf "$HUB_APP"
cp -R "$APP" "$HUB_APP"
xattr -cr "$HUB_APP" 2>/dev/null || true

if [ -f "$ROOT/Doc/llm_correct.json" ]; then
  mkdir -p "$HUB_APP/Contents/Resources/app-src/Doc"
  cp "$ROOT/Doc/llm_correct.json" "$HUB_APP/Contents/Resources/app-src/Doc/llm_correct.json"
  echo "已把本机纠错密钥拷进已安装的应用（未打进 dmg）。"
fi

echo
echo "完成"
echo "   App: $APP"
echo "   Hub: $HUB_APP"
ls -lh "$APP" 2>/dev/null || true
ls -lh "$DMG" 2>/dev/null || true
