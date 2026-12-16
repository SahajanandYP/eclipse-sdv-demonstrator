#!/usr/bin/env python3
"""sdv-health-check: runs once after every boot.

Checks that the platform works: KUKSA reachable, all app containers running, vehicle data flowing.
Writes /data/sdv/health.json. If this boot is the first boot of a new OS update (ota-state = verifying):
  healthy   -> `rauc status mark-good` (the update becomes permanent)
  unhealthy -> `rauc status mark-bad`, re-activate the other slot and reboot (automatic rollback)
On normal boots it only records the result and marks the booted slot good.
"""
import os
import socket
import time

from sdvcommon import (STATE_DIR, LocalBus, app_manifests, kanto_running, load_conf, now_ms, read_json, run,
                       setup_logging, topic, write_json)

log = setup_logging("sdv-health-check")
HEALTH_FILE = os.path.join(STATE_DIR, "health.json")
OTA_STATE = os.path.join(STATE_DIR, "ota-state.json")
DEADLINE_S = 180


def tcp_ok(host: str, port: int) -> bool:
    try:
        with socket.create_connection((host, port), timeout=2):
            return True
    except OSError:
        return False


def main():
    conf = load_conf()
    seen = {"summary": None}
    LocalBus(conf, "sdv-health-check", [topic(conf, "summary")],
             lambda _t, p: seen.update(summary=p) if isinstance(p, dict) else None)
    start = time.monotonic()
    checks = {}
    while time.monotonic() - start < DEADLINE_S:
        checks = {
            "kuksa": tcp_ok(conf["KUKSA_HOST"], int(conf["KUKSA_PORT"])),
            "local_mqtt": tcp_ok(conf["LOCAL_MQTT_HOST"], int(conf["LOCAL_MQTT_PORT"])),
            "apps": all(kanto_running(name) for name in app_manifests()),
            "vehicle_data": bool(seen["summary"]),  # data path alive; a switched-off vehicle must not cause a rollback
        }
        if os.path.exists("/etc/sdv/fault-inject-unhealthy"):  # demo build that must roll back
            checks["fault_injection"] = False
        if all(checks.values()):
            break
        time.sleep(5)
    ok = all(checks.values())
    detail = ", ".join(f"{k}={'ok' if v else 'FAIL'}" for k, v in checks.items())
    write_json(HEALTH_FILE, {"ok": ok, "checks": checks, "detail": detail, "t": now_ms()})
    log.info("health %s: %s", "OK" if ok else "FAILED", detail)

    verifying = read_json(OTA_STATE, {}).get("state") == "verifying"
    if ok:
        run(["rauc", "status", "mark-good", "booted"], timeout=30)
    elif verifying:
        log.error("new OS version is unhealthy; rolling back to the previous slot")
        run(["rauc", "status", "mark-bad", "booted"], timeout=30)
        run(["rauc", "status", "mark-active", "other"], timeout=30)
        run(["sync"])
        time.sleep(2)
        run(["systemctl", "reboot"])


if __name__ == "__main__":
    main()
