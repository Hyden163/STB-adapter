#!/bin/bash
# 在项目根目录生成 dist/分镜适配.app
set -e
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

PY="$ROOT/.venv/bin/python"

if [ ! -x "$PY" ]; then
  python3 -m venv .venv
fi

pip_cmd() {
  "$PY" -m pip "$@"
}

echo "==> 升级 pip / wheel …"
pip_cmd install --upgrade pip wheel

echo "==> 安装项目依赖 …"
pip_cmd install -r requirements.txt

echo "==> 安装 macOS 依赖（rumps 菜单栏）…"
if ! pip_cmd install --only-binary=:all: "pyobjc-core==10.3.2" "pyobjc-framework-Cocoa==10.3.2" "rumps==0.4.0" 2>/dev/null; then
  pip_cmd install -r requirements-macos.txt || {
    echo "macOS 依赖安装失败。" >&2
    exit 1
  }
fi

if ! "$PY" -c "import rumps" 2>/dev/null; then
  echo "错误: 未安装 rumps。请执行: .venv/bin/python -m pip install -r requirements-macos.txt" >&2
  exit 1
fi

if [ ! -f "$ROOT/macos/AppIcon.icns" ]; then
  echo "==> 生成应用图标 …"
  chmod +x "$ROOT/macos/build_icon.sh"
  "$ROOT/macos/build_icon.sh"
fi

echo "==> 生成 .app …"
chmod +x "$ROOT/macos/make_app_bundle.sh"
"$ROOT/macos/make_app_bundle.sh"

echo ""
echo "已生成: $ROOT/dist/分镜适配.app"
echo "请用新应用替换「应用程序」中的旧版（先退出旧应用再拖入）。"
echo "注意: 项目文件夹须保留在原路径，且内含 .venv。"
