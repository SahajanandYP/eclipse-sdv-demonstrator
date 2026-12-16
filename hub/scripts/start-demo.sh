#!/usr/bin/env bash
# One command to bring up everything on the Jetson for the demo. Safe to run again (it skips what is already running).
#
#   ./scripts/start-demo.sh                 hub, public address, Symphony, assistant, fleet console
#   ./scripts/start-demo.sh --dashboard     also start the web cockpit on http://127.0.0.1:8888
#   ./scripts/start-demo.sh --no-assistant  skip the AI assistant (saves memory, no AI health text)
#   ./scripts/start-demo.sh status          only show what is running
#   ./scripts/start-demo.sh stop            stop console, dashboard and assistant (hub containers keep running)
#
# Needs: Docker, Tailscale (logged in, Funnel allowed). Network: use the phone hotspot; the college Wi-Fi blocks Tailscale.
# The only step that may ask for your sudo password is the Funnel set-up, and only if Funnel is off. Type it yourself.
set -u
HUB=$(cd "$(dirname "$0")/.." && pwd)
VID=${VID:-APM-DBW-01}
PUBLIC=${PUBLIC:-https://hub.example.com}
CONSOLE_PORT=8890
DASH_PORT=8888
LOGS=$HUB/demo-logs
mkdir -p "$LOGS"

WITH_ASSISTANT=1; WITH_DASH=0; MODE=start
for a in "$@"; do
  case "$a" in
    --no-assistant) WITH_ASSISTANT=0 ;;
    --dashboard) WITH_DASH=1 ;;
    status) MODE=status ;;
    stop) MODE=stop ;;
    -h|--help) sed -n '2,12p' "$0"; exit 0 ;;
    *) echo "unknown option: $a"; exit 1 ;;
  esac
done

