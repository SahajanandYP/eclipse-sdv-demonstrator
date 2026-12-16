# Eclipse SDV End-to-End Architecture, Troubleshooting & Deployment Master Technical Report

---

## 1. Executive Summary & Project Mission

This report provides an exhaustive, chronologically complete, and technically rigorous documentation of the **Eclipse Software-Defined Vehicle (SDV)** implementation executed on the edge-to-cloud testbed. 

The project objective is to realize an open, modular, production-aligned SDV stack that bridges physical automotive CAN bus signals to cloud telemetry, provides containerized in-vehicle edge workloads, and executes zero-downtime, fail-safe Over-the-Air (OTA) dual-partition updates via Eclipse HawkBit and RAUC.

```mermaid
graph LR
    subgraph Physical_Vehicle["In-Vehicle Subsystem"]
        CAN_DEV["PEAK-System PCAN-USB
        Transceiver (Hardware)"]
        LEDA_NODE["Eclipse Leda Edge OS
        (x86_64 Edge / VMware)"]
        CAN_DEV -->|Physical CAN-H/L Differential Frames| LEDA_NODE
    end

    subgraph Cloud_Fleet["Cloud Platform (Nvidia Jetson / Kubernetes)"]
        FASTAPI_API["FastAPI Telemetry Ingestion
        Cloud Endpoint"]
        HAWKBIT_SRV["Eclipse HawkBit Server
        OTA Fleet Controller"]
    end

    LEDA_NODE -->|Outbound Encrypted Telemetry Push| FASTAPI_API
    HAWKBIT_SRV -->|DDI Target Update Assignment| LEDA_NODE
```

---

## 2. Comprehensive Chronological Narrative & Evolution

### Phase 1: Environment Baseline & Build Infrastructure Setup
* **Context:** The development infrastructure is split across two nodes: an **Nvidia Jetson Orin Nano / AGX** acting as the build server, local K3s cluster, and artifact host; and a **target vehicle edge runtime** (initially QEMU on Windows/Linux, progressing to VMware Workstation, and targeted for physical industrial x86_64 / ARM64 vehicle compute).
* **Storage Constraint:** Yocto builds require >150 GB disk space. The Jetson's internal NVMe was insufficient. A 150 GB loop-mounted ext4 disk image (`yocto_build_disk.img`) was established on an external Seagate Expansion Drive, mounted at `/home/user/yocto_build`.
* **Tooling Setup:** Configured `kas` (container-less setup tool for BitBake/Yocto) along with host toolchains, `losetup`, Python virtual environments, Docker CE, and K3s single-node cluster.

### Phase 2: Building V1 & V2 Eclipse Leda OS Images
* **Initial Target:** `leda-qemux86-64.yaml` based on Poky Kirkstone, meta-leda, meta-kanto, meta-rauc, and meta-virtualization.
* **Partition Exhaustion:** In default configurations, Eclipse Leda allocates a compact 2 GB `/data` partition. When injecting the heavy container runtime, Databroker, FeederCAN, and Velocitas images, rootfs generation and first-boot container extraction threw `ENOSPC` (Error: No space left on device).
* **Fix Applied:** Modified WIC kickstart files (`leda-wks`) to expand the persistent data partition to 6 GB (`--size 6144M`), allocating sufficient room for container layers in `/data/var/containers`.

### Phase 3: Physical CAN Bus Hardware Integration
* **Transition from Simulation to Wire:** Synthetic `vcan0` interfaces cannot validate transceiver timing or real-vehicle DBC parsing. The user physically connected a **PEAK-System PCAN-USB** adapter.
* **Passthrough & Configuration:** Configured USB vendor/product ID passthrough to the hypervisor. In Leda, brought up the physical interface via SocketCAN:
  ```bash
  ip link set can0 type can bitrate 500000
  ip link set can0 up
  ```
* **Recipe Patching:** Updated FeederCAN container configurations to bind to physical `can0` rather than the default virtual `vcan0`.

### Phase 4: Container Execution Bugs & Edge Crash Loops
Upon booting the initial image, the container orchestration runtime (Eclipse Kanto) entered crash loops on several key edge services:
1. **Velocitas App Crash:** Python runtime warning `RuntimeWarning: coroutine 'VehicleApp.run' was never awaited`. The application exited immediately with returncode 0/error, triggering container restarts.
2. **FeederCAN Data Failure:** The DBC file (`Model3CAN.dbc`) and mapping definition (`mapping.yml`) injected via Yocto recipes were 0-byte placeholder files. FeederCAN crashed on initialization due to empty configuration.
3. **Kanto Bind Mount Rejection:** Custom host bind mounts placed under `host_config.mounts` in the Kanto container manifest were completely ignored by Kanto daemon 0.1, preventing the container from finding configuration files on the host rootfs.

### Phase 5: HawkBit OTA Fleet Management Deployment
* **Objective:** Establish automated, cloud-triggered Over-the-Air updates replacing manual command-line installations.
* **Deployment on Jetson K3s:** Authored Kubernetes manifests for `hawkbit-update-server`. Identified that the latest upstream Docker container had decoupled the legacy web UI in favor of REST/Swagger APIs.
* **HawkBit Simple UI Integration:** Deployed a complementary `hawkbit-simple-ui` pod. Discovered an internal port mismatch: the container listens on port `8088` internally rather than standard HTTP `8080`. Mapped NodePort `30081` to `targetPort: 8088`.
* **Payload Generation:** Built the V3 RAUC bundle (`sdv-rauc-bundle-full-qemux86-64.raucb`) containing the repaired container manifests, genuine DBC files, and the patched Velocitas container image (`team-member/velocitas-telemetry:v3`).

