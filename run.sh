#!/bin/bash
set -e
cd "$(dirname "$0")"
export STB_USE_PROJECT_OUTPUT=1
if [ ! -d ".venv" ]; then
  python3 -m venv .venv
  .venv/bin/pip install -r requirements.txt
fi
source .venv/bin/activate
exec .venv/bin/uvicorn backend.main:app --reload --host 127.0.0.1 --port 8765
# 日常使用请启动「分镜适配.app」；无热重载：.venv/bin/python -m backend.server
