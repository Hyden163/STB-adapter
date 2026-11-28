#!/bin/bash
# 启动本机 Qwen2.5-1.5B（llama-server），并写入 Doc/llm_correct.json
cd "$(dirname "$0")"
DOC_DIR="$(pwd)/Doc"
mkdir -p "$DOC_DIR"

PORT=18780
MODEL="/Users/Hyden/Working Space/WB Vibe coding/Matrix/LLM/qwen2.5-1.5b-instruct-q4_k_m.gguf"
LLAMA_DIR="/Users/Hyden/Working Space/WB Vibe coding/Matrix/tools/llama-b11870"
SERVER="$LLAMA_DIR/llama-server"
LOG="/tmp/keynote-local-llm.log"
PID_FILE="/tmp/keynote-local-llm.pid"

echo "========================================"
echo "  Keynote Sorter — 启动本地纠错模型"
echo "========================================"
echo ""

if [[ ! -f "$MODEL" ]]; then
  echo "找不到模型文件："
  echo "  $MODEL"
  echo "请确认已下载 qwen2.5-1.5b-instruct-q4_k_m.gguf"
  read -r -p "按回车关闭…" _
  exit 1
fi

if [[ ! -x "$SERVER" ]]; then
  echo "找不到 llama-server："
  echo "  $SERVER"
  read -r -p "按回车关闭…" _
  exit 1
fi

# 写入本应用配置（两个 Keynote 项目都用同一端口）
python3 - "$DOC_DIR/llm_correct.json" "$PORT" "$MODEL" <<'PY'
import json, sys
from pathlib import Path
path = Path(sys.argv[1])
port = sys.argv[2]
model = sys.argv[3]
payload = {
    "api_key": "local",
    "base_url": f"http://127.0.0.1:{port}/v1",
    "model": model,
}
path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(f"已写入配置：{path}")
PY

# 若已在跑且健康，直接复用
if curl -sf "http://127.0.0.1:${PORT}/health" >/dev/null 2>&1; then
  echo "本地模型已在运行（端口 ${PORT}）。"
  echo "可回到浏览器，在「描述修正」点「开始检查」。"
  echo ""
  read -r -p "按回车关闭本窗口（不要关掉模型进程）…" _
  exit 0
fi

# 清掉同端口旧进程
if [[ -f "$PID_FILE" ]]; then
  oldpid="$(cat "$PID_FILE" 2>/dev/null || true)"
  if [[ -n "$oldpid" ]]; then
    kill "$oldpid" 2>/dev/null || true
  fi
fi
pkill -f "llama-server.*--port ${PORT}" 2>/dev/null || true
sleep 1

echo "正在加载模型（首次约几十秒）…"
echo "模型：$MODEL"
echo "日志：$LOG"
echo ""

cd "$LLAMA_DIR" || exit 1
nohup ./llama-server -m "$MODEL" --host 127.0.0.1 --port "$PORT" -c 4096 -ngl 0 \
  >"$LOG" 2>&1 &
echo $! >"$PID_FILE"

ready=0
for i in $(seq 1 90); do
  if curl -sf "http://127.0.0.1:${PORT}/health" >/dev/null 2>&1; then
    ready=1
    break
  fi
  # 进程挂了
  if ! kill -0 "$(cat "$PID_FILE")" 2>/dev/null; then
    echo "启动失败。最近日志："
    tail -40 "$LOG" 2>/dev/null || true
    read -r -p "按回车关闭…" _
    exit 1
  fi
  printf "."
  sleep 2
done
echo ""

if [[ "$ready" -ne 1 ]]; then
  echo "等待超时。请打开日志查看：$LOG"
  read -r -p "按回车关闭…" _
  exit 1
fi

echo ""
echo "本地纠错模型已就绪。"
echo "  地址：http://127.0.0.1:${PORT}/v1"
echo "请保持本窗口打开（关掉会停模型）。"
echo "然后回到 Keynote Sorter 界面，点「开始检查」。"
echo ""
echo "结束使用：关闭本窗口，或在终端执行："
echo "  kill \$(cat $PID_FILE)"
echo ""

# 前台挂住，关窗口即结束（并尽量杀掉子进程）
trap 'kill "$(cat "$PID_FILE" 2>/dev/null)" 2>/dev/null; exit 0' EXIT INT TERM
while kill -0 "$(cat "$PID_FILE" 2>/dev/null)" 2>/dev/null; do
  sleep 5
done
echo "模型进程已退出。"
read -r -p "按回车关闭…" _