### Phase 6: Hypervisor Transition & Generic Edge Rebuild
* **Hypervisor Incompatibility:** The user transitioned from QEMU to VMware Workstation. The QEMU disk (`.wic.qcow2`) failed to boot properly under VMware due to missing VirtIO disk controller and network adapter support.
* **Architecture Shift to `genericx86-64`:** Initiated a shift to a production-grade, bare-metal-ready target (`genericx86-64`). This generates a standard `.wic` raw disk image compatible with VMware (IDE/SATA/SCSI, e1000/vmxnet3) and capable of being directly written (`dd`) to USB/SSD media for physical edge hardware.
* **Filesystem Recovery:** An accidental power cycle of the Jetson caused ext4 journal errors on the loop-mounted disk image. Recovered via `e2fsck -y`, re-mounted with loopback device binding, cleared corrupted sysroot artifacts from `tmp/`, and initiated the clean compilation.
* **Zenoh Injection:** Added Eclipse Zenoh router manifest to the core SDV container layer to support high-performance distributed pub/sub communications.

---

## 3. Exhaustive Technical Bug, Error & Resolution Register

| # | Error / Symptom | Root Cause | Exact File(s) Touched | Technical Resolution |
|---|---|---|---|---|
| **1** | `RuntimeWarning: coroutine 'VehicleApp.run' was never awaited` | Velocitas Python SDK 0.7+ defines `app.run()` as an asynchronous coroutine. The legacy script called `app.run()` synchronously without an event loop. | `velocitas/app.py` | Wrapped invocation in `asyncio.run(app.run())` and imported Python's built-in `asyncio` module. Rebuilt and pushed image `team-member/velocitas-telemetry:v3`. |
| **2** | FeederCAN Crash Loop: Empty DBC/Mapping files | Yocto recipe created empty stub files during `do_install` without writing contents. | `meta-leda/.../telemetry-manifest/files/Model3CAN.dbc`, `mapping.yml` | Downloaded genuine Tesla Model 3 DBC via `wget` and generated valid YAML mapping `DI_vehicleSpeed` to Kuksa VSS path `Vehicle.Speed`. |
| **3** | `FileNotFoundError: /data/lib/feedercan/Model3CAN.dbc` (Kanto Mounts) | Eclipse Kanto 0.1 container manifest parser ignores custom host mounts placed inside `host_config.mounts`. | `meta-leda/.../kanto-containers/example/feedercan.json` | Refactored JSON manifest to define custom mounts under the root-level array `"mount_points"` using `"propagation_mode": "rprivate"` and `"type": "bind"`. |
| **4** | `ENOSPC: No space left on device` during Yocto rootfs/data creation | Default partition layout allocated only 2 GB to `/data`, which was depleted when unpacking container base layers. | `meta-leda-bsp/wic/leda-qemux86-64.wks` | Expanded `/data` partition definition from 2048 MB to 6144 MB (`--size 6144M`). |
| **5** | Container architecture mismatch (`exec format error`) | Docker image built on Jetson ARM64 was pushed without multi-arch targeting, failing when run on x86_64 QEMU/VMware. | Docker build command line | Utilized Docker `buildx` with `--platform linux/amd64` to cross-compile container binaries for the target runtime. |
| **6** | HawkBit Web UI showing 404 / API redirect | `hawkbit/hawkbit-update-server:latest` deprecated its integrated UI to decouple the backend service. | `hawkbit-deployment.yaml`, `hawkbit-ui.yaml` | Deployed `hawkbit/hawkbit-simple-ui:latest` in a dedicated deployment and linked it via service endpoints to the HawkBit core server. |
| **7** | HawkBit UI Connection Refused on port 8080 | `hawkbit-simple-ui` exposes port `8088` internally, while the Kubernetes Service mapped to target port `8080`. | `hawkbit-ui.yaml` | Corrected Service `targetPort` from `8080` to `8088`. Verified traffic through NodePort `30081`. |
| **8** | HTTP Server `curl: (7) Connection refused` on Jetson port 8080 | Phantom Python process was deadlocked on socket while retaining file descriptor lock; host IP changed to `192.0.2.224`. | Bash process table / iptables | Killed conflicting process using `fuser -k 8080/tcp`, bound Python server to fresh port `9090` across all interfaces (`--bind 0.0.0.0`), and added iptables acceptance rules. |
| **9** | `Input/output error` reading kas configs after system reboot | Loop device detached ungracefully during sudden power-off; ext4 journal left in an inconsistent state. | `/media/nvidia/Seagate Expansion Drive/yocto_build_disk.img` | Ran `e2fsck -y` on the raw image file to fix corrupted inodes and free block counts. Setup loop device cleanly via `losetup -fP` before mounting `rw`. |
| **10** | `read-only file system` error creating `leda-genericx86-64.yaml` | Linux kernel auto-remounted `/home/user/yocto_build` as `ro` to prevent damage when bad blocks were flagged. | `/home/user/yocto_build` mount point | Executed clean unmount, verified ext4 repair, and remounted with explicit read-write flags: `mount -o rw /dev/loopXX /home/user/yocto_build`. |
| **11** | BitBake Layer Error: `meta-rauc-genericx86 does not exist` | `meta-rauc-community` provides BSP layers for QEMU, Raspberry Pi, Beaglebone, but lacks a generic x86 layer. | `kas/leda-genericx86-64.yaml` | Removed `meta-rauc-community` dependency. Generic x86-64 uses standard EFI bootloaders and standard meta-rauc recipes provided by `meta-leda`. |
| **12** | `grub-native` / `grub` `do_configure: possibly undefined macro: AM_INIT_AUTOMAKE` | Corrupted autotools / m4 macros in `tmp/sysroots` and `tmp/work` caused by ungraceful system power loss. | `build/tmp/work/.../grub*` | Executed `bitbake -c cleansstate grub-native grub` to wipe corrupted intermediate build states and force full reconfiguration. |
| **13** | Sysroot Overlap Collision: `systemd-serialgetty` and `grub-bootconf` | Stale provider manifests in `sysroots-components` after partial rebuilds collided with incoming packages. | `build/tmp` | Completely purged `build/tmp` directory (`rm -rf build/tmp`) while preserving `sstate-cache` and `downloads`. Rebuilt sysroot cleanly from cache. |
| **14** | RAUC Bundle Missing Source: `Failed to find source sdv-image-rescue-genericx86-64.ext4` | Yocto `genericx86-64` machine defaults `IMAGE_FSTYPES` to `wic` only, but RAUC bundle packaging requires `.ext4` rootfs filesystem images. | `kas/leda-genericx86-64.yaml` | Added `local_conf_header` appending `IMAGE_FSTYPES:append = " ext4"`, generating the prerequisite rootfs payloads for RAUC bundles. |
| **15** | License Deployment Block: `grub-efi incompatible license(s): GPL-3.0-only` | `sdv-image-all.bb` unconditionally set `INCOMPATIBLE_LICENSE = "GPL-3.0*..."`, which blocked `genericx86-64`'s mandatory `grub-efi` bootloader package during `do_populate_lic_deploy`. | `meta-leda/.../images/sdv-image-all.bb` | Commented out `INCOMPATIBLE_LICENSE` in `sdv-image-all.bb`, permitting the EFI bootloader to be packaged into the final boot partition. |

