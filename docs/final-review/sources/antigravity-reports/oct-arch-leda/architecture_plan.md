# PHASE A: Initial Architecture & Component Mapping

As strictly requested, this document serves as the foundational architecture and execution plan. No code or repository changes will occur until this plan is reviewed and approved.

## 1. Initial Architecture Diagram

```mermaid
graph TD
    subgraph Jetson (Dual Role: Build Host & Cloud Server)
        subgraph Build Environment
            J1[Yocto / BitBake]
            J2[Velocitas CLI]
        end
        subgraph Cloud / Fleet (K3s Cluster)
            C1[Eclipse Symphony Control Plane]
            C2[Cloud Backend Services]
        end
        J1 -.->|Builds| L_IMG[Leda Target Image]
        J2 -.->|Builds| V_APP[Velocitas OCI Container]
    end

    subgraph QEMU / Validation Laptop (x86_64)
        Q1[QEMU Emulator]
    end

    subgraph Target Machine (ARM64 or x86-64)
        subgraph Eclipse Leda (SDV OS)
            S_CORE[Eclipse S-CORE / Runtime]
            KANTO[Eclipse Kanto Container Runtime]
            KUKSA[Eclipse Kuksa Databroker]
            VAPP[Velocitas Apps]
            FEEDER[Kuksa CAN Feeder]

            KANTO -->|Manages| VAPP
            VAPP <-->|Open Vehicle API / gRPC| KUKSA
            FEEDER -->|VSS Updates| KUKSA
        end
        ECU[Physical/Simulated CAN Bus]
        ECU --> FEEDER
    end

    subgraph External Clients
        MOB[Lovable Mobile App]
    end

    L_IMG -.->|Flashed to| Target Machine
    L_IMG -.->|Booted in| Q1
    V_APP -.->|Pushed/Pulled| KANTO
    C1 -->|OTA Orchestration| KANTO
    VAPP -->|Telemetry MQTT| C2
    C2 -->|MQTT Commands| VAPP
    MOB <-->|HTTPS/MQTT| C2
```

## 2 & 3. Detailed Component Map & Project Responsibility Table

| Project | Role | Runs Where | Talks To | Protocol/API | Used In Which Use Case | Verified? |
|---|---|---|---|---|---|---|
| **Leda** | Linux SDV platform/OS built via Yocto | Target Machine / QEMU | Hardware, Kanto, S-CORE | Native OS boundaries | All | [CONCEPTUAL] |
| **S-CORE** | Foundational runtime abstraction | Target Machine (in Leda) | Kanto, OS | [VERIFY] exact Leda boundary | All | [VERIFY] |
| **Kanto** | Container lifecycle management | Target Machine (in Leda) | Symphony, Velocitas Apps | containerd API | OTA, App Deployment | [CONCEPTUAL] |
| **Kuksa** | Vehicle data broker (VSS) | Target Machine (in Leda) | Feeder, Velocitas Apps | gRPC | Telemetry, Diagnostics | [CONCEPTUAL] |
| **Velocitas** | Application SDK framework | Jetson (Build), Target (Run) | Kuksa, Cloud Backend | gRPC (local), MQTT (cloud) | Telemetry, OTA | [CONCEPTUAL] |
| **Symphony** | Cloud/Fleet OTA orchestration | Cloud | Kanto (Symphony Agent) | HTTP/MQTT | App OTA | [VERIFY] |
| **LMOS** | Agent/Service orchestration | Cloud | Backend | [VERIFY] | None (Currently) | [DEFER] |
| **OpenSOVD/DuT** | Diagnostic testing tools | Cloud / Target | Backend, ECU | [VERIFY] | Diagnostics | [DEFER] |

## 4. Vehicle Telemetry Data-Flow Diagram

```mermaid
sequenceDiagram
    participant ECU as CAN/ECU (Simulated)
    participant Feeder as Vehicle Data Interface (Kuksa Feeder)
    participant Broker as Kuksa Databroker
    participant App as Velocitas App
    participant Cloud as Cloud Backend
    participant Mobile as Mobile App

    ECU->>Feeder: Raw CAN Frame
    Feeder->>Broker: VSS Semantic Signal (e.g., Vehicle.Speed) [gRPC]
    Broker->>App: Subscribed VSS Update [gRPC]
    App->>Cloud: Telemetry Payload [MQTT]
    Cloud->>Mobile: Status Update [HTTPS/WSS]
```

## 5. Remote Diagnostics Data-Flow Diagram

```mermaid
sequenceDiagram
    participant Mobile as Mobile App
    participant Cloud as Cloud Backend
    participant App as Diagnostic App (Velocitas)
    participant Broker as Kuksa Databroker
    participant ECU as ECU (Simulated)

    Mobile->>Cloud: Request Diagnostic Status [HTTPS]
    Cloud->>App: Diagnostic Query [MQTT]
    App->>Broker: Query VSS Diagnostic Nodes [gRPC]
    Broker->>ECU: Read DTCs via Feeder (if supported)
    ECU-->>Broker: DTC Data
    Broker-->>App: VSS Diagnostic Data
    App-->>Cloud: Diagnostic Response [MQTT]
    Cloud-->>Mobile: Display Status [HTTPS]
```

## 6. Mobile Application Architecture
- **Role:** User-facing client. Does NOT talk directly to the vehicle.
- **Path:** `Lovable Mobile App` -> `Cloud/Fleet Backend` -> `Vehicle`.
- **Functions:** View telemetry, view diagnostics, view OTA status.
- **Implementation Status:** The user is building the mobile app externally using Lovable. Our responsibility is purely to expose the necessary Cloud Backend APIs (REST / MQTT over WebSockets) for the Lovable app to consume.

