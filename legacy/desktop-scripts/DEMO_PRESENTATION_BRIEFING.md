# Eclipse SDV Demo Briefing & Presentation Guide
**Audience:** Evaluators, Team, and Stakeholders  
**Demo Date:** October 29, 2026  
**Architecture:** Software Defined Vehicle (SDV) End-to-End Edge-Cloud Pipeline  

---

## 1. Executive Summary & Core Value Proposition

This demonstration proves an end-to-end, production-grade Software Defined Vehicle (SDV) platform built on the **Eclipse SDV working group stack**:
1. **Automotive Edge OS (Eclipse Leda on x86_64)**: An embedded Linux distribution operating with read-only rootfs, persistent state partitioning, and container orchestration.
2. **Standardized In-Vehicle Data Plane (Eclipse Kuksa)**: Hardware CAN signals dynamically translated to standard **COVESA Vehicle Signal Specification (VSS)** paths.
3. **Application & Edge Logic (Eclipse Velocitas)**: Modular vehicle applications reading high-level vehicle abstractions.
4. **Cloud Hub (NVIDIA Jetson Gateway)**: Independent telemetry collection, multi-tenant fleet management, and remote OTA distribution.
5. **Fail-Safe Remote Updates (RAUC A/B Dual-Slot)**: Atomic, cryptographically verified operating system updates over the air without bricking risks.

---

## 2. Complete End-to-End Architecture Flow

```
┌────────────────────────────────────────────────────────────────────────────────────────┐
│                        VEHICLE EDGE (Eclipse Leda on x86_64)                           │
│                                                                                        │
│   [PEAK PCAN / Hardware CAN] ──> [SocketCAN: can0 / can1]                             │
│                                           │                                            │
│                                           ▼                                            │
│   [feedercan / apm-can-feeder] ──(Translates DBC to COVESA VSS)                       │
│                                           │                                            │
│                                           ▼                                            │
│   [kuksa-databroker (:55555 gRPC)] <──────────────────────┐                            │
│           │                                               │                            │
│           ▼                                               ▼                            │
│   ┌───────────────────────────────┐     ┌──────────────────────────────────────────┐   │
│   │ USE CASE 1: Real-Time Edge UI │     │ velocitas-telemetry:v4 (Edge App)        │   │
│   │ - Latency: < 10ms             │     │ - Subscribes to VSS signals              │   │
│   │ - Localhost direct to Kuksa   │     │ - Bundles vehicle status JSON            │   │
│   │ - In-car digital cockpit      │     │ - Sends to Cloud Hub over internet       │   │
│   └───────────────────────────────┘     └────────────────────┬─────────────────────┘   │
│                                                              │                         │
│   ┌───────────────────────────────┐                          │                         │
│   │ USE CASE 2: sdv-ota-agent     │ <──────────────────┐     │                         │
│   │ - Polls /api/v1/ota/check     │                    │     │                         │
│   │ - rauc install .raucb to B    │                    │     │                         │
│   │ - Verified atomic reboot      │                    │     │                         │
│   └───────────────────────────────┘                    │     │                         │
└────────────────────────────────────────────────────────┼─────┼─────────────────────────┘
                                                         │     │
                                  Independent Internet   │     │ HTTP POST
                                  TLS Secure Tunnel      │     │ /api/v1/telemetry
                                                         ▼     ▼
┌────────────────────────────────────────────────────────────────────────────────────────┐
│                        CENTRAL CLOUD HUB (NVIDIA Jetson)                               │
│                                                                                        │
│   FastAPI Cloud Backend (:8000)                                                        │
│   ├── Fleet Manager: Multi-vehicle data store (fleet_telemetry[vehicle_id])            │
│   ├── Vehicle-Isolated WebSocket: /ws/vehicles/{vehicle_id}                            │
│   ├── Global Telemetry WebSocket: /ws/telemetry                                        │
│   ├── Web Dashboard: /dashboard                                                        │
│   └── Remote OTA Management:                                                           │
│       ├── GET /api/v1/ota/check -> Checks if new version available                     │
│       └── GET /api/v1/ota/download/{bundle} -> Serves signed 169MB .raucb bundle       │
│                                                                                        │
│   ngrok Cloud Gateway: https://spearfish-carving-slightly.ngrok-free.dev               │
└────────────────────────────────────────┬───────────────────────────────────────────────┘
                                         │
                   ┌─────────────────────┴─────────────────────┐
                   ▼                                           ▼
┌─────────────────────────────────────────┐ ┌────────────────────────────────────────────┐
│ WEB DIGITAL COCKPIT                     │ │ NATIVE FLUTTER MOBILE APP                  │
│ URL: .../dashboard                      │ │ - Uses phone's 4G/5G mobile internet       │
│ - Speedometer, SoC, Steering, Gear      │ │ - Isolated to owner's vehicle (APM-DBW-01) │
│ - Displays live cloud telemetry stream  │ │ - Connects to wss://.../ws/vehicles/...    │
└─────────────────────────────────────────┘ └────────────────────────────────────────────┘
```

---

## 3. Live Demo Step-by-Step Execution Script

### Use Case 1: Live Telemetry & Dual Dashboard (Edge & Mobile/Cloud)

#### Step 1.1: Show the Vehicle Edge Running
In the Vehicle VM (`root`, no password):
```bash
sdv-health
kanto-cm list
```
**Talking Points:**
* Eclipse Kanto orchestrates the core automotive containers.
* Notice `databroker` (Kuksa v0.4.1), `feedercan` (CAN translator), and `telemetry` (Velocitas container).