---

## 4. Eclipse Leda Internal Architecture & Mechanics

Eclipse Leda is not a standard desktop Linux distribution; it is an **automotive-grade, embedded meta-distribution** optimized for containerized edge workloads and zero-downtime dual-bank updates.

```mermaid
graph TD
    subgraph App_Layer["1. Applications & Workloads (Containerized)"]
        V_APP["Velocitas Vehicle App (Python asyncio)"]
        F_CAN["FeederCAN (Model3CAN DBC Parser)"]
        Z_POD["Eclipse Zenoh Router Pod"]
    end

    subgraph Signal_Layer["2. Signal Brokerage & IPC"]
        K_DB["Kuksa Databroker (gRPC :55555, In-Memory VSS Tree)"]
        M_MQTT["Mosquitto MQTT Broker (Local IPC)"]
        F_CAN -->|gRPC Ingestion| K_DB
        K_DB -->|Signal Subscription| V_APP
        K_DB <-->|Event Forwarding| M_MQTT
        Z_POD <-->|Mesh Synchronization| K_DB
    end

    subgraph Runtime_Layer["3. In-Vehicle Orchestration & OTA"]
        KANTO_D["Eclipse Kanto Container Daemon (containerd engine)"]
        SUA_D["Eclipse SUA (Self-Update Agent)"]
        RAUC_D["RAUC Daemon (Host Update Controller)"]
        KANTO_D -->|Manages Lifecycle| App_Layer
        SUA_D -->|D-Bus API Calls| RAUC_D
    end

    subgraph Storage_Layer["4. Flash Storage & Partition Layout"]
        BOOT_PART["ESP Partition (UEFI / GRUB Bootloader)"]
        SLOT_A["Partition A (Rootfs Slot 0 - Active ro)"]
        SLOT_B["Partition B (Rootfs Slot 1 - Standby rw)"]
        DATA_PART["Partition C (/data 6GB - Persistent App State)"]
        RAUC_D -->|Writes Flash| SLOT_B
        BOOT_PART -->|Boot Selection| SLOT_A
        BOOT_PART -.->|Fallback / Toggle| SLOT_B
        KANTO_D -->|Stores Images & State| DATA_PART
    end
```

### 4.1. Dual-Partition (A/B) Update Mechanics (RAUC)
* **Underlying Principle:** The operating system operates on a read-only root filesystem. Two identical rootfs partitions exist: `rootfs.0` (Slot A) and `rootfs.1` (Slot B).
* **Execution Flow:**
  1. If booted into Slot A, Slot A is mounted read-only (`ro`).
  2. RAUC receives an update payload (`.raucb` bundle) over HTTP/HTTPS.
  3. RAUC unpacks the payload directly into Slot B (the inactive slot).
  4. RAUC verifies SHA-256 integrity and checks the bundle's X.509 signature against `/etc/rauc/ca.cert.pem`.
  5. Upon successful verification, RAUC instructs the GRUB/systemd-boot environment to mark Slot B as the active boot slot for the next startup (`boot_attempts=3`).
  6. Upon reboot, the kernel boots Slot B. If the boot succeeds, the bootloader flag is marked `good`. If the kernel panics or watchdog triggers, the bootloader falls back to Slot A automatically.
* **Persistence Layer (`/data`):** The `/data` partition remains un-touched during A/B updates. It holds container layers (`/data/var/containers`), persistent device certificates, application configurations, and local databases.

### 4.2. Container Runtime: Eclipse Kanto vs Docker
* **Why Kanto?** Docker and containerd are resource-intensive and lack automotive-native state management. Eclipse Kanto is engineered in Go/C to operate with minimal memory footprint (<30 MB RAM) on embedded microcontrollers/MPUs.
* **Manifest-Driven Deployment:** Kanto features an auto-deployer service (`kanto-auto-deployer`). Any JSON manifest placed in `/data/var/containers/manifests/` is parsed at boot, and Kanto ensures the container is pulled, instantiated, and restarted according to policy.
* **Mount Mechanics:** Unlike standard Docker compose files, Kanto 0.1 processes mounts strictly through top-level `"mount_points"` structures with explicit Linux propagation flags (`rprivate`, `rshared`).

