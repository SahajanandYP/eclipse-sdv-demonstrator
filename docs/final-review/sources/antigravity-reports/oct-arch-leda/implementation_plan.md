# Turnkey SDV Pipeline & Native Flutter Mobile Application Implementation Plan

This plan details the full implementation of the five core parts requested for the Eclipse SDV genericx86-64 pipeline:
1. **Yocto Kernel Container Networking Fix** (Built-in netfilter/bridge/iptables in `linux-yocto` to permanently resolve `containerm/network.initializeDefaultHostNetwork` panic)
2. **Dynamic Multi-Vehicle Profile Architecture** (APM DBW vs Model3 profiles, active symlinks, helper tool `/usr/bin/sdv-vehicle-profile`, and Kanto root-level `mount_points`)
3. **Virtual CAN (vcan) Fallback & Auto-Start Service** (auto-detect physical `can0` or fallback to `vcan0` aliased as `can0`, `KAD.enabled`, and pre-staged manifests)
4. **Edge Telemetry App & Jetson FastAPI Cloud Service** (Velocitas async subscription, fleet telemetry ingestion, WebSocket broadcast)
5. **Native Flutter Android Mobile Application** (Automotive cluster UI, Speedometer gauge, Battery SoC, Steering dial, Gear badges, WebSocket client, and compiled installable Android APK)

---

## Proposed Changes & Architecture

### Part 1: Kernel Container Networking & Yocto Image Packages

#### 1. Kernel Configuration Fragment (`kanto-container-networking.cfg`)
Add a dedicated kernel fragment in `meta-leda-distro/recipes-kernel/linux/linux-yocto/` containing built-in (`=y`) netfilter and bridge configurations:
```ini
CONFIG_BRIDGE=y
CONFIG_VETH=y
CONFIG_NETFILTER=y
CONFIG_NETFILTER_ADVANCED=y
CONFIG_IP_NF_IPTABLES=y
CONFIG_IP_NF_FILTER=y
CONFIG_IP_NF_TARGET_REJECT=y
CONFIG_IP_NF_NAT=y
CONFIG_IP_NF_TARGET_MASQUERADE=y
CONFIG_NETFILTER_XT_MATCH_ADDRTYPE=y
CONFIG_NETFILTER_XT_MATCH_CONNTRACK=y
CONFIG_NETFILTER_XT_MATCH_IPVS=y
CONFIG_NF_NAT=y
CONFIG_NF_CONNTRACK=y
```
- Update `sdv-misc-kernel-config.inc` to include `kanto-container-networking.cfg`.
- In `packagegroup-sdv-core.bb` and `sdv-image-minimal.bb`: Ensure `iptables`, `iproute2`, and `bridge-utils` are included in `RDEPENDS` / `IMAGE_INSTALL`.
- Clean any baked-in state from `/var/lib/container-management/` so Kanto initialises clean default networks (`host`, `bridge`) upon initial boot.

---

### Part 2: Dynamic Vehicle Profiles for Multi-Vehicle CAN & VSS Mapping

1. **Persistent Directory Structure** on `/data`:
   - `/data/var/config/vehicle/profiles/apm_dbw/vehicle.dbc` (APM DBW DBC for IDs `0x12910109` and `0x12280797`)
   - `/data/var/config/vehicle/profiles/apm_dbw/mapping.yml` (Speed `x * 3.6` km/h transform, SoC, Steering Angle, Gear)
   - `/data/var/config/vehicle/profiles/model3/vehicle.dbc` (Standard Tesla Model3 DBC)
   - `/data/var/config/vehicle/profiles/model3/mapping.yml` (Model 3 mapping)
2. **Active Symlinks**:
   - `/data/var/config/vehicle/active.dbc` -> points to current active profile DBC
   - `/data/var/config/vehicle/active_mapping.yml` -> points to current active profile mapping
3. **Profile Switcher CLI** (`/usr/bin/sdv-vehicle-profile`):
   - Shell script accepting `apm_dbw`, `model3`, or `list`.
   - Atomically updates symlinks and issues `kanto-cm restart -n feedercan`.
4. **FeederCAN Manifest Mounts**:
   - Bind mounts the symlinks under root-level `"mount_points"` in `/data/var/containers/manifests/feedercan.json`:
     - `/data/var/config/vehicle/active.dbc` -> `/opt/feedercan/Model3CAN.dbc`
     - `/data/var/config/vehicle/active_mapping.yml` -> `/opt/feedercan/mapping.yml`

---

### Part 3: Virtual CAN (vcan) Fallback & Auto-Start Service

