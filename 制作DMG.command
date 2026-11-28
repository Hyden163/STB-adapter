#!/bin/bash
# 双击：把本项目打成「分镜适配.app」和 .dmg，并替换本机 Hub 里的旧版
cd "$(dirname "$0")"
bash "./tools/build_dmg.sh"
status=$?
echo ""
if [ "$status" -ne 0 ]; then
  echo "打包失败（退出码 $status）。请把上方红色英文发给助手。"
else
  echo "完成。可在 dist 文件夹里找到「分镜适配.app」和「分镜适配.dmg」。"
  open "./dist" 2>/dev/null || true
fi
read -r -p "按回车键关闭…"
exit "$status"