#### Step 1.2: Demonstrate In-Vehicle Zero-Latency Cockpit
Inside the VM, show the local terminal cockpit:
```bash
cockpit
```
*(Or open `http://localhost:3000` if the edge web UI container is active).*
* **Talking Points:** This runs **100% locally** on the vehicle OS via `127.0.0.1:55555`. Latency is `< 5ms`. Even if internet is disconnected, this in-car instrument cluster never lags.

#### Step 1.3: Show CAN Signal Generation
```bash
candump can0
# Or inject test speeds:
cansend can0 116#C401000000000000
```

#### Step 1.4: Open the Remote Cloud / Mobile Dashboard
On your phone or laptop browser:
* **URL:** `https://spearfish-carving-slightly.ngrok-free.dev/dashboard`
* **Vehicle-Specific API:** `https://spearfish-carving-slightly.ngrok-free.dev/api/v1/telemetry/latest?vehicle_id=APM-DBW-01`
* **Flutter Mobile App Connection String:**
  * Host: `spearfish-carving-slightly.ngrok-free.dev`
  * Isolated WebSocket: `wss://spearfish-carving-slightly.ngrok-free.dev/ws/vehicles/APM-DBW-01`
* **Talking Points:** The vehicle edge is transmitting telemetry over independent internet to the Jetson cloud. The mobile app only receives packets for its specific authenticated vehicle ID.

---

### Use Case 2: Remote Over-The-Air (OTA) Dual-Slot A/B Update

#### Step 2.1: Verify Active Slot on the Vehicle
In the Vehicle VM terminal:
```bash
rauc status
```
* Point out: **Currently booted into Slot A (`/dev/sda4`)**, status: `active`, `booted`.

#### Step 2.2: Show Jetson OTA Cloud Availability
Show in browser or curl:
```bash
curl -s https://spearfish-carving-slightly.ngrok-free.dev/api/v1/ota/check?vehicle_id=APM-DBW-01 | jq .
```
Response shows:
* `update_available: true`
* `version: "v2.0-genericx86-64"`
* `bundle_name: "sdv-image-all-v2.raucb"`
* `bundle_size_bytes: 176523185` (169MB)
* `bundle_url: "https://spearfish-carving-slightly.ngrok-free.dev/api/v1/ota/download/sdv-image-all-v2.raucb"`

#### Step 2.3: Trigger the OTA Update on the VM
In the VM, trigger the update via agent or direct command:
```bash
# Option A: Run automated OTA agent
python3 /data/var/app/auto_ota_agent.py

# Option B: Direct RAUC installation over HTTPS
rauc install https://spearfish-carving-slightly.ngrok-free.dev/api/v1/ota/download/sdv-image-all-v2.raucb
```

#### Step 2.4: Observe the Fail-Safe A/B Installation
* **Verification:** RAUC cryptographically verifies the `.raucb` signature against `/etc/rauc/ca.cert.pem`.
* **Streaming write:** RAUC streams the new ext4 image directly into inactive **Slot B (`/dev/sda5`)** without interrupting Slot A.
* **Slot toggle:** Once written and verified, RAUC marks Slot B as `active` for next boot.
* **Reboot:** On reboot, systemd-boot boots into the new Slot B!

---

## 4. Key Slide Structure for Final Presentation (PPT Guide)

| Slide # | Slide Title | Key Content & Bullet Points |
|---|---|---|
| **Slide 1** | **Title Slide** | Project: Turnkey Software Defined Vehicle (SDV) Edge-to-Cloud Architecture<br/>Presenters: Your Names / Team |
| **Slide 2** | **Industry Problem & Vision** | • Legacy automotive: 100+ isolated ECUs with rigid proprietary firmware.<br/>• Modern SDV Vision: Centralized compute, containerized vehicle apps, standard signal models, and OTA lifecycle. |
| **Slide 3** | **Architecture Overview** | • Vehicle Edge: Eclipse Leda (Embedded Linux), Eclipse Kanto (Container runtime).<br/>• In-Vehicle Signal Bus: Eclipse Kuksa (COVESA VSS standard).<br/>• Application Framework: Eclipse Velocitas.<br/>• Cloud Hub: Central fleet registry, telemetry ingestion, OTA repository. |
| **Slide 4** | **Use Case 1: In-Vehicle Cockpit vs. Remote Cloud Telemetry** | • **Edge Cockpit**: Sub-5ms latency, runs locally on Leda OS, zero cloud reliance.<br/>• **Remote App**: Flutter mobile app connects over cellular data to Jetson cloud.<br/>• **Multi-Tenant Isolation**: Each owner sees strictly their own vehicle status. |
| **Slide 5** | **Use Case 2: Zero-Touch A/B Over-The-Air (OTA) Updates** | • Atomic updates using RAUC (Robust Auto-Update Controller).<br/>• Dual-slot architecture (`/dev/sda4` Slot A vs `/dev/sda5` Slot B).<br/>• Cryptographic signature verification (`ca.cert.pem`).<br/>• Automatic rollback protection if boot health fails. |
| **Slide 6** | **Live Demonstration Summary** | • Real-time CAN frame translation to VSS.<br/>• Live WebSocket stream to web cluster and Flutter mobile app.<br/>• Live trigger of 169MB `.raucb` OS bundle download and Slot B installation. |
| **Slide 7** | **Conclusion & Future Road Map** | • Support for AUTOSAR Adaptive microservices.<br/>• Multi-vehicle fleet expansion with automated deployment pipelines. |
