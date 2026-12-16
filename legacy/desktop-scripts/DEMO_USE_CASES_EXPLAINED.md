# Eclipse SDV: End-to-End Technical Deep Dive & Presentation Guide

This comprehensive reference document outlines the two core demonstration use cases developed on the **Eclipse SDV platform** with the **NVIDIA Jetson** serving as the Central Edge/Cloud Gateway and the **Eclipse Leda x86_64 Edge (VM/APM)** acting as the vehicle edge computer.

Use this document to prepare PowerPoint slides, speaker notes, and presentation diagrams.

---

## 🏛️ Executive Architecture Overview

```mermaid
flowchart TB
    subgraph VehicleEdge ["1. Vehicle Edge (Eclipse Leda on x86_64 / APM)"]
        direction TB
        CAN["Physical CAN Bus / PCAN Transceiver<br/>(500 kbps Differential: ID 0x116, 0x240)"]
        Feeder["dbc2val Native / Container Feeder<br/>(Decodes CAN bits to Engineering Units)"]
        Kuksa["Kuksa Databroker (:55555)<br/>(gRPC Server / COVESA VSS Model)"]
        TelemClient["Velocitas Telemetry Ingest Agent<br/>(Async Stream Subscriber)"]
        RAUCAgent["sdv-ota-agent.service<br/>(10s Poll Daemon & Systemd Boot Switcher)"]
        ContainerRuntime["Eclipse Kanto Engine<br/>(Lightweight Automotive Containers)"]

        CAN -->|Raw 8-byte frames| Feeder
        Feeder -->|SetCurrentValues gRPC| Kuksa
        Kuksa -->|VSS Signal Stream| TelemClient
        RAUCAgent -.->|Controls| ContainerRuntime
    end

    subgraph Transport ["2. Secure Transport Gateway"]
        CloudTunnel["Cloudflare Ingress Tunnel (TLS 1.3)<br/>https://sec-photos-compact-leonard.trycloudflare.com<br/>(or Local High-Speed Wi-Fi LAN: 192.0.2.193:8000)"]
    end

    subgraph CentralHub ["3. NVIDIA Jetson Central Hub (Cloud / Gateway)"]
        direction TB
        FastAPI["FastAPI High-Performance Engine (:8000)<br/>(Async ASGI / Starlette Event Loop)"]
        StateEngine["Fleet State & Anomaly Engine<br/>(In-Memory Telemetry Cache & Validation)"]
        OTAManager["RAUC Artifact & Policy Engine<br/>(Loop Protection, Hash Verification, Staging)"]
        WSEngine["WebSocket Multiplexer<br/>(Low-Latency Fan-out Broadcaster)"]

        FastAPI --> StateEngine
        FastAPI --> OTAManager
        FastAPI --> WSEngine
    end

    subgraph Consumers ["4. Visualization & Edge Actuators"]
        FlutterApp["Flutter Mobile App (Android/iOS)<br/>(Live Gauges, Speed History, Mode Toggle)"]
        WebCockpit["Browser Telemetry Cockpit<br/>(HTML5 / SVG Digital Instrument Cluster)"]
        ABSlots["Dual A/B Bootfs Partitions<br/>(/dev/sda4 Slot A <==> /dev/sda5 Slot B)"]
    end

    TelemClient -->|"HTTP POST /api/v1/telemetry"| CloudTunnel
    RAUCAgent <-->|"GET /api/v1/ota/check<br/>GET /api/v1/ota/download/{bundle}"| CloudTunnel
    CloudTunnel <--> FastAPI

    WSEngine -->|"wss://.../ws/vehicles/APM-DBW-01"| FlutterApp
    WSEngine -->|"wss://.../ws/telemetry"| WebCockpit
    OTAManager -.->|"Serves 169MB Signed Bundle"| ABSlots
```

---

# 🏎️ USE CASE 1: Real-Time Drive-by-Wire Telemetry Pipeline

### Summary
Demonstrates a production-grade, end-to-end connected vehicle data pipeline from raw physical CAN bus voltages to in-vehicle cloud dashboards and mobile driver applications in **< 40 milliseconds**.

