#!/bin/bash
# Eclipse SDV - Revoke/Disable OTA Update Release
set -e

CLOUD_HOST="https://sec-photos-compact-leonard.trycloudflare.com"

echo "=========================================================="
echo "  ⏸️  ECLIPSE SDV CLOUD - DISABLING OVER-THE-AIR UPDATE"
echo "  Public Gateway : ${CLOUD_HOST}"
echo "=========================================================="

echo "[*] Disabling OTA Release on Cloud Hub..."
RESPONSE=$(curl -s -X POST "${CLOUD_HOST}/api/v1/ota/toggle?enable=false")
echo "    Cloud Response: ${RESPONSE}"

echo ""
echo "[*] Verifying Active Fleet Deployment Status..."
STATUS=$(curl -s "${CLOUD_HOST}/api/v1/ota/check?vehicle_id=APM-DBW-01")
echo "    Status: ${STATUS}"
echo "=========================================================="
