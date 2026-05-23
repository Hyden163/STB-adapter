#!/bin/bash
# 生成 dist/分镜适配.app（shell 启动器 + 本机 .venv，避免 py2app alias 启动失败）
set -e
MACOS="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$MACOS/.." && pwd)"
APP_NAME="分镜适配"
DIST="$ROOT/dist"
APP="$DIST/$APP_NAME.app"
ICON="$MACOS/AppIcon.icns"
PY="$ROOT/.venv/bin/python"

if [ ! -x "$PY" ]; then
  echo "缺少 .venv，请先在项目根目录安装依赖。" >&2
  exit 1
fi

if [ ! -f "$ICON" ]; then
  echo "缺少 $ICON，请先运行 ./macos/build_icon.sh" >&2
  exit 1
fi

rm -rf "$APP"
mkdir -p "$APP/Contents/MacOS" "$APP/Contents/Resources"

printf '%s\n' "$ROOT" > "$APP/Contents/Resources/project_root.txt"

cat > "$APP/Contents/MacOS/run" <<'LAUNCHER'
#!/bin/bash
set -e
MACOS_DIR="$(cd "$(dirname "$0")" && pwd)"
RES="$(cd "$MACOS_DIR/../Resources" && pwd)"
ROOT="$(cat "$RES/project_root.txt")"
PY="$ROOT/.venv/bin/python"
LAUNCHER_PY="$ROOT/macos/launcher.py"

if [ ! -x "$PY" ]; then
  osascript -e 'display alert "分镜适配" message "找不到 Python 环境（.venv）。请保留项目目录中的 .venv，或重新运行 macos/build.sh。" as critical'
  exit 1
fi

if [ ! -f "$LAUNCHER_PY" ]; then
  osascript -e 'display alert "分镜适配" message "找不到启动脚本，请确认项目文件夹完整。" as critical'
  exit 1
fi

cd "$ROOT"
export STB_ROOT="$ROOT"
unset STB_USE_PROJECT_OUTPUT
exec "$PY" "$LAUNCHER_PY"
LAUNCHER
chmod +x "$APP/Contents/MacOS/run"

cp "$ICON" "$APP/Contents/Resources/AppIcon.icns"
printf 'APPL????' > "$APP/Contents/PkgInfo"

ROOT="$ROOT" APP="$APP" "$PY" -c "
import os
import plistlib
from pathlib import Path

app = Path(os.environ['APP'])
plist = {
    'CFBundleDevelopmentRegion': 'zh_CN',
    'CFBundleDisplayName': '分镜适配',
    'CFBundleExecutable': 'run',
    'CFBundleIconFile': 'AppIcon',
    'CFBundleIconName': 'AppIcon',
    'CFBundleIdentifier': 'com.hyden.stb-adapter',
    'CFBundleInfoDictionaryVersion': '6.0',
    'CFBundleName': '分镜适配',
    'CFBundlePackageType': 'APPL',
    'CFBundleShortVersionString': '1.1.0',
    'CFBundleVersion': '1.1.0',
    'LSMinimumSystemVersion': '10.15',
    'NSHighResolutionCapable': True,
    'NSAppleEventsUsageDescription': '需要控制 Keynote 以自动填充分镜画稿与描述。',
}
(app / 'Contents' / 'Info.plist').write_bytes(plistlib.dumps(plist))
"

echo "已生成: $APP"
echo "项目路径: $ROOT"
echo "若移动项目文件夹，请重新运行 ./macos/build.sh"
