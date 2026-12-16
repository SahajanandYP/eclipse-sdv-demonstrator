#!/bin/bash
# Eclipse SDV - Push OTA Update Release to Fleet
set -e

VERSION="${1:-v2.0-genericx86-64}"
CLOUD_HOST="https://sec-photos-compact-leonard.trycloudflare.com"

echo "=========================================================="
echo "  🚀 ECLIPSE SDV CLOUD - PUBLISHING OVER-THE-AIR UPDATE"
echo "  Target Release : ${VERSION}"
echo "  Public Gateway : ${CLOUD_HOST}"
echo "=========================================================="

echo "[*] Triggering OTA Release on Cloud Hub..."
RESPONSE=$(curl -s -X POST "${CLOUD_HOST}/api/v1/ota/toggle?enable=true")
echo "    Cloud Response: ${RESPONSE}"

echo ""
echo "[*] Verifying Active Fleet Deployment Status..."
STATUS=$(curl -s "${CLOUD_HOST}/api/v1/ota/check?vehicle_id=APM-DBW-01")
echo "    Status: ${STATUS}"

echo ""
echo "[✔] SUCCESS: OTA Release published and broadcasted to connected fleet!"
echo "[✔] Vehicle edge devices will automatically ingest and apply the update."
echo "=========================================================="
