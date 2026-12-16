#!/usr/bin/env bash
# Starts the local model server (this machine only) and downloads or resumes the model. Safe to run again.
#   ./scripts/ollama-model.sh [model]      default qwen2.5:7b
# Stop the server afterwards with:  pkill -f '[o]llama-app/bin/ollama serve'
set -euo pipefail
APP=$HOME/.local/ollama-app
MODEL=${1:-qwen2.5:7b}
export OLLAMA_HOST=127.0.0.1:11434 OLLAMA_KEEP_ALIVE=24h
[ -x "$APP/bin/ollama" ] || { echo "Ollama is not installed in $APP"; exit 1; }
if ! curl -sf -m 2 http://127.0.0.1:11434/api/version >/dev/null; then
  setsid nohup "$APP/bin/ollama" serve > "$APP/serve.log" 2>&1 < /dev/null &
  for _ in $(seq 40); do curl -sf -m 2 http://127.0.0.1:11434/api/version >/dev/null && break; read -t 1 <> <(:) || true; done
fi
"$APP/bin/ollama" pull "$MODEL"
"$APP/bin/ollama" list