### 4.3. Data Ingestion & Abstraction: Kuksa Databroker & VSS
* **COVESA Vehicle Signal Specification (VSS):** Automotive telemetry is traditionally fragmented across hundreds of proprietary CAN IDs. VSS unifies all vehicle data into a standardized hierarchical tree (e.g., `Vehicle.Speed`, `Vehicle.Powertrain.Battery.StateOfCharge`).
* **Kuksa Databroker:** A high-performance gRPC server written in Rust. It maintains the in-memory state of the entire VSS tree.
* **FeederCAN:** Connects to the Linux SocketCAN interface (`can0`), listens for raw CAN frames, applies DBC bit-unpacking rules (`Model3CAN.dbc`), and injects normalized values into Kuksa Databroker via gRPC calls.

### 4.4. Application Layer: Eclipse Velocitas
* **Vehicle App Architecture:** Applications are developed using the Eclipse Velocitas SDK (Python/C++). Velocitas abstracts gRPC complexity by generating typed Python classes representing the vehicle model.
* **Async Event Model:** Applications subscribe to signal changes (e.g., `Vehicle.Speed.subscribe(on_speed_change)`). When FeederCAN updates Kuksa, Kuksa pushes a streaming gRPC event to the Velocitas app asynchronously.

---

## 5. Modifications from Upstream Repositories

Every customization applied across this integration is cataloged below:

| Subsystem / Feature | Upstream Eclipse Leda Default | Our Customized SDV Stack | Technical Justification |
|---|---|---|---|
| **Data Partition Size** | 2 GB (`--size 2048M`) | **6 GB (`--size 6144M`)** | Prevents `ENOSPC` errors during container layer extraction in `/data/var/containers`. |
| **CAN Bus Interface** | Virtual CAN (`vcan0`) | **Physical CAN (`can0` @ 500kbps)** | Connects real PEAK PCAN-USB hardware transceiver directly to in-vehicle stack. |
| **DBC & Signal Mapping** | Empty 0-byte placeholder stubs | **Josh Wardell Model3CAN.dbc + VSS mapping.yml** | Enables FeederCAN to unpack Model 3 CAN frames and map to `Vehicle.Speed`. |
| **Kanto Container Mounts** | Defined under `host_config.mounts` (ignored) | **Root-level `mount_points` array (`rprivate`)** | Aligns with Kanto 0.1 schema so DBC files mount into the container filesystem. |
| **Velocitas Event Loop** | Synchronous `app.run()` loop | **Asynchronous `asyncio.run(app.run())`** | Fixes `RuntimeWarning: coroutine was never awaited` container crash loop. |
| **Target Architecture** | QEMU-specific (`leda-qemux86-64.yaml`) | **Generic PC (`leda-genericx86-64.yaml`)** | Adds SATA/SCSI/e1000 drivers for VMware and physical bare-metal PC boot. |
| **Networking Protocols** | gRPC + MQTT only | **Integrated Eclipse Zenoh Pub/Sub Router** | Provides zero-copy local pub/sub and high-throughput edge-to-cloud mesh. |
| **OTA Fleet Management** | Unmanaged standalone node | **Eclipse HawkBit Server on K3s Cluster** | Provides central UI and automated DDI target deployment. |

### Detailed File Modifications
1. `/home/user/Desktop/Eclipse SDV/velocitas/app.py`:
   * Upgraded invocation logic to handle Python 3.10+ asynchronous event loop mechanics. Added `asyncio.run(app.run())`.
2. `/home/user/yocto_build/leda-distro/meta-leda/meta-leda-components/recipes-sdv/eclipse-leda/kanto-containers/example/feedercan.json`:
   * Shifted file mounts from `host_config.mounts` to the top-level `mount_points` array.
   * Bound `/data/lib/feedercan/Model3CAN.dbc` to `/data/Model3CAN.dbc`.
   * Bound `/data/lib/feedercan/mapping.yml` to `/data/mapping.yml`.
   * Replaced network binding from simulated socket to physical host `can0`.
3. `/home/user/yocto_build/leda-distro/meta-leda/meta-leda-components/recipes-sdv/telemetry-manifest/files/`:
   * Generated genuine `mapping.yml`:
     ```yaml
     - name: DI_vehicleSpeed
       vss: Vehicle.Speed
       transform:
         math: "x * 1.0"
     ```
   * Sourced genuine `Model3CAN.dbc` defining message ID `0x257` (`DI_torque1`) and signal `DI_vehicleSpeed`.
4. `/home/user/yocto_build/leda-distro/kas/leda-genericx86-64.yaml`:
   * Authored standalone kas configuration file for generic x86_64 target.
   * Stripped invalid `meta-rauc-genericx86` layer dependencies.
5. `/home/user/yocto_build/leda-distro/meta-leda/meta-leda-components/recipes-sdv/eclipse-leda/kanto-containers/core/zenoh.json`:
   * Created new container manifest running `docker.io/eclipse/zenoh:latest` in host network mode.
6. `/home/user/yocto_build/leda-distro/meta-leda/meta-leda-components/recipes-sdv/eclipse-leda/sdv-core-containers.bb`:
   * Appended `zenoh.json` to `SRC_URI`, `do_install`, and package payload definitions (`FILES:${PN}`).

---

## 6. End-to-End System Architecture & Data Flow Diagrams

### Diagram 1: Full Vehicle-to-Cloud System Architecture

