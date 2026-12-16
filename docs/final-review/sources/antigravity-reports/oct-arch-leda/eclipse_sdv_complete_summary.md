# Eclipse SDV End-to-End System Report & Architecture Summary

## 1. Executive Summary
This document outlines the complete Software Defined Vehicle (SDV) pipeline deployed on **Eclipse Leda (genericx86-64)** and the central **NVIDIA Jetson** cloud node. The architecture captures CAN bus signals from hardware or virtual fallback, normalizes them into Vehicle Signal Specification (VSS) standards, transmits them to an edge/cloud ingestion backend, and streams live telemetry to web and mobile cockpits.

---

## 2. End-to-End Architecture Flow

```mermaid
flowchart TD
    subgraph VehicleEdge ["Vehicle Edge (Eclipse Leda on x86_64)"]
        CAN["CAN Hardware Interface (PEAK PCAN-USB / can0)"]
        VCAN["vCAN Fallback (sdv-vcan-fallback.service)"]
        CAN --> Feeder["feedercan (dbc2val)"]
        VCAN -.-> Feeder
        Feeder -->|"Translates DBC to VSS"| Databroker["kuksa-databroker (v0.4.1)<br/>gRPC :55555"]
        Databroker -->|"VSS Data Stream"| Telemetry["velocitas-telemetry:v4<br/>(Edge Python Container)"]
    end

    subgraph CentralHub ["Central Processing Node (NVIDIA Jetson @ 192.0.2.193)"]
        Telemetry -->|"HTTP POST JSON (/api/v1/telemetry)"| FastAPI["FastAPI Ingestion Engine (:8000)"]
        FastAPI --> FleetState["Multi-Vehicle State Engine<br/>fleet_telemetry[vehicle_id]"]
        FleetState --> WSServer["WebSocket Streamer (/ws/telemetry)"]
        FleetState --> Dashboard["Automotive Cluster UI (/dashboard)"]
    end

    subgraph PublicAccess ["Public Ingress & Consumer Interfaces"]
        FastAPI <--> Ngrok["ngrok Public Gateway<br/>(spearfish-carving-slightly.ngrok-free.dev)"]
        Ngrok --> WebBrowser["Live Web Dashboard (Speedometer, Battery, Steering)"]
        Ngrok --> FlutterApp["Native Flutter Android Mobile App"]
    end
```

---

## 3. Engineering Challenges & Solutions

### A. x86 Hypervisor Bootloader Triple Fault
- **Problem**: When booting the image on VMware or QEMU x86_64, the VM crashed with `virtual CPU entered shutdown state` during U-Boot execution.
- **Root Cause**: U-Boot EFI payload is incompatible with x86 hypervisor CPU mode transitions.
- **Solution**:
  - Migrated the EFI boot provider to standard PC UEFI `systemd-boot` (compliant with Eclipse Leda's GPL-3 license blacklist).
  - Configured kernel command line parameters (`root=PARTLABEL=root_a rootwait rw console=tty0`) in WKS and bootloader entries to ensure rootfs mounts cleanly without kernel panics.

### B. Kanto Container Networking Crash
- **Problem**: `container-management` service crashed on boot with:
  `panic: runtime error: invalid memory address in containerm/network.initializeDefaultHostNetwork`
- **Root Cause**: The genericx86-64 Linux kernel configuration was missing netfilter, bridge, and veth container networking subsystems.
- **Solution**:
  - Injected custom kernel fragment `kanto-container-networking.cfg` enabling built-in support (`=y`) for:
    - `CONFIG_BRIDGE`
    - `CONFIG_VETH`
    - `CONFIG_NETFILTER`
    - `CONFIG_IP_NF_IPTABLES`
    - `CONFIG_IP_NF_FILTER`
    - `CONFIG_IP_NF_NAT`
    - `CONFIG_IP_NF_TARGET_MASQUERADE`
  - Integrated `iptables`, `iproute2`, and `bridge-utils` into image dependencies.

### C. Persistent Container Execution
- **Problem**: `kanto-cm list` initially reported "No containers found".
- **Resolution**:
  - Eclipse Kanto stores container manifests in `/data/var/containers/manifests/`.
  - Configured `KAD.enabled` marker so Kanto Auto-Deployer automatically initializes containers on first boot.
  - Pulled container images are cached in `/data/var/lib/container-management/`, allowing subsequent reboots to run completely offline.

---

## 4. Vehicle Profiles & Modular CAN Mapping
The system supports plug-and-play vehicle DBC configurations:
- **Profile Directory**: `/data/var/config/vehicle/profiles/`
  - `apm_dbw`: DBC and mapping rules for APM Drive-by-Wire
  - `model3`: DBC and mapping rules for Tesla Model 3
- **Active Symlinks**:
  - `/data/var/config/vehicle/active.dbc`
  - `/data/var/config/vehicle/active_mapping.yml`
- **Switching Profiles**:
  ```bash
  sdv-vehicle-profile list
  sdv-vehicle-profile set apm_dbw
  ```

---

## 5. Live Endpoints and Operations

| Component | Target URL / Address |
|---|---|
| **Public Live Dashboard** | `https://spearfish-carving-slightly.ngrok-free.dev/dashboard` |
| **Local Jetson Dashboard** | `http://192.0.2.193:8000/dashboard` |
| **Fleet Inventory API** | `https://spearfish-carving-slightly.ngrok-free.dev/api/v1/vehicles` |
| **Latest Telemetry API** | `https://spearfish-carving-slightly.ngrok-free.dev/api/v1/telemetry/latest` |

---

## 6. Verification Commands

### Edge Verification (on VM / Target Hardware):
```bash
# Verify container lifecycle
kanto-cm list
sdv-health

# Verify CAN frames
candump can0

# View edge telemetry delivery
kanto-cm logs --name telemetry -f
```

### Central Node Verification (on NVIDIA Jetson):
```bash
# Verify active vehicle records
curl -s http://localhost:8000/api/v1/vehicles | jq .

# Check ngrok tunnel health
curl -s http://localhost:4040/api/tunnels | jq .
```