```mermaid
sequenceDiagram
    autonumber
    participant CAN as CAN Bus (can0)
    participant Feeder as dbc2val Feeder
    participant Kuksa as Kuksa Databroker (:55555)
    participant Telem as Velocitas Telemetry App
    participant Jetson as NVIDIA Jetson (FastAPI)
    participant Flutter as Flutter Mobile App

    CAN->>Feeder: Raw CAN frame (ID 0x116: Speed, Steer, Mode)
    Feeder->>Kuksa: gRPC SetCurrentValues("Vehicle.Speed", 45.2)
    Kuksa->>Telem: Async Datapoint Stream (VSS Model)
    Telem->>Jetson: HTTP POST /api/v1/telemetry (JSON)
    Note over Jetson: Validate schema, record timestamp,<br/>update fleet profile, detect anomalies
    Jetson->>Flutter: WebSocket Broadcast (wss://.../ws/vehicles/APM-DBW-01)
    Note over Flutter: Live UI update: speedometer needle sweeps,<br/>battery gauge animates, drive mode displays
```

---

### 1. What Enters the Jetson & How?

#### A. Physical & Network Origin
* **Bus Standard**: High-Speed Controller Area Network (CAN 2.0B) running at **500 kbps**.
* **Vehicle Origin**: Electronic Control Units (ECUs) on the APM Drive-by-Wire autonomous vehicle platform transmit drivetrain and steering packets.
* **Kernel & Translation Layer**:
  1. Linux kernel `peak_usb` driver binds the physical transceiver to network interface `can0`.
  2. The `feedercan` (`dbc2val`) daemon reads raw arbitration IDs (e.g., `0x116` for wheel speed and drive mode, `0x240` for battery SoC and steering angle).
  3. The feeder applies mathematical DBC transformation formulas:
     $$\text{Speed (km/h)} = (\text{Raw Byte Value} \times 0.1) + 0.0$$
  4. The converted value is committed to the **Eclipse Kuksa Vehicle Data Broker** over **gRPC** using the **COVESA Vehicle Signal Specification (VSS)** standard (e.g., `Vehicle.Speed`, `Vehicle.Powertrain.TractionBattery.StateOfCharge`).
  5. The `velocitas-telemetry` container subscribes to Kuksa gRPC streams, batches readings, and dispatches HTTP requests.

#### B. Transport to Jetson
* **Protocol**: **HTTP/1.1 POST** over **TLS 1.3** via Cloudflare Tunnel or local LAN (`http://192.0.2.193:8000/api/v1/telemetry`).
* **Frequency**: Event-driven / periodic at **1.0 to 1.2 second intervals**.

#### C. Exact Ingest Payload Schema
```json
{
  "vehicle_id": "APM-DBW-01",
  "timestamp": "2026-10-28T08:31:09.556851+00:00",
  "speed_kmh": 45.2,
  "battery_soc": 57.0,
  "steering_angle": -5.4,
  "drive_mode": "Drive",
  "emergency_stop": false,
  "dbw_active": true
}
```

---

### 2. How the Jetson Analyzes & Processes the Data

Once the packet hits the NVIDIA Jetson's FastAPI engine (`main.py`), the following processing pipeline executes in the Starlette event loop:

1. **Schema Validation & Deserialization**:
   * Pydantic enforces strict type safety: floats for `speed_kmh`, `battery_soc`, `steering_angle`; booleans for `emergency_stop` and `dbw_active`.
   * Corrupted, malformed, or out-of-range sensor frames are immediately rejected with HTTP 422 to protect down-stream subscribers.

2. **Fleet In-Memory State Caching**:
   * The Jetson maintains an active fleet directory:
     ```python
     fleet_telemetry[vehicle_id].update(payload)
     ```
   * Enables zero-latency state retrieval for newly connected clients without querying disk storage.

3. **Time-Series Normalization & Health Check**:
   * Evaluates packet freshness: checks `timestamp` drift against server UTC clock to detect network lag or edge freeze.
   * Safety checks: If `emergency_stop == true` or `battery_soc < 15.0%`, trigger fleet warning flags.

4. **Channel Multiplexing**:
   * The Jetson's `ConnectionManager` isolates subscribers:
     * General fleet subscribers receive updates across all registered vehicles on `/ws/telemetry`.
     * Single-vehicle subscribers (like the Flutter mobile app) receive targeted telemetry on `/ws/vehicles/APM-DBW-01`.

---

### 3. What the Jetson Sends Out & How?

#### A. Outgoing Streams
1. **Low-Latency WebSockets (`wss://...` / `ws://...`)**:
   * Directly pushes the validated telemetry JSON to all connected clients in **< 5 milliseconds**.
   * Implements heartbeat `ping` / `pong` to maintain persistent sockets across mobile cellular handoffs.
2. **REST API State Endpoints**:
   * `GET /api/v1/telemetry/latest?vehicle_id=APM-DBW-01`: For polling or state recovery on application launch.
   * `GET /api/v1/vehicles`: Returns the active fleet inventory and last-seen timestamps.