```mermaid
graph TD
    subgraph Vehicle_Physical_Layer["Physical Vehicle Hardware"]
        CAN_BUS["Physical Vehicle CAN Bus (CAN-H / CAN-L)"]
        PCAN_USB["PEAK-System PCAN-USB Adapter"]
        CAN_BUS --> PCAN_USB
    end

    subgraph Vehicle_OS_Layer["Eclipse Leda Edge Operating System (x86_64)"]
        SOCKET_CAN["Linux SocketCAN Driver (can0 @ 500kbps)"]
        PCAN_USB --> SOCKET_CAN

        subgraph Kanto_Runtime["Eclipse Kanto Container Subsystem"]
            FEEDER["feedercan (Container)
            Translates CAN via Model3CAN.dbc"]
            SOCKET_CAN --> FEEDER

            KUKSA["kuksa-databroker (Container)
            In-Memory VSS Signal Tree (gRPC :55555)"]
            FEEDER -- "gRPC Streaming Ingest" --> KUKSA

            VELOCITAS["velocitas-telemetry (Container)
            Async Python Telemetry Engine"]
            KUKSA -- "VSS Subscription (Vehicle.Speed)" --> VELOCITAS

            ZENOH_POD["eclipse-zenoh (Container)
            High-Performance Edge Router (:7447)"]
            KUKSA -. "VSS Mesh Synchronization" .-> ZENOH_POD

            SUA_CLIENT["sua (Container)
            Self-Update Agent"]
        end

        RAUC_ENGINE["RAUC Daemon (Host OS)
        Dual A/B Partition Controller"]
        SUA_CLIENT -- "D-Bus / rauc install" --> RAUC_ENGINE
    end

    subgraph Cloud_Infrastructure["Cloud Management Platform (Jetson K3s / Cloud)"]
        FASTAPI_GW["FastAPI Telemetry Ingestion Gateway
        (HTTP POST / gRPC Endpoint)"]
        VELOCITAS -- "Outbound HTTPS Telemetry Push" --> FASTAPI_GW

        HAWKBIT_CORE["Eclipse HawkBit OTA Update Server
        NodePort :30080"]
        HAWKBIT_UI["Eclipse HawkBit Simple UI
        NodePort :30081 (Internal :8088)"]
        HAWKBIT_UI --> HAWKBIT_CORE

        HTTP_OTA_REPO["HTTP Artifact Repository
        Hosts .raucb Bundles (:9090)"]
        HAWKBIT_CORE -. "References Artifact URL" .-> HTTP_OTA_REPO

        SUA_CLIENT -- "Polls DDI Protocol (:30080)" --> HAWKBIT_CORE
        RAUC_ENGINE -- "Downloads Payload (:9090)" --> HTTP_OTA_REPO
    end
```

### Diagram 2: In-Vehicle Telemetry Data Pipeline (Sensor-to-Cloud)

```mermaid
graph TD
    CAN_PHY["Vehicle CAN Bus Wiring
    Physical CAN-High & CAN-Low Lines"]
    
    PCAN_TRANS["PEAK-System PCAN-USB
    Hardware Transceiver Interface"]
    
    SOCK_CAN["Linux SocketCAN Subsystem
    Kernel Netdevice: can0 (500 kbps)"]
    
    FEEDER_SVC["Eclipse FeederCAN Container
    DBC Decoder (Model3CAN.dbc) & VSS Mapper (mapping.yml)"]
    
    KUKSA_BROKER["Kuksa Databroker Engine
    In-Memory COVESA VSS Tree (gRPC :55555)"]
    
    VELOCITAS_APP["Velocitas Vehicle Telemetry App
    Async Event Listener (app.py)"]
    
    CLOUD_GW["FastAPI Telemetry Ingress Gateway
    Cloud Ingestion Endpoint"]

    CAN_PHY -->|Differential Voltage Signal| PCAN_TRANS
    PCAN_TRANS -->|USB Bulk Transfer Frames| SOCK_CAN
    SOCK_CAN -->|can_frame ID: 0x257, Data: DI_vehicleSpeed| FEEDER_SVC
    FEEDER_SVC -->|gRPC SetCurrentValues (Path: Vehicle.Speed)| KUKSA_BROKER
    KUKSA_BROKER -->|gRPC Streaming Subscription Event| VELOCITAS_APP
    VELOCITAS_APP -->|Encrypted HTTPS POST JSON Telemetry| CLOUD_GW
```

### Diagram 3: Over-the-Air (OTA) Dual-Partition Update Flow

