# Eclipse SDV Architecture & Implementation Summary

## 1. Project Overview & The Plan
The objective is to build a complete **Software Defined Vehicle (SDV)** ecosystem using the Eclipse Foundation's automotive stack. The architecture is split into two physical domains:
1. **The Vehicle Edge (Car):** A local QEMU Virtual Machine running Eclipse Leda (x86_64) that simulates the car's internal hardware.
2. **The Cloud Backend:** An Nvidia Jetson (ARM64) running a Kubernetes (K3s) cluster to host cloud services and databases.

The plan was to establish the Vehicle Edge, deploy local telemetry apps, and eventually bridge the vehicle data to the Cloud Backend over the public internet.

## 2. Architecture Block Diagram

```mermaid
graph TD
    subgraph "The Cloud Backend (Nvidia Jetson - ARM64)"
        K3s[K3s Kubernetes Cluster]
        DB[(PostgreSQL 15)]
        API[FastAPI Python Backend]
        Ngrok((Ngrok Internet Tunnel))
        
        K3s --> DB
        K3s --> API
        API --> DB
        Ngrok <--> API
    end

    subgraph "The Vehicle Edge (QEMU VM - x86_64)"
        Leda[Eclipse Leda OS]
        Kanto[Kanto Container Management]
        Kuksa[Kuksa Databroker]
        Velocitas[Velocitas Telemetry App]
        
        Leda --> Kanto
        Kanto --> Kuksa
        Kanto --> Velocitas
        Velocitas <-->|gRPC| Kuksa
    end
    
    %% Connections
    Ngrok <.->|Public Internet| Velocitas
```

## 3. What We Executed & Accomplished
- **Cloud Infrastructure:**
  - Deployed a lightweight K3s Kubernetes cluster on the Nvidia Jetson.
  - Developed a FastAPI backend with PostgreSQL integration, handling User Registration and standard JWT/Google OAuth2 authentication.
  - Exposed the internal cluster via a secure Ngrok tunnel for global internet access.
- **Vehicle Edge OS Build:**
  - Configured a comprehensive Yocto build environment via Kas.
  - Executed a 10+ hour cross-compilation on the Jetson to build the `sdv-image-all` for the `qemux86-64` target.
  - Converted the resulting `.qcow2` into a raw `.img` bare-metal format, and later refined the Yocto blueprint.
- **Vehicle App Deployment:**
  - Developed a custom **Eclipse Velocitas** Python application.
  - Built a multi-architecture Docker container (x86_64/amd64).
  - Pushed the image to Docker Hub and utilized Kanto Auto-Deployer to trigger a fully autonomous Over-The-Air (OTA) update into the Leda VM via a baked-in JSON manifest.

## 4. Errors, Difficulties, & Fallbacks (The Leda Challenges)

### Challenge 1: The Kanto `$HOME` Panic Loop
**Issue:** Upon first booting the fresh Eclipse Leda OS, the `container-management` service entered an infinite crash loop. `sdv-health` reported the engine as FAILED.
**Root Cause:** A critical bug in Leda v1.0.0 where the underlying container runtime dependency (`github.com/notaryproject/notation-go`) invokes `os.UserHomeDir()` which panics if the `$HOME` environment variable is undefined. The default systemd service lacked this variable.
**Resolution:** We manually injected a systemd drop-in file (`/etc/systemd/system/container-management.service.d/env.conf`) containing `Environment=HOME=/root` and restarted the daemon.

### Challenge 2: The `sdv-health` False Positives
**Issue:** Even after fixing Kanto, the `sdv-health` diagnostic script reported all default containers (Databroker, Feedercan, etc.) as "WARNING (NOT FOUND)".
**Root Cause:** The script relies on an outdated CLI syntax (`kanto-cm get [name]`) which was deprecated in Kanto v1.0.0 in favor of `kanto-cm get -n [name]`. 
**Resolution:** We abandoned the `sdv-health` script for container verification and utilized the native `kanto-cm list` to accurately monitor container states.

### Challenge 3: Cross-Architecture Exec Format Errors
**Issue:** The Kanto Auto-Deployer successfully pulled our custom Velocitas Telemetry container but immediately failed to start it, throwing an `Exec format error`.
**Root Cause:** The Docker image was built on the Nvidia Jetson (ARM64), resulting in a native `linux/arm64` binary. However, the QEMU VM runs an `x86_64` (AMD64) architecture.
**Fallback/Resolution:** We installed `qemu-user-static` on the Jetson and utilized Docker Buildx (`docker buildx build --platform linux/amd64`) to cross-compile a true AMD64 image, tagged it as `v2`, and updated the Leda manifest to break containerd's negative cache.

## 5. Configurations

**Kanto OTA Manifest (`telemetry.json`):**
```json
{
    "container_id": "telemetry",
    "container_name": "telemetry",
    "image": {
        "name": "docker.io/team-member/velocitas-telemetry:v2"
    },
    "host_config": {
        "network_mode": "host"
    }
}
```

**QEMU Boot Configuration:**
```powershell
qemu-system-x86_64 -m 4096 -smp 4 -kernel bzImage \
  -append "root=/dev/vda rw console=ttyS0 noapic" \
  -drive file=sdv-image-all-qemux86-64.wic.qcow2,format=qcow2,if=virtio \
  -netdev user,id=net0,hostfwd=tcp::2222-:22 \
  -device virtio-net-pci,netdev=net0
```

## 6. Data Flow & Example

**Scenario:** The user presses the gas pedal, and the speed is registered by the car's CAN bus.

1. **Hardware Layer:** The physical sensor registers `65 km/h` on the CAN bus.
2. **Feeder Layer:** The `feedercan` (or `feedergps`) container running in Kanto reads the raw CAN frame, translates it into the standardized VSS (Vehicle Signal Specification) format, and sends it via gRPC to the Kuksa Databroker.
3. **Broker Layer:** The Kuksa Databroker updates its internal in-memory state for `Vehicle.Speed` to `65`.
4. **App Layer:** Our `Velocitas Telemetry App`, which is permanently subscribed to `Vehicle.Speed` via the `VehicleDataBrokerClient`, instantly receives an asynchronous callback with the new value.
5. **Output:** The Telemetry app logs: `🏎️ LIVE TELEMETRY | Speed: 65 km/h`. (In Stage 5, this app will serialize the payload and dispatch it over the Ngrok tunnel to the Jetson Cloud Backend for remote monitoring).
