#!/bin/bash
# 双击：打包并覆盖 Hub 里的「分镜适配.app」
cd "$(dirname "$0")"
bash tools/build_dmg.sh
echo
read -r -p "按回车关闭…"