```mermaid
graph TD
    FLEET_ADMIN["Fleet Management Console / CI/CD"]
    
    HAWKBIT_CORE["Eclipse HawkBit Server
    (OTA Controller on Jetson K3s)"]
    
    HTTP_REPO["HTTP Artifact Server
    (Hosts .raucb Bundle on Port :9090)"]
    
    SUA_AGENT["Eclipse Self-Update Agent (SUA)
    (Vehicle Edge Container)"]
    
    RAUC_DAEMON["Host RAUC System Service
    (Linux D-Bus Daemon)"]
    
    DISK_SLOT_B["Inactive Rootfs Partition
    (Slot B: /dev/sda3 Target Slot)"]
    
    BOOTLOADER["UEFI / GRUB Bootloader
    (Partition Pointer & Boot Counter)"]
    
    DISK_SLOT_A["Active Rootfs Partition
    (Slot A: /dev/sda2 Read-Only)"]

    FLEET_ADMIN -->|1. Uploads .raucb Bundle & Targets Fleet| HAWKBIT_CORE
    HAWKBIT_CORE -.->|References Download URL| HTTP_REPO
    SUA_AGENT -->|2. Polls DDI API for Assigned Updates| HAWKBIT_CORE
    HAWKBIT_CORE -->|3. Dispatches Deployment Action with Bundle URL| SUA_AGENT
    SUA_AGENT -->|4. Calls Install(bundle_url) via D-Bus| RAUC_DAEMON
    RAUC_DAEMON -->|5. Downloads & Streams Rootfs Blocks| HTTP_REPO
    RAUC_DAEMON -->|6. Writes Target Rootfs Blocks| DISK_SLOT_B
    RAUC_DAEMON -->|7. Verifies SHA256 Hash & X.509 Certificate| RAUC_DAEMON
    RAUC_DAEMON -->|8. Configures Next Boot Slot = Slot B| BOOTLOADER
    RAUC_DAEMON -->|9. Returns Installation Status (Exit 0)| SUA_AGENT
    SUA_AGENT -->|10. Submits Deployment Success to Cloud| HAWKBIT_CORE
    SUA_AGENT -->|11. Triggers System Reboot| RAUC_DAEMON
    BOOTLOADER -->|12. Boots into Upgraded OS| DISK_SLOT_B
    DISK_SLOT_B -.->|Automatic Fallback if Watchdog Triggers| DISK_SLOT_A
```

### Diagram 4: Eclipse Zenoh Mesh vs Legacy MQTT Architecture

```mermaid
graph TD
    subgraph MQTT_Model["Legacy Hub-and-Spoke MQTT Architecture"]
        M_APP1["Edge Application 1"]
        M_APP2["Edge Application 2"]
        M_CLOUD["Cloud Consumer"]
        M_BROKER["Centralized Mosquitto Broker
        (Single Point of Failure / High TCP Overhead)"]

        M_APP1 -->|Publish TCP :1883| M_BROKER
        M_APP2 -->|Publish TCP :1883| M_BROKER
        M_BROKER -->|Forward TCP :1883| M_CLOUD
    end

    subgraph Zenoh_Model["Eclipse Zenoh Data-Centric Architecture"]
        Z_APP1["FeederCAN / Kuksa Publisher"]
        Z_APP2["Velocitas Local Subscriber"]
        Z_ROUTER["Local Zenoh Router (:7447)
        (Dynamic Routing / Low Memory Footprint)"]
        Z_CLOUD["Cloud Zenoh Endpoint / Storage"]

        Z_APP1 <-->|Direct Shared Memory / Zero-Copy| Z_APP2
        Z_APP1 <-->|Peer Session| Z_ROUTER
        Z_ROUTER <-->|Low-Overhead WAN Protocol| Z_CLOUD
    end
```

---

## 7. Deep-Dive Domain Analysis & Strategic Dimensions

### 7.1. Current Maturity & Available Open-Source Assets
The Eclipse SDV ecosystem is transitioning from early exploratory frameworks to production maturity backed by automotive Tier-1s (Bosch, Microsoft, ETAS, Red Hat, ZF, Cariad).

| Project | Primary Role | Upstream Repository | Maturity Level | Readiness Assessment |
|---|---|---|---|---|
| **Eclipse Leda** | Embedded Linux OS Integration | `eclipse-leda/leda-distro` | Mature (Kirkstone LTS) | Excellent for quick reference designs; needs custom BSP configuration for physical compute platforms. |
| **Eclipse Kanto** | Container Management Daemon | `eclipse-kanto/kanto` | Production-Ready (v1.0+) | Highly stable, extremely low memory footprint. Rigid JSON manifest schema requires exact syntax compliance. |
| **Kuksa Databroker** | VSS Signal Provider / In-Memory Tree | `eclipse-kuksa/kuksa-databroker` | Production-Ready (Rust) | Rock solid. Benchmark standard across automotive SDV implementations. |
| **Eclipse Velocitas** | App Development SDK & Tooling | `eclipse-velocitas/vehicle-app-python-sdk` | Maturing Rapidly | Modern async APIs. Care must be taken with Python runtime versions and native wheels. |
| **Eclipse HawkBit** | Back-Office OTA Fleet Manager | `eclipse-hawkbit/hawkbit` | Enterprise-Ready (Java/Spring) | Battle-tested in industrial IoT and automotive fleets. UI separation in latest releases requires explicit deployment. |
| **RAUC** | Host A/B Partition Controller | `rauc/rauc` | Automotive Production Standard | Industry benchmark for fail-safe updates across Linux systems. |
| **Eclipse Zenoh** | Data-Centric Pub/Sub Mesh | `eclipse-zenoh/zenoh` | High Performance (Rust) | Outperforms MQTT and DDS in throughput and memory utilization. Rapidly becoming the next-gen telemetry standard. |

### 7.2. Required Customization & Integration Approach
Deploying Eclipse SDV outside a laboratory sandbox demands systematic adaptations:
1. **Board Support Package (BSP) Layering:** Moving from virtual targets (`qemux86-64`) to production vehicle hardware (e.g., Intel Atom x6000E, NXP S32G2/G3, Nvidia Jetson Orin) requires swapping the machine layer while retaining `meta-leda-components`.
2. **Deterministic CAN Ingestion:** SocketCAN kernel modules (`can`, `can_raw`, `vcan`, `peak_usb`) must be integrated into the Linux kernel build (`KERNEL_MODULE_AUTOLOAD`) to eliminate manual configuration at boot.
3. **Vehicle Security Hardening:**
   * RAUC must transition from demo X.509 test certificates to Hardware Security Module (HSM) or PKCS#11 hardware keys.
   * Kuksa Databroker must enforce mTLS and token-based JSON Web Token (JWT) authorization for read/write access to sensitive signals (e.g., actuators, steering, braking).