1. **Systemd Service** (`sdv-vcan-fallback.service`):
   - Runs `Before=container-management.service` and `Before=kanto-auto-deployer.service`.
   - Condition: Checks if `can0` interface exists (e.g. from physical PEAK PCAN-USB or socketcan).
   - If not found: runs `modprobe vcan && ip link add dev can0 type vcan && ip link set up can0`.
2. **Kanto Auto-Deployer Flag**:
   - Ensure `/data/var/lib/kanto-auto-deployer/KAD.enabled` exists so containers auto-deploy.
3. **Container Manifests**:
   - `/data/var/containers/manifests/databroker.json` (Kuksa Databroker v0.4.1)
   - `/data/var/containers/manifests/feedercan.json` (with active vehicle mounts)
   - `/data/var/containers/manifests/telemetry.json` (`docker.io/team-member/velocitas-telemetry:v4`)

---

### Part 4: Telemetry Edge App & Cloud Backend

1. **Velocitas Telemetry Container** (`velocitas-telemetry:v4`):
   - Async subscription to Kuksa Databroker signals:
     - `Vehicle.Speed`
     - `Vehicle.Powertrain.Battery.StateOfCharge.Current`
     - `Vehicle.Chassis.SteeringWheel.Angle`
     - `Vehicle.Powertrain.Transmission.CurrentGear`
   - Formats timestamped JSON payload and posts to Jetson FastAPI endpoint: `http://192.0.2.193:8000/api/v1/telemetry`.
2. **FastAPI Cloud Backend** (`/home/user/Desktop/Eclipse SDV/backend`):
   - Ingests telemetry via `POST /api/v1/telemetry`.
   - Maintains per-vehicle fleet dictionary (`fleet_telemetry[vehicle_id]`).
   - Broadcasts real-time updates over WebSocket `ws://192.0.2.193:8000/ws/telemetry`.
   - Exposes `GET /api/v1/vehicles` and `GET /api/v1/telemetry/latest?vehicle_id=...`.

---

### Part 5: Native Flutter Mobile Application (Installable Android APK)

1. **Flutter App Architecture** (`/home/user/Desktop/Eclipse SDV/mobile-app-flutter/`):
   - **Modern Dark Automotive Theme**: Deep black (`#0B0E14`), neon cyan accent (`#00F0FF`), amber warning, crimson alert.
   - **Instrument Cluster Dashboard**:
     - Circular Speedometer Gauge (0–120 km/h with animated sweep needle and digital readout).
     - Battery State of Charge (horizontal/arc progress bar with adaptive green/amber/red color coding).
     - Steering Wheel Angle dial with directional angle indicator.
     - Transmission PRND badge indicators highlighting active gear.
     - Live Speed Mini-Chart (historical line graph).
     - Safety/DBW Status Card (Emergency Stop & Drive-by-Wire status).
     - Link Latency / Status Badge.
   - **Settings & Vehicle Profile Selector**:
     - Input custom Server URL (`ws://...` or `http://...`).
     - Dropdown to select active vehicle from `/api/v1/vehicles`.
   - **Robust Auto-Reconnecting WebSocket**:
     - Exponential backoff with heartbeat ping/pong.
2. **Compilation & Deliverables**:
   - Provide complete Flutter codebase with Gradle wrapper.
   - Build and deliver the installable Android APK (`app-release.apk` / `app-debug.apk`) downloadable directly over HTTP from the Jetson.

---

## Verification Plan

### Automated / Build Verification
1. Verify kernel config contains built-in `CONFIG_BRIDGE=y`, `CONFIG_VETH=y`, `CONFIG_IP_NF_IPTABLES=y`, `CONFIG_IP_NF_FILTER=y`, etc.
2. Compile and assemble `sdv-image-all` with native PC UEFI.
3. Test `sdv-vcan-fallback` script and verify virtual `can0` interface comes up cleanly.
4. Test `sdv-vehicle-profile` symlink switching and manifest mount validity.
5. Verify FastAPI endpoints (`/api/v1/telemetry`, `/api/v1/vehicles`, `/ws/telemetry`).
6. Build and verify Flutter Android APK generation.

### Manual Verification
1. Boot VMDK in VMware with UEFI enabled.
2. Verify `container-management` service starts without `initializeDefaultHostNetwork` panic.
3. Run `kanto-cm list` to confirm `databroker`, `feedercan`, and `telemetry` are running.
4. Install Android APK on Android device/emulator, point to `ws://192.0.2.193:8000/ws/telemetry`, and observe live cluster animations.
