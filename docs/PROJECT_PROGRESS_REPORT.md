# KLE industry project Eclipse SDV v3 — Project Progress Report

**Date:** 26 November 2026  
**Vehicle ID:** `APM-DBW-01`  
**Public Hub Endpoint:** `https://hub.example.com` (Tailscale Funnel)

---

## 1. Executive Summary
The Eclipse SDV v3 demonstrator is operational end-to-end across the **Vehicle Edge** (Eclipse Leda x86_64 VM), **Central Hub** (NVIDIA Jetson AGX Orin), and **Client Layer** (Live Web Cockpit Dashboard & Mobile App API).  
**UC1 (Live Telemetry), UC2 (Fleet Management), UC3 (Remote Diagnostics & Faults), and UC4 (Zero-Reboot App Update via Eclipse Velocitas + Symphony + hawkBit)** have all been **verified live** today. **UC5 (Consent-Based OS Update)** and **UC6 (Automatic Rollback)** bundles are built, signed, and ready for the next demonstration session.

---

## 2. System Architecture & Eclipse Projects Integrated

| Layer | Eclipse / Open-Source Project | Role | Status |
|---|---|---|---|
| **Vehicle OS** | **Eclipse Leda** (Yocto `genericx86-64`) | Dual-slot A/B Linux OS with `systemd-boot` + RAUC | Built & booted (`v3.0.0`) |
| **Vehicle Containers** | **Eclipse Kanto** (`kanto-cm`) | Lightweight container runtime on `/data` | Running |
| **Vehicle Data Bus** | **Eclipse KUKSA Databroker** + **COVESA VSS** | Standardized gRPC signal broker (`:55555`) | Running |
| **Vehicle Apps** | `can-sim`, `can-feeder`, `vehicle-gateway` `1.0.0` | Virtual CAN (`vcan0`) → VSS → MQTT telemetry | Running |
| **App Update (UC4)** | **Eclipse Velocitas** (`vehicle-gateway` `1.1.0`) | SDK-based vehicle app deployed live without reboot | **Verified live** |
| **Messaging** | **Eclipse Mosquitto** + **Paho MQTT** | Vehicle ↔ Hub persistent MQTT over WSS (`/mqtt`) | Running |
| **OTA Server** | **Eclipse hawkBit 1.2.1** (arm64 repack) | Soft/consent-based OTA campaigns (DDI + Mgmt API) | Running |
| **Orchestration** | **Eclipse Symphony 0.49.4** + `symphony-bridge` | Desired-state app orchestration bridged to hawkBit | Running |
| **Diagnostics** | `sdv-diag-agent` + **Eclipse OpenSOVD** (`0.1.1`) | On-demand MQTT diagnostics + SOVD pass-through | Agent running; image mirrored |
| **Web Cockpit** | `web-dashboard.py` (`http://127.0.0.1:8888`) | Live gauges, faults, simulator control, OTA consent | Built & verified (`200 OK`) |

---

## 3. Use Case Status (industry partner v3 Scope)

| # | Use Case | Status | Evidence / Notes |
|---|---|---|---|
| **UC1** | **Live telemetry anywhere** | **Done & Verified** | Speed (`6.0 km/h`), SoC (`85%`), Gear, Steering, Throttle, Brake streaming live (`age_ms` < 550 ms, `can_source: sim`) |
| **UC2** | **Fleet management** | **Done & Verified** | `APM-DBW-01` online/offline presence via MQTT LWT & Hub API |
| **UC3** | **Remote diagnostics** | **Done & Verified** | Live `components`, `faults`, `can`, `system`, `ota`, `logs` over MQTT; `F-KUKSA-DOWN` / `F-APP-DOWN` raised & cleared cleanly |
| **UC4** | **App update without restart** | **Done & Verified** | `vehicle-gateway` updated `1.0.0` → `1.1.0` (Eclipse Velocitas) via Symphony/hawkBit with user consent, zero reboot, `ota.state: success` |
| **UC5** | **OS update with user consent** | **Ready to Demo** | Signed `sdv-rauc-bundle-full-v3.1.0.raucb` (195 MB) built in `~/sdv-releases/` |
| **UC6** | **Automatic rollback** | **Ready to Demo** | Signed `sdv-rauc-bundle-full-v3.1.1-broken.raucb` (`SDV_FAULT_INJECT=1`) built in `~/sdv-releases/` |
| **UC7** | **Remote deployment** | **Ready** | Public HTTPS/WSS ingress via Tailscale Funnel (`hub.example.com`); works across separate networks |
| — | **OpenSOVD** | **Ready to Demo** | `sdv/opensovd:0.1.1` mirrored in hub registry + `SOVD_URL` configured on vehicle |

*(Out of scope per 25 Nov 2026 decision: Companion lock/unlock, AI emergency braking, LMOS, openDuT.)*

---

## 4. Key Engineering Issues Resolved Today
1. **Kanto CLI `-e` flag error:** `sdvcommon.py` passed `-e` to `kanto-cm create`, which requires `--e` (spf13/pflag `StringArrayVar`). Fixed on the live VM (`/usr/lib/sdv/sdvcommon.py`), `~/sdv-platform/vehicle/services/sdvcommon.py`, and `meta-sdv-kle`.
2. **KUKSA Databroker stopped on reboot:** Cleared stale Kanto/containerd `databroker` state and restarted `kanto-auto-deployer`, restoring `databroker` and clearing `F-KUKSA-DOWN`.
3. **Symphony ↔ hawkBit reconcile conflict:** Identified that running two simultaneous Symphony instances caused `symphony-bridge` to alternate assignments and cancel OS offers; documented `docker compose restart symphony` before `release.sh`.
4. **Slow/blocked network image pulls:** College Wi-Fi resets `*.example.net` TLS connections (`EOF`), and 1-bar hotspot timed out on the 30.8 MB Python base layer. Exported and imported the 5 app images into containerd on the VM so all containers are now cached locally.
5. **Live Web Cockpit (`web-dashboard.py`):** Created a local web cockpit on port `8888` proxying the Hub API so all use cases (telemetry, faults, simulator scenarios, diagnostics, OTA consent) can be demonstrated without an Android phone.

---

## 5. Saved Files for Easy Resume
- **Next-Day Resume Runbook:** `~/sdv-platform/docs/NEXT_DAY_RESUME.md`
- **Web Cockpit Server:** `~/sdv-platform/hub/scripts/web-dashboard.py`
- **OS & Bundle Releases:** `~/sdv-releases/` (`v3.0.0.vmdk`, `v3.0.0.raucb`, `v3.1.0.raucb`, `v3.1.1-broken.raucb`)