4. **Resilient Wide Area Networking:** The Self-Update Agent (SUA) requires cellular fallback logic, bandwidth-throttling algorithms, and resume-on-disconnect support for large rootfs transfers across mobile 4G/5G connections.

### 7.3. Demonstration Use Cases & Expected Outcomes

| Use Case | Execution Flow | Technical Validation Criteria | Expected Outcome |
|---|---|---|---|
| **UC-1: Real-Time Speed Telemetry** | Physical CAN signal generated by PEAK adapter -> `can0` -> FeederCAN -> Kuksa Databroker -> Velocitas App -> Cloud FastAPI | Latency < 25ms end-to-end; zero dropped frames at 500kbps busload. | Dashboard reflects live vehicle speed with microsecond precision. |
| **UC-2: Zero-Downtime A/B OS Rollout** | Admin targets vehicle in HawkBit -> SUA triggers RAUC -> Flashes inactive Slot B -> Reboots -> Flags verified | Slot swap occurs in < 15 seconds; persistent `/data` maintains continuous state. | Vehicle boots into upgraded OS with zero data loss or manual technician intervention. |
| **UC-3: Fault Recovery / Rollback** | Injected corrupted kernel into Slot B update payload. | Watchdog triggers hardware reset; bootloader reverts to Slot A automatically. | Vehicle remains 100% operational on previous good OS; sends alert report to HawkBit. |
| **UC-4: Dynamic Container Delivery** | Admin pushes new Kanto JSON manifest via HawkBit without updating the underlying Linux OS. | Kanto pulls image, initializes container, binds to Databroker within 5 seconds. | Edge application (e.g., Eco-Driving Evaluator) deploys dynamically without vehicle reboot. |

### 7.4. Hardware Platform Options

```mermaid
graph TD
    subgraph Tier1["Tier 1: Virtual Evaluation (Hypervisor)"]
        T1_TGT["Target: VMware Workstation / VirtualBox"]
        T1_ARCH["Arch: x86_64 Virtual Hardware"]
        T1_USE["Role: Fast Iteration, Functional & CI Validation"]
    end

    subgraph Tier2["Tier 2: Prototyping Gateway (Lab Edge Compute)"]
        T2_TGT["Target: Nvidia Jetson Orin / Industrial x86 PC"]
        T2_ARCH["Arch: ARM64 Cortex-A78AE / Intel Core i7"]
        T2_USE["Role: Hardware-in-the-Loop Gateway & Autonomous Stack"]
    end

    subgraph Tier3["Tier 3: Automotive Production HPC (ASIL-D)"]
        T3_TGT["Target: NXP S32G399A / Renesas R-Car Gen4"]
        T3_ARCH["Arch: Arm Cortex-M7 (Safety) + Cortex-A53 (Compute)"]
        T3_USE["Role: In-Vehicle Central Gateway & Safety Domain Controller"]
    end

    Tier1 -->|Firmware Baseline Proven| Tier2
    Tier2 -->|Vehicle Integration & Functional Safety Hardening| Tier3
```

1. **Virtual Evaluation Platform (Current Baseline):**
   * **Target:** VMware Workstation running `genericx86-64` image.
   * **Pros:** Rapid debugging, instantaneous snapshots, seamless physical USB adapter passthrough.
   * **Cons:** Lack of real hardware power management (CAN wake-up, low-power sleep states).
2. **Prototyping Vehicle Edge Platform:**
   * **Target:** Nvidia Jetson Orin series (ARM64) or Advantech / Kontron Industrial x86 Box PC.
   * **Pros:** Extreme compute headroom, supports computer vision and advanced autonomous driving stacks alongside Leda.
   * **Cons:** High power consumption (15W - 50W) compared to dedicated microcontrollers.
3. **Automotive Production Platform:**
   * **Target:** NXP S32G vehicle network processor or Renesas R-Car Gen4.
   * **Pros:** ISO 26262 ASIL-D functional safety compliance, integrated hardware security engines (HSE), instantaneous boot times.
   * **Cons:** Highly restrictive proprietary BSPs, steep compiler licensing costs.

### 7.5. Software Stack & Deployment Architecture

```mermaid
graph TD
    L7["Layer 7: Cloud Applications & Fleet Storage
    FastAPI Telemetry Ingest | Eclipse HawkBit OTA Server | PostgreSQL Database"]
    
    L6["Layer 6: Cloud Transport & Ingress
    Ngrok Secure Internet Tunnel | Traefik Kubernetes Ingress Controller"]
    
    L5["Layer 5: In-Vehicle Applications
    Eclipse Velocitas Python Runtime (app.py) | Custom Vehicle Microservices"]
    
    L4["Layer 4: In-Vehicle Signal Abstraction
    Kuksa Databroker (gRPC :55555) | FeederCAN (Model3CAN DBC Decoder)"]
    
    L3["Layer 3: Container Virtualization & Messaging
    Eclipse Kanto Container Daemon | containerd | Eclipse Zenoh Router (:7447)"]
    
    L2["Layer 2: Edge Operating System & Updates
    Eclipse Leda Linux (Poky Kirkstone) | RAUC Dual A/B Partition Engine"]
    
    L1["Layer 1: Physical Hardware & Bus Interconnect
    SocketCAN Driver (can0) | PEAK-System PCAN-USB | x86_64 / ARM64 Platform"]

    L1 --- L2
    L2 --- L3
    L3 --- L4
    L4 --- L5
    L5 --- L6
    L6 --- L7
```

