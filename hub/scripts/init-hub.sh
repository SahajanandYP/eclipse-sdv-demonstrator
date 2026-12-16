#!/usr/bin/env bash
# One-time hub setup on the Jetson: creates .env with random secrets and the MQTT password file.
# Usage: ./scripts/init-hub.sh <hub-hostname>      e.g. ./scripts/init-hub.sh hub.example.com
set -euo pipefail
cd "$(dirname "$0")/.."

HUB_HOST="${1:?give the public hub hostname, e.g. sdv-hub.<tailnet>.example.net}"
[ -f .env ] && { echo ".env already exists; not overwriting. Delete it first if you really want new secrets."; exit 1; }

rand() { openssl rand -base64 30 | tr -d '/+=' | cut -c1-28; }

cat > .env <<EOF
HUB_HOST=${HUB_HOST}
HUB_MQTT_USER=hub
HUB_MQTT_PASSWORD=$(rand)
POSTGRES_PASSWORD=$(rand)
JWT_SECRET=$(rand)$(rand)
ADMIN_EMAIL=admin@sdv.local
ADMIN_PASSWORD=$(rand)
HAWKBIT_DB_PASSWORD=$(rand)
HAWKBIT_ADMIN_USER=admin
HAWKBIT_ADMIN_PASSWORD=$(rand)
LOG_LEVEL=info
EOF
chmod 600 .env

# shellcheck disable=SC1091
source .env
touch mosquitto/passwd
docker run --rm -v "$PWD/mosquitto:/m" eclipse-mosquitto:2 \
  mosquitto_passwd -b /m/passwd "$HUB_MQTT_USER" "$HUB_MQTT_PASSWORD"
chmod 644 mosquitto/passwd   # holds only salted hashes; the broker runs as uid 1883 and must read it

mkdir -p vehicles
echo "Created .env and mosquitto/passwd."
echo "App admin login: ${ADMIN_EMAIL} (password is ADMIN_PASSWORD in .env)."
echo "Next: docker compose up -d --build ; ./scripts/hawkbit-setup.sh ; ./scripts/add-vehicle.sh APM-DBW-01"
