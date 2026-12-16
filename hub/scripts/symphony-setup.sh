#!/usr/bin/env bash
# Registers the fleet in Eclipse Symphony (standalone API on 127.0.0.1:8082; state is in memory, so run this
# again after the symphony container restarts). One Target per vehicle, bound to the HTTP provider that calls
# symphony-bridge; one Solution + SolutionVersion per app release found in vehicle/releases.
# Usage: ./scripts/symphony-setup.sh APM-DBW-01 [more vehicle ids]
set -euo pipefail
cd "$(dirname "$0")/.."
API=http://127.0.0.1:8082/v1alpha2
[ $# -gt 0 ] || { echo "usage: $0 <vehicle-id> [...]"; exit 1; }
TOKEN=$(curl -sf -X POST -H 'Content-Type: application/json' -d '{"username":"admin","password":""}' "$API/users/auth" \
        | python3 -c 'import json,sys; print(json.load(sys.stdin)["accessToken"])')
post() { curl -sf -X POST -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' -d "$2" "$API/$1" >/dev/null && echo "  ok  $1"; }
for VID in "$@"; do
  T=$(echo "$VID" | tr 'A-Z' 'a-z')
  post "targets/registry/$T" "{\"metadata\":{\"name\":\"$T\"},\"spec\":{\"displayName\":\"$VID\",\"forceRedeploy\":true,
    \"properties\":{\"vehicle-id\":\"$VID\"},
    \"topologies\":[{\"bindings\":[{\"role\":\"sdv-app\",\"provider\":\"providers.target.http\",\"config\":{\"name\":\"hawkbit-bridge\"}}]}]}}"
done
for dir in ../vehicle/releases/*/; do
  m=$(ls "$dir"*.json | head -1); app=$(basename "$m" .json); rel=$(basename "$dir"); ver=${rel#"$app"-}
  sol="$app"; sv="$app-v-$ver"
  post "solutions/$sol" "{\"metadata\":{\"name\":\"$sol\"}}"
  post "solutionversions/$sv" "{\"metadata\":{\"name\":\"$sv\"},\"spec\":{\"displayName\":\"$sv\",\"rootResource\":\"$sol\",\"components\":[{\"name\":\"$app\",\"type\":\"sdv-app\",
    \"properties\":{\"http.url\":\"http://symphony-bridge:8090/deploy\",\"http.method\":\"POST\",
    \"http.body\":\"{\\\"vid\\\":\\\"$1\\\",\\\"app\\\":\\\"$app\\\",\\\"version\\\":\\\"$ver\\\",\\\"manifest\\\":\\\"$rel/$app.json\\\"}\"}}]}}"
done
curl -sf -H "Authorization: Bearer $TOKEN" "$API/targets/registry" | python3 -c 'import json,sys; print("targets:", [t["metadata"]["name"] for t in json.load(sys.stdin)])'
