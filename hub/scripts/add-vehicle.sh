#!/usr/bin/env bash
# Registers a vehicle: MQTT login (username = vehicle id), hawkBit target with its own token,
# and writes vehicles/<vid>.sdv.conf — the file that goes to /data/etc/sdv/sdv.conf on that vehicle.
# Usage: ./scripts/add-vehicle.sh APM-DBW-01
set -euo pipefail
cd "$(dirname "$0")/.."
# shellcheck disable=SC1091
source .env
VID="${1:?give a vehicle id, e.g. APM-DBW-01}"
[[ "$VID" =~ ^[A-Za-z0-9._-]+$ ]] || { echo "Vehicle id may contain only letters, digits, dot, dash, underscore"; exit 1; }

rand() { openssl rand -base64 30 | tr -d '/+=' | cut -c1-28; }
MQTT_PASS=$(rand)
DDI_TOKEN=$(rand)

docker compose exec -T mosquitto mosquitto_passwd -b /mosquitto/config/passwd "$VID" "$MQTT_PASS"
docker compose exec -T mosquitto kill -HUP 1   # reload password file

curl -sf -u "${HAWKBIT_ADMIN_USER}:${HAWKBIT_ADMIN_PASSWORD}" -X POST -H 'Content-Type: application/json' \
  -d "[{\"controllerId\":\"$VID\",\"name\":\"$VID\",\"securityToken\":\"$DDI_TOKEN\"}]" \
  http://127.0.0.1:8081/rest/v1/targets >/dev/null \
  || echo "WARNING: hawkBit target not created (already exists or hawkBit down). Set the token in the hawkBit UI."

mkdir -p vehicles
OUT="vehicles/${VID}.sdv.conf"
cat > "$OUT" <<EOF
# SDV vehicle configuration — copy to /data/etc/sdv/sdv.conf on vehicle $VID. Contains secrets.
VEHICLE_ID=$VID
HUB_HOST=$HUB_HOST
MQTT_URL=wss://$HUB_HOST/mqtt
MQTT_USER=$VID
MQTT_PASSWORD=$MQTT_PASS
HAWKBIT_URL=https://$HUB_HOST
HAWKBIT_TENANT=DEFAULT
HAWKBIT_TOKEN=$DDI_TOKEN
# Eclipse OpenSOVD gateway app on the vehicle (opensovd.json, --network=host)
SOVD_URL=http://127.0.0.1:7690
EOF
chmod 600 "$OUT"
echo "Vehicle $VID registered. Config written to $OUT"
