#!/bin/bash
cd "$(dirname "$0")"
echo "========================================"
echo "  纠错已改为「本地模型」"
echo "========================================"
echo ""
echo "请双击同目录下的：「启动本地纠错模型.command」"
echo "不再需要火山引擎 / 豆包 API Key。"
echo ""
read -r -p "按回车打开启动脚本说明后关闭…" _
open "./启动本地纠错模型.command" 2>/dev/null || true
