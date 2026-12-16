#!/usr/bin/env bash
# Desired state: "vehicle <VID> should run <app> <version>". Creates a Symphony Instance; Symphony calls the
# bridge, which offers the update through hawkBit; the vehicle asks for consent and Kanto installs it.
# Usage: ./scripts/symphony-deploy.sh APM-DBW-01 vehicle-gateway 1.1.0
set -euo pipefail
API=http://127.0.0.1:8082/v1alpha2
VID="${1:?vehicle id}"; APP="${2:?app name}"; VER="${3:?version}"
T=$(echo "$VID" | tr 'A-Z' 'a-z'); INST="$APP-$T"
TOKEN=$(curl -sf -X POST -H 'Content-Type: application/json' -d '{"username":"admin","password":""}' "$API/users/auth" \
        | python3 -c 'import json,sys; print(json.load(sys.stdin)["accessToken"])')
curl -sf -X POST -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
  -d "{\"metadata\":{\"name\":\"$INST\"},\"spec\":{\"displayName\":\"$INST\",\"solutionversion\":\"$APP:$VER\",\"parameters\":{\"vid\":\"$VID\"},\"target\":{\"name\":\"$T\"}}}" \
  "$API/instances/$INST" >/dev/null && echo "Instance $INST created (desired: $APP $VER on $VID)"
sleep 5
curl -sf -H "Authorization: Bearer $TOKEN" "$API/instances/$INST" | python3 -c \
  'import json,sys; d=json.load(sys.stdin); print("status:", json.dumps(d.get("status",{}).get("provisioningStatus", d.get("status")))[:400])'