ok()   { printf '  [ OK ] %s\n' "$*"; }
warn() { printf '  [WARN] %s\n' "$*"; }
bad()  { printf '  [FAIL] %s\n' "$*"; }
step() { printf '\n== %s\n' "$*"; }
listening() { ss -ltn 2>/dev/null | grep -q ":$1 "; }
wait_for() { # wait_for <seconds> <command...>
  local n=$1; shift
  for _ in $(seq "$n"); do "$@" >/dev/null 2>&1 && return 0; sleep 1; done
  return 1
}
public_health() { curl --doh-url https://dns.google/dns-query -s -m 8 -o /dev/null -w '%{http_code}' "$PUBLIC/api/v1/healthz" 2>/dev/null; }
assistant_bind() { docker network inspect sdv-hub_default --format '{{(index .IPAM.Config 0).Gateway}}' 2>/dev/null || echo 172.18.0.1; }

show_status() {
  step "Status"
  docker compose -f "$HUB/docker-compose.yml" ps --format '{{.Service}}: {{.Status}}' 2>/dev/null | sed 's/^/  /' || warn "docker compose not available"
  [ "$(public_health)" = "200" ] && ok "public hub answers: $PUBLIC" || warn "public hub does not answer yet: $PUBLIC"
  curl -sf -m 3 http://127.0.0.1:11434/api/version >/dev/null && ok "Ollama (model server) running" || warn "Ollama not running"
  curl -sf -m 3 "http://$(assistant_bind):8087/health" >/dev/null && ok "assistant running" || warn "assistant not running"
  listening $CONSOLE_PORT && ok "fleet console: http://127.0.0.1:$CONSOLE_PORT" || warn "fleet console not running"
  listening $DASH_PORT && ok "web cockpit: http://127.0.0.1:$DASH_PORT" || warn "web cockpit not running (optional)"
  df -h / | awk 'NR==2{print "  disk: " $4 " free (" $5 " used)"}'
}

if [ "$MODE" = status ]; then show_status; exit 0; fi

if [ "$MODE" = stop ]; then
  step "Stopping console, dashboard and assistant"
  for p in $CONSOLE_PORT $DASH_PORT; do
    pid=$(ss -ltnp 2>/dev/null | grep ":$p " | grep -o 'pid=[0-9]*' | head -1 | cut -d= -f2)
    [ -n "$pid" ] && kill "$pid" && echo "  stopped process on port $p"
  done
  "$HUB/assistant/run.sh" stop || true
  echo "  Hub containers keep running. Stop them with: cd $HUB && docker compose down"
  exit 0
fi

# 1. network and Tailscale ------------------------------------------------------------------------------------------
step "1/6 Network and Tailscale"
if command -v tailscale >/dev/null 2>&1 && tailscale status >/dev/null 2>&1; then
  ok "Tailscale connected"
else
  bad "Tailscale is not connected. Connect to the phone hotspot, then run: sudo systemctl restart tailscaled (type the password yourself)"
fi
if curl -s -m 5 -o /dev/null https://dns.google/ ; then ok "internet reachable"; else bad "no internet; switch to the phone hotspot"; fi

# 2. hub containers ---------------------------------------------------------------------------------------------------
step "2/6 Hub containers (mosquitto, postgres, api, hawkBit, registry, caddy, Symphony, bridge)"
( cd "$HUB" && docker compose up -d ) >"$LOGS/compose.log" 2>&1 && ok "docker compose up" || { bad "docker compose failed; see $LOGS/compose.log"; tail -5 "$LOGS/compose.log"; }
if wait_for 60 curl -sf -m 3 http://127.0.0.1:8080/api/v1/healthz; then ok "hub API healthy (local)"; else warn "hub API not healthy after 60 s; check: docker compose logs api"; fi

# 3. public address ---------------------------------------------------------------------------------------------------
step "3/6 Public address (Tailscale Funnel)"
if tailscale funnel status 2>/dev/null | grep -qi "funnel on"; then
  ok "Funnel already on"
else
  echo "  Funnel is off; running publish-funnel.sh (may ask for your sudo password)"
  "$HUB/scripts/publish-funnel.sh" >"$LOGS/funnel.log" 2>&1 && ok "Funnel started" || { bad "Funnel failed; see $LOGS/funnel.log"; tail -5 "$LOGS/funnel.log"; }
fi
code=$(public_health)
[ "$code" = "200" ] && ok "public hub answers 200: $PUBLIC" || warn "public hub returned '${code:-none}'; may need a minute, or the network blocks Tailscale"

# 4. Symphony -----------------------------------------------------------------------------------------------------------
step "4/6 Symphony (desired state; its memory is empty after a restart)"
if wait_for 60 curl -s -m 3 -o /dev/null http://127.0.0.1:8082/v1alpha2/greetings; then
  ( cd "$HUB" && ./scripts/symphony-setup.sh "$VID" ) >"$LOGS/symphony.log" 2>&1 && ok "registered $VID in Symphony" || { warn "symphony-setup failed; see $LOGS/symphony.log"; tail -5 "$LOGS/symphony.log"; }
else
  warn "Symphony API not answering on 127.0.0.1:8082 (try: docker compose restart symphony, then run this script again)"
fi

# 5. assistant ------------------------------------------------------------------------------------------------------------
step "5/6 AI assistant"
if [ "$WITH_ASSISTANT" = 1 ]; then
  "$HUB/assistant/run.sh" >"$LOGS/assistant.log" 2>&1 && ok "assistant running (first answer after a start takes about a minute)" || { bad "assistant did not start; see $HUB/assistant/assistant.log"; tail -5 "$LOGS/assistant.log"; }
else
  echo "  skipped (--no-assistant)"
fi

# 6. consoles ---------------------------------------------------------------------------------------------------------------
step "6/6 Fleet console and cockpit"
if listening $CONSOLE_PORT; then
  ok "fleet console already running"
else
  ( cd "$HUB/fleet-console" && setsid nohup python3 server.py >"$LOGS/console.log" 2>&1 < /dev/null & )
  wait_for 15 bash -c "ss -ltn | grep -q ':$CONSOLE_PORT '" && ok "fleet console started" || warn "fleet console did not start; see $LOGS/console.log"
fi
if [ "$WITH_DASH" = 1 ]; then
  if listening $DASH_PORT; then ok "web cockpit already running"; else
    ( cd "$HUB" && setsid nohup python3 ./scripts/web-dashboard.py >"$LOGS/dashboard.log" 2>&1 < /dev/null & )
    wait_for 15 bash -c "ss -ltn | grep -q ':$DASH_PORT '" && ok "web cockpit started" || warn "web cockpit did not start; see $LOGS/dashboard.log"
  fi
fi

show_status
cat <<EOF

Next: boot the vehicle VM (only one VM with id $VID). It should show online in the console within about a minute.
  Console : http://127.0.0.1:$CONSOLE_PORT   (hub admin login)
  Public  : $PUBLIC   (owner app)
  Logs    : $LOGS
  Stop    : $0 stop
EOF