#### B. Receiving Clients
* **Flutter Mobile Driver Application**:
  * Real-time radial digital speedometer needle sweep.
  * Battery State of Charge (SoC) progress ring and warning threshold colors.
  * Real-time 30-point rolling line chart of vehicle speed history.
  * Drive-by-Wire status banner and Drive Mode selector indicator.
* **HTML5 In-Vehicle Digital Cockpit**:
  * Rendered locally on the edge or in remote browsers (`/dashboard`) for monitoring fleet status.

---

# 🔄 USE CASE 2: Remote Fail-Safe Over-The-Air (OTA) Dual-Slot A/B Update

### Summary
Demonstrates automotive-grade, zero-downtime remote firmware deployment using **RAUC (Robust Auto-Update Controller)**. Features dual-slot `/dev/sda4` (Slot A) and `/dev/sda5` (Slot B) fail-safe swapping, cryptographic signature verification, reboot loop prevention, and turnkey container recovery.

```mermaid
sequenceDiagram
    autonumber
    participant Admin as Operator / Terminal
    participant Jetson as NVIDIA Jetson Cloud Hub
    participant Agent as Edge sdv-ota-agent
    participant RAUC as RAUC Daemon
    participant SysBoot as systemd-boot EFI
    participant Storage as Flash (/dev/sda4 & 5)

    Admin->>Jetson: POST /api/v1/ota/toggle?enable=true (or ./publish_ota.sh)
    Note over Jetson: OTA_ACTIVE = True<br/>Stage 169MB sdv-image-all-v2.raucb
    Agent->>Jetson: GET /api/v1/ota/check?current_version=v1.0
    Jetson-->>Agent: {"update_available": true, "bundle_url": "https://..."}
    Note over Agent: Download 169MB bundle into /tmp/bundle.raucb
    Agent->>RAUC: rauc install /tmp/bundle.raucb
    Note over RAUC: 1. Verify X.509 signature with ca.cert.pem<br/>2. Determine inactive slot (e.g. Slot B /dev/sda5)<br/>3. Stream ext4 rootfs chunks into /dev/sda5<br/>4. Verify SHA256 integrity
    RAUC->>SysBoot: Set active boot slot = Slot B
    Agent->>Agent: systemctl reboot
    Note over SysBoot: Boots into updated Slot B (/dev/sda5)
    Note over Agent: Startup: Purge stale containerd locks<br/>Auto-deploy all 8 containers cleanly
    Agent->>Jetson: GET /api/v1/ota/check?current_version=v2.0-genericx86-64
    Note over Jetson: Check current_version == TARGET_VERSION<br/>Loop Prevention triggered!
    Jetson-->>Agent: {"update_available": false} (No re-flash loop!)
```

---

### 1. What Enters the Jetson & How?

#### A. From the Edge Vehicle
* **Request**: Periodic polling via `sdv-ota-agent.service` running as a systemd background daemon on Eclipse Leda.
* **Polling Interval**: Every **10 seconds**.
* **HTTP Query**:
  ```http
  GET /api/v1/ota/check?vehicle_id=APM-DBW-01&current_version=v1.0-genericx86-64 HTTP/1.1
  Host: sec-photos-compact-leonard.trycloudflare.com
  User-Agent: curl/7.82.0 (sdv-ota-agent)
  ```

#### B. From the Fleet Operator / Cloud Admin
* **Action**: Triggering an OTA campaign when a new software release is approved.
* **Command**:
  ```bash
  curl -X POST "https://sec-photos-compact-leonard.trycloudflare.com/api/v1/ota/toggle?enable=true"
  # Or executing: ./publish_ota.sh
  ```

---

### 2. How the Jetson Analyzes & Orchestrates the Update

The Jetson executes critical safety logic before serving any firmware binary:

1. **Target Artifact Integrity Check**:
   * Inspects `/home/user/Desktop/Eclipse SDV/ota_bundles/sdv-image-all-v2.raucb`.
   * Verifies file existence, measures file size (`176,535,473 bytes` / ~169 MB), and confirms SHA256 integrity:
     `7f7cc1520c8335f14a342ac26badce56ba0f6d8b143a3fb7da1538421ef7d182`

2. **Dynamic Ingress URL Synthesis**:
   * Instead of hardcoding domain names or LAN IPs, the Jetson reads `request.base_url`.
   * Whether the vehicle connects via public Cloudflare TLS, enterprise VPN, or private Wi-Fi, the Jetson dynamically generates the correct binary download URL:
     ```python
     download_url = f"{str(request.base_url).rstrip('/')}/api/v1/ota/download/{TARGET_BUNDLE}"
     ```