## 7. Application Deployment Flow
1. **Developer:** Writes Python code using Velocitas SDK on Jetson.
2. **Velocitas CLI:** Runs `velocitas build` on Jetson to generate an OCI container image.
3. **Registry:** Container pushed to an accessible registry.
4. **Delivery:** Target machine pulls the container.
5. **Runtime:** Kanto instantiates the container on Leda.

## 8. Application OTA Flow
1. **Cloud:** Symphony receives updated `Solution` definition (v2 container tag).
2. **Orchestration:** Symphony Control Plane signals Symphony Agent on the vehicle.
3. **Vehicle:** Kanto pulls v2 container image.
4. **Update:** Kanto gracefully terminates v1 and starts v2.
5. **Mobile:** Mobile app queries cloud backend to display "Update Complete".

## 9. Platform OTA Conceptual Flow
1. **Cloud:** Fleet manager pushes a new full Leda `.wic` / `.raucb` update bundle.
2. **Vehicle:** Update client (e.g., RAUC integrated in Leda) downloads the bundle.
3. **Update:** RAUC writes the image to the inactive A/B partition.
4. **Reboot:** Bootloader flips active partition; vehicle reboots into new OS version.
- *Note: This is treated as entirely distinct from App OTA.*

## 10 & 11 & 12. Hardware Roles

### Build-Host (Jetson) Role
- **Hardware:** NVIDIA Jetson (ARM64, Ubuntu).
- **Purpose:** Executes BitBake to compile Yocto images. Executes `velocitas build` to compile apps.
- **Rule:** Never assumed to be the final target.

### Validation Laptop Role
- **Hardware:** Separate Laptop (x86-64).
- **Purpose:** Runs QEMU.
- **Rule:** Safely validates Leda images before flashing physical hardware.

### Target Architecture
- **Hardware:** Can be ARM64 or x86-64 (e.g., SE50).
- **Rule:** Requires a specific Yocto `MACHINE` configuration to build the appropriate image on the Jetson.

## 13. Repository Audit Plan (Phase C)
- **Goal:** Determine what survives the wipe and reset. (Currently empty).
- **Action:** Since the repository is blank, we will establish the structural baseline (`/platform`, `/applications`, `/cloud`) rather than migrating legacy code.

## 14. Leda Build Plan (Phase D & E)
- **Host Prep:** Install `kas`, `docker`, `bitbake` prerequisites on Jetson.
- **Config:** Clone `eclipse-leda/leda-distro`.
- **Target Environments:** As requested, we will not create a "universal" image. We will maintain two distinct KAS build pipelines on the Jetson:
  1. `kas build kas/qemux86-64.yml`: Generates the x86-64 image (used for validation on the external laptop and eventually the SE50 hardware).
  2. `kas build kas/qemuarm64.yml`: Generates the ARM64 image (for ARM-based targets).
- **Output:** Generates `core-image-pelux-qemu*.wic` depending on the selected pipeline.

## 15. Component Verification Checklist (Phase F)
- [ ] OS Boots (QEMU ping successful).
- [ ] `kanto-cm get` returns healthy container engine.
- [ ] `kuksa-client` connects to databroker on `localhost:55555`.
- [ ] Symphony Agent is running and logs show network readiness.

## 16. Velocitas Deployment Plan (Phase G)
- Initialize `vehicle-app-python-template` on Jetson.
- Write a minimal script that prints "Hello SDV".
- `velocitas build` -> export as tarball.
- Deploy to QEMU via Kanto manifest. Check Kanto logs for "Hello SDV".

## 17. Vehicle Telemetry Implementation Plan (Phase H & I)
- Expand Velocitas app to subscribe to `Vehicle.Speed` via Kuksa.
- Inject simulated speed via `kuksa-client` or mock feeder.
- App publishes to Jetson Mosquitto broker.

## 18. Mobile Application Integration Plan (Phase J)
- Create/Audit Mobile App.
- Connect Mobile App to Cloud Backend via HTTPS/WSS.
- Display MQTT telemetry stream on UI.

## 19. Remote Diagnostics Plan (Phase L)
- [ASSUMPTION] Real diagnostic protocols (UDS/DoIP) are currently unavailable.
- Create a mock diagnostic feeder publishing to `Vehicle.OBD.DTCList`.
- Velocitas app queries this VSS node and sends to cloud.

## 20. Cloud/Symphony Integration Plan (Phase K)
- [VERIFY] Exact Symphony API required to trigger Kanto.
- Run Symphony on a cloud server/cluster.
- Register Leda Edge as a Target. Push Velocitas app via Symphony CRD.

## 21. Physical Hardware Deployment Plan (Phase N)
- **SE50 x86-64:** [VERIFY] Check if `meta-intel` is sufficient for SE50 networking/CAN.
- Write custom `kas` file overriding `MACHINE="intel-corei7-64"`.
- Build on Jetson. Flash to USB. Boot SE50.

## 22 & 23. Risks & Unknowns
- **[VERIFY]** Jetson capability to compile Yocto without running out of RAM (often requires 16GB+).
- **[VERIFY]** Symphony Agent version compatibility baked into the current Leda release vs. Cloud Symphony API.
- **[VERIFY]** The exact VSS paths the physical vehicle's CAN bus utilizes.
- **[BLOCKED]** SE50 hardware specifics (network interfaces, CAN hats) blocking immediate physical deployment.

## 24. Official Sources Used
- Eclipse Leda: https://eclipse-leda.github.io/leda/docs/
- Eclipse Velocitas: https://eclipse.dev/velocitas/docs/
- Eclipse Symphony: https://eclipse.dev/symphony/docs/
- Eclipse Kuksa: https://eclipse.dev/kuksa/docs/
- COVESA VSS: https://covesa.github.io/vehicle_signal_specification/
