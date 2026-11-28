#!/bin/bash
# 点图标后用「终端」运行。
RESOURCES="$(cd "$(dirname "$0")/../Resources" && pwd)"
START="$RESOURCES/start.sh"
SUPPORT="${HOME}/Library/Application Support/分镜适配"

if [ ! -f "$START" ]; then
  osascript -e 'display alert "分镜适配" message "找不到启动文件。请重新安装应用。" as critical'
  exit 1
fi

mkdir -p "$SUPPORT"
LAUNCHER="$SUPPORT/启动.command"
printf '#!/bin/bash\nexec /bin/bash %q\n' "$START" > "$LAUNCHER"
chmod +x "$LAUNCHER" "$START"

if ! open "$LAUNCHER"; then
  osascript -e 'display alert "分镜适配" message "无法打开终端。请到「应用程序」里打开「终端」，再双击启动。" as critical'
  exit 1
fi