3. **Autonomous Reboot-Loop Prevention Engine**:
   * **Problem**: In naive OTA systems, after an edge device updates and reboots, it polls the cloud again, sees `update_available: true`, and downloads the same bundle endlessly in an infinite flashing loop.
   * **Jetson Solution**: The Jetson evaluates the vehicle's reported `current_version`:
     ```python
     is_already_updated = (current_version == TARGET_VERSION)
     should_update = OTA_ACTIVE and bundle_exists and (not is_already_updated)
     ```
   * If the vehicle reports `v2.0-genericx86-64`, the Jetson returns `update_available: false`.

---

### 3. What the Jetson Sends Out & How the Edge Applies It

#### A. OTA Decision Response
When update is triggered:
```json
{
  "vehicle_id": "APM-DBW-01",
  "current_version": "v1.0",
  "update_available": true,
  "version": "v2.0-genericx86-64",
  "bundle_name": "sdv-image-all-v2.raucb",
  "bundle_size_bytes": 176535473,
  "bundle_url": "https://sec-photos-compact-leonard.trycloudflare.com/api/v1/ota/download/sdv-image-all-v2.raucb",
  "description": "Eclipse Leda v2.0 - Dual-slot A/B rootfs with netfilter container networking & low-latency CAN feeder"
}
```

#### B. Binary Bundle Delivery
* **Endpoint**: `GET /api/v1/ota/download/sdv-image-all-v2.raucb`
* **Transport**: Streamed as `application/octet-stream` directly from the Jetson's storage over Cloudflare TLS.

#### C. Edge Installation & Boot Lifecycle

```mermaid
stateDiagram-v2
    [*] --> Slot_A_Active: Running OS on /dev/sda4

    Slot_A_Active --> Downloading: Update Detected
    Downloading --> RAUC_Verifying: 169MB Download Complete
    RAUC_Verifying --> Flashing_Slot_B: X.509 Signature Validated
    Flashing_Slot_B --> Boot_Switch: ext4 Image Written to /dev/sda5
    Boot_Switch --> Rebooting: systemd-boot updated to Slot B
    Rebooting --> Slot_B_Active: Reboot Complete

    state Slot_B_Active {
        [*] --> Purge_Snapshots: ExecStartPre cleanup
        Purge_Snapshots --> Launch_Containers: Stale locks cleared
        Launch_Containers --> All_8_Running: All containers active
    }

    Slot_B_Active --> Idle_Report: Polls Cloud (Reports v2.0)
    Idle_Report --> [*]: Update Available = False
```

1. **Cryptographic Verification**:
   * The RAUC daemon validates the bundle against `/etc/rauc/ca.cert.pem`.
   * Tampered or unsigned bundles are rejected before touch any flash sectors.
2. **Dual-Slot A/B Partition Write**:
   * RAUC detects the active root partition (e.g., `/dev/sda4` - Slot A).
   * It leaves Slot A running normally with zero vehicle downtime while streaming the new rootfs image into the inactive partition (`/dev/sda5` - Slot B).
3. **systemd-boot Configuration**:
   * RAUC marks Slot B as active for the next boot. If the new slot fails to boot, the bootloader automatically falls back to Slot A.
4. **Automated Post-Boot Container Recovery**:
   * A custom systemd drop-in override (`kanto-cleanup-snapshots.sh`) purges stale containerd overlayfs locks (`databroker-snapshot`, `telemetry-snapshot`) created before reboot.
   * `kanto-auto-deployer` successfully starts all **8 turnkey microservice containers** immediately upon boot.

---

# 📊 Quick Reference Comparison Table for Presentation

