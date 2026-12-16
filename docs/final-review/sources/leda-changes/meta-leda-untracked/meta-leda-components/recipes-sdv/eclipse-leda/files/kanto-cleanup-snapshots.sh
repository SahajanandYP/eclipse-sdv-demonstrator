#!/bin/sh
# Permanent safeguard against stale containerd overlayfs snapshots after OTA reboot
if command -v ctr >/dev/null 2>&1; then
    for snap in databroker-snapshot telemetry-snapshot feedercan-snapshot zenoh-snapshot sua-snapshot; do
        ctr -n kanto-cm snapshots rm "$snap" >/dev/null 2>&1 || true
    done
fi
exit 0
