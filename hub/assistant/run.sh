#!/usr/bin/env bash
# Starts the vehicle assistant (two Eclipse LMOS ARC agents on the local model). Safe to run again.
#   ./assistant/run.sh          start (Ollama first if it is not running)
#   ./assistant/run.sh stop     stop the assistant (Ollama keeps running; stop it with: pkill -f '[o]llama-app/bin/ollama serve')
# The service listens only on the hub's Docker network address (172.18.0.1), so the hub API reaches it and your
# Wi-Fi/LAN cannot. The hub API needs   ASSISTANT_URL=http://172.18.0.1:8087   in hub/.env.
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
ROOT=$HOME/.local/lmos
export JAVA_HOME=$ROOT/jdk JBANG_DIR=$ROOT/home PATH=$ROOT/jdk/bin:$ROOT/jbang/bin:$PATH
BIND=${ASSISTANT_BIND:-$(docker network inspect sdv-hub_default --format '{{(index .IPAM.Config 0).Gateway}}' 2>/dev/null || echo 172.18.0.1)}
PORT=${ASSISTANT_PORT:-8087}
LOG=$HERE/assistant.log

if [ "${1:-}" = "stop" ]; then
  PID=$(ss -ltnp 2>/dev/null | grep ":$PORT " | grep -o 'pid=[0-9]*' | head -1 | cut -d= -f2 || true)
  [ -n "$PID" ] && kill "$PID" && echo "assistant stopped" || echo "assistant was not running"
  exit 0
fi

# model server: this machine only, model stays loaded so the first answer is fast
if ! curl -sf -m 2 http://127.0.0.1:11434/api/version >/dev/null; then
  OLLAMA_HOST=127.0.0.1:11434 OLLAMA_KEEP_ALIVE=24h setsid nohup "$ROOT/../ollama-app/bin/ollama" serve > "$HOME/.local/ollama-app/serve.log" 2>&1 < /dev/null &
  for _ in $(seq 40); do curl -sf -m 2 http://127.0.0.1:11434/api/version >/dev/null && break; read -t 1 <> <(:) || true; done
fi
if curl -sf -m 2 "http://$BIND:$PORT/health" >/dev/null; then echo "assistant already running on $BIND:$PORT"; exit 0; fi
cd "$HERE"
ASSISTANT_BIND=$BIND ASSISTANT_PORT=$PORT setsid nohup jbang VehicleAssistant.kt > "$LOG" 2>&1 < /dev/null &
for _ in $(seq 150); do curl -sf -m 2 "http://$BIND:$PORT/health" >/dev/null && { echo "assistant running on $BIND:$PORT"; echo "warm the model: first answer after a restart takes about a minute"; exit 0; }; read -t 2 <> <(:) || true; done
echo "assistant did not start; see $LOG"; tail -5 "$LOG"; exit 1