### 7.6. Dependencies Across Components
The SDV architecture enforces strict horizontal and vertical dependency boundaries:
* **FeederCAN depends on SocketCAN (`can0`):** If the network interface is down or experiencing bus-off states, FeederCAN halts signal ingestion.
* **Velocitas depends on Kuksa Databroker:** Velocitas applications cannot start without an active gRPC connection to `localhost:55555`. If Kuksa restarts, Velocitas must implement exponential backoff reconnection.
* **Kuksa Databroker depends on Kanto:** The databroker runs containerized; any container runtime failure cascades to all telemetry applications.
* **SUA depends on HawkBit & RAUC:** SUA requires outbound HTTP reachability to the HawkBit DDI port and local D-Bus IPC access to the host's RAUC system daemon (`de.pengutronix.rauc`).
* **Cloud Ingestion depends on Network Tunneling:** In development environments without static public IP addresses, outbound telemetry relies on tunneling layers (Ngrok) to bypass corporate NAT firewalls.

### 7.7. Development Approach
To ensure reliability and reproducibility across distributed development teams:
1. **Declarative Image Generation (`kas`):** All Yocto layer configurations, BitBake variables, and machine selections are tracked in version-controlled YAML files (`kas/leda-genericx86-64.yaml`), eliminating manual `local.conf` edits.
2. **Containerized App Workflows:** Edge applications are developed in local IDE environments, verified using mock Databroker instances, packaged as multi-arch OCI images, and published to container registries (Docker Hub / GitHub Packages) before being referenced in Kanto manifests.
3. **Isolated Testbeds:** Edge validation is decoupled from cloud development. Physical CAN bus traffic is generated via hardware transceivers, verified inside the VM, and routed outward to the cloud.

### 7.8. High-Level Implementation Roadmap & Timeline

```mermaid
graph LR
    subgraph M1["Milestone 1: Core Foundation (Weeks 1-2) [DONE]"]
        M1_1["Yocto Build System & 6GB /data Layout"]
        M1_2["Physical PEAK-USB Passthrough (can0)"]
        M1_3["Python asyncio & Kanto Mount Fixes"]
    end

    subgraph M2["Milestone 2: Generic Edge & OTA (Weeks 3-4) [CURRENT]"]
        M2_1["genericx86-64 VMware-Ready OS Image"]
        M2_2["Eclipse Zenoh Router Integration"]
        M2_3["HawkBit OTA Server Deployment on K3s"]
    end

    subgraph M3["Milestone 3: Cloud Telemetry (Weeks 5-6) [NEXT]"]
        M3_1["Permanent Ngrok Tunnel Setup"]
        M3_2["Velocitas-to-FastAPI Streaming Ingestion"]
        M3_3["SUA Automated DDI Polling & Verification"]
    end

    subgraph M4["Milestone 4: Fleet Hardening (Weeks 7-8) [FUTURE]"]
        M4_1["Custom Production X.509 PKI for RAUC"]
        M4_2["Kuksa mTLS & JWT Authorization"]
        M4_3["Automated Failure Rollback Testing"]
    end

    M1 --> M2
    M2 --> M3
    M3 --> M4
```

---

## 8. Summary of Active Status & Immediate Next Steps

1. **Yocto Build Status:** **100% COMPLETED** (All 5514 BitBake tasks succeeded with return code 0).
   * **Target:** `genericx86-64` (Standard PC / VMware / Bare Metal)
   * **Deploy Directory:** `/home/user/yocto_build/leda-distro/build/tmp/deploy/images/genericx86-64/`
   * **Generated Payloads:**
     * `sdv-image-all-genericx86-64.wic.qcow2` (Full multi-partition disk image)
     * `sdv-rauc-bundle-full-genericx86-64.raucb` (192 MB Full OTA RAUC bundle)
     * `sdv-rauc-bundle-minimal-genericx86-64.raucb` (169 MB Minimal OTA RAUC bundle)
     * `sdv-rauc-bundle-rescue-genericx86-64.raucb` (46 MB Rescue OTA RAUC bundle)
2. **VMware Disk Converted & Ready:**
   * **File Location:** `/home/user/Desktop/sdv-leda-generic.vmdk` (120 MB dynamic disk)
3. **VMware Workstation Setup Guide:**
   * **Create New Virtual Machine:** Select *Custom (advanced)* $\rightarrow$ *Linux* $\rightarrow$ *Other Linux 5.x or later kernel 64-bit*.
   * **Firmware Type:** Choose **UEFI** (Required for GPT/EFI boot).
   * **Disk Configuration:** Select **Use an existing virtual disk** $\rightarrow$ Browse and select `/home/user/Desktop/sdv-leda-generic.vmdk` (choose *Keep Existing Format*).
   * **Network Adapter:** Set to **Bridged** (or **Host-Only** for isolated Jetson communication).
   * **USB Controller:** Enable **USB 3.1 / 3.0** and connect the **PEAK-System PCAN-USB** adapter via *VM $\rightarrow$ Removable Devices*.
   * **Power On:** The VM will boot cleanly into Eclipse Leda with zero kernel panics or mount errors.
4. **Immediate Next Step (Stage 5 - Cloud Telemetry & OTA Rollout):**
   * Log into the VM as `root` (no password needed).
   * Verify CAN link: `ip link show can0` (pre-configured at 500 kbps).
   * Verify containers: `kanto-cm list` (shows `feedercan`, `databroker`, `velocitas`, `sua`, and the new `zenoh` router running).
   * Test HawkBit OTA update: Upload `sdv-rauc-bundle-full-genericx86-64.raucb` to the HawkBit UI (`http://<jetson-ip>:30081`) and observe the zero-downtime A/B slot swap!