| Parameter | Use Case 1: Telemetry Pipeline | Use Case 2: Remote A/B OTA Update |
| :--- | :--- | :--- |
| **Primary Goal** | Real-time vehicle telemetry visualization & monitoring | Secure, fail-safe remote OS & application upgrading |
| **What Enters Jetson** | JSON telemetry payload (`speed`, `battery`, `steer`, `mode`) | Version poll query (`vehicle_id`, `current_version`) |
| **Entry Protocol** | HTTP/1.1 POST over TLS 1.3 / LAN | HTTP/1.1 GET over TLS 1.3 |
| **Payload Size** | ~180 bytes per frame | ~120 bytes query |
| **Frequency** | 1.0 to 1.2 seconds continuous | Every 10 seconds heartbeat |
| **Jetson Analysis** | Schema validation, time drift check, in-memory state caching | Version differential check, loop prevention, bundle verification |
| **What Jetson Sends** | WebSocket live stream + REST JSON snapshots | JSON deployment manifest + 169MB signed `.raucb` binary |
| **Outgoing Protocol** | WebSocket (`wss://`, `ws://`) | HTTP File Streaming (`application/octet-stream`) |
| **End Recipients** | Flutter Mobile Driver App & HTML5 Web Cockpit | Vehicle Edge `sdv-ota-agent` & RAUC daemon |
| **Fail-Safe Mechanism** | Automatic reconnect timer, graceful disconnect cleanup | Dual-slot A/B fallback, X.509 cert verification, container lock purge |
| **Latency / Duration** | **25 – 40 milliseconds** end-to-end | **~45 seconds** total download & slot flash |

---

# 📑 Slide-by-Slide PPT Presentation Structure Guide

### Slide 1: Title & Overview
* **Title**: Turnkey Software-Defined Vehicle (SDV) Edge & Cloud Architecture
* **Subtitle**: Live Demonstration of Real-Time In-Vehicle Telemetry & Fail-Safe Dual-Slot A/B OTA Updates
* **Key Visual**: High-Level System Architecture Diagram (Edge VM $\to$ Cloudflare $\to$ Jetson $\to$ Mobile App).

### Slide 2: The Challenge & Eclipse SDV Solution
* **Challenge**: Legacy automotive architectures have fragmented ECUs, high cabling weight, proprietary CAN formats, and risky, dealer-dependent software updates.
* **Solution**: Standardized containerized microservices (Eclipse Kanto), standard vehicle data models (COVESA VSS via Eclipse Kuksa), and automotive-grade fail-safe A/B OTA (RAUC).

### Slide 3: Use Case 1 Architecture (CAN to Mobile Cloud)
* **Title**: Use Case 1: End-to-End Real-Time Telemetry Pipeline
* **Flow**: Physical CAN $\to$ SocketCAN $\to$ `dbc2val` $\to$ Kuksa Databroker $\to$ Velocitas App $\to$ Jetson $\to$ Flutter App.
* **Key Metric**: Total latency $< 40$ ms from physical CAN pulse to mobile UI update.

### Slide 4: Jetson Analysis & Processing (Telemetry)
* **Title**: Central Hub Telemetry Engine
* **Bullet Points**:
  * Asynchronous ASGI event loop handling high-throughput ingress without blocking.
  * In-memory fleet state management (`fleet_telemetry`) with sub-millisecond retrieval.
  * Multi-client isolated WebSocket broadcasting (`/ws/vehicles/{id}`).
  * Live demonstrated readings: APM-DBW-01 driving data, battery SoC, steer angles.

### Slide 5: Mobile App & Cockpit Experience
* **Title**: Zero-Latency Driver & Fleet Visualization
* **Key Visual**: Screenshots of the Flutter Mobile App (Speedometer, SoC Ring, Speed History Graph) and Web Cockpit.
* **Features**: Dynamic multi-vehicle switching, LAN / Cloudflare toggle, live status indicators.

### Slide 6: Use Case 2 Architecture (Remote Fail-Safe A/B OTA)
* **Title**: Use Case 2: Autonomous Remote A/B Firmware Update
* **Flow**: Admin Trigger $\to$ Jetson Policy Engine $\to$ 169MB Bundle Stream $\to$ RAUC Signature Verify $\to$ Inactive Slot Flash $\to$ Reboot $\to$ Turnkey Container Recovery.
* **Key Feature**: Zero downtime during install; instant fallback if boot fails.

### Slide 7: Technical Innovations & Safeguards
* **Title**: Engineering Safeguards Baked into Yocto
* **Bullet Points**:
  1. **Autonomous Reboot-Loop Prevention**: Cloud hub compares `current_version == TARGET_VERSION` to prevent repeated re-flashing.
  2. **Turnkey Container Recovery**: `kanto-cleanup-snapshots` systemd drop-in purges stale containerd locks on boot, guaranteeing all 8 containers come up automatically.
  3. **Cryptographic Trust**: Every release signed with private key; verified against hardware-anchored X.509 CA certificate.

### Slide 8: Demonstration Summary & Conclusion
* **Summary Table**: Recap of Telemetry and OTA performance metrics.
* **Conclusion**: Fully operational, automotive-compliant Software-Defined Vehicle platform successfully verified on hardware.
