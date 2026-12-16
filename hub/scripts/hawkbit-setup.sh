#!/usr/bin/env bash
# One-time hawkBit configuration: vehicles authenticate with their own target token,
# and polling is frequent enough for a demo. Uses the management API on 127.0.0.1:8081 (never public).
set -euo pipefail
cd "$(dirname "$0")/.."
# shellcheck disable=SC1091
source .env
MGMT="http://127.0.0.1:8081/rest/v1"
AUTH=(-u "${HAWKBIT_ADMIN_USER}:${HAWKBIT_ADMIN_PASSWORD}")

echo "Waiting for hawkBit..."
for _ in $(seq 1 60); do
  curl -sf "${AUTH[@]}" "$MGMT/system/configs" >/dev/null && break
  sleep 5
done

put_cfg() {
  curl -sf "${AUTH[@]}" -X PUT -H 'Content-Type: application/json' \
    -d "{\"value\": $2}" "$MGMT/system/configs/$1" >/dev/null && echo "  $1 = $2"
}
put_cfg authentication.targettoken.enabled true
put_cfg pollingTime '"00:00:30"'
put_cfg pollingOverdueTime '"00:05:00"'

echo "Software module types available (expect os and application):"
curl -sf "${AUTH[@]}" "$MGMT/softwaremoduletypes?limit=50" | python3 -c \
  'import json,sys; [print("  -", t["key"]) for t in json.load(sys.stdin)["content"]]'
echo "Distribution set types available (expect os, os_app, app):"
curl -sf "${AUTH[@]}" "$MGMT/distributionsettypes?limit=50" | python3 -c \
  'import json,sys; [print("  -", t["key"]) for t in json.load(sys.stdin)["content"]]'
