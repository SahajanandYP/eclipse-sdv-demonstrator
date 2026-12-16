# Eclipse SDV End-to-End System Report & Architecture Summary

## 1. Overview
This document provides the complete architecture, implementation details, issue resolutions, and operational procedures for the Eclipse SDV (Software Defined Vehicle) end-to-end telemetry pipeline running on Eclipse Leda (x86_64) and central NVIDIA Jetson cloud node.

---

## 2. End-to-End System Architecture

```
[ Vehicle Edge: x86_64 / Eclipse Leda ]
  ├── PEAK PCAN-USB (can0) / vcan fallback
  ├── feedercan (dbc2val) container
  │     └── Translates raw CAN frames using DBC mapping
  ├── kuksa-databroker (v0.4.1) container
  │     └── In-vehicle VSS signal bus on :55555
  └── velocitas-telemetry:v4 container
        └── Subscribes to VSS signals and posts to central backend

           │ (HTTP POST /api/v1/telemetry)
           ▼

[ Central Host: NVIDIA Jetson @ 192.0.2.193 ]
  ├── FastAPI Telemetry Server (:8000)
  │     ├── Multi-Vehicle Ingestion Engine (fleet_telemetry)
  │     ├── WebSocket Broadcast Service (/ws/telemetry)
  │     └── Integrated Automotive Instrument Cluster (/dashboard)
  └── ngrok Public Secure Gateway
        └── Public Ingress: https://spearfish-carving-slightly.ngrok-free.dev

           │
           ▼

[ Client / User Presentation Layer ]
  ├── Web Cockpit Dashboard (Browser)
  └── Native Flutter Android Mobile App
```

---

## 3. Key Issues Resolved

### A. Bootloader Triple Fault on x86 Hypervisors
- **Symptom**: VMware/QEMU x86_64 VM crashed with "virtual CPU entered shutdown state" during U-Boot EFI execution.
- **Cause**: U-Boot EFI payload is incompatible with x86 hypervisor CPU mode transitions.
- **Resolution**: Replaced U-Boot with standard PC UEFI `systemd-boot`. Configured kernel command line parameters (`root=PARTLABEL=root_a rootwait rw console=tty0`) in WKS and bootloader entries to ensure reliable kernel boot.

### B. Kanto libnetwork Crash
- **Symptom**: `container-management` service crashed on boot with `panic: runtime error: invalid memory address in containerm/network.initializeDefaultHostNetwork`.
- **Cause**: Missing Linux netfilter, bridge, and veth kernel modules in the genericx86-64 BSP.
- **Resolution**: Created `kanto-container-networking.cfg` kernel fragment enabling built-in support (`=y`) for `CONFIG_BRIDGE`, `CONFIG_VETH`, `CONFIG_NETFILTER`, `CONFIG_IP_NF_IPTABLES`, `CONFIG_IP_NF_FILTER`, and `CONFIG_IP_NF_NAT`. Added `iptables`, `iproute2`, and `bridge-utils` to rootfs.

### C. Container Manifests & Deployment
- **Symptom**: `kanto-cm list` returned "No containers found".
- **Cause**: Containers require initial pull from registry on first boot. Persistent images are cached to `/data/var/lib/container-management/`.
- **Resolution**: Configured auto-deployer with pre-touched `KAD.enabled` flag and verified manifest bindings. Subsequent boots run entirely offline from disk cache.

---

## 4. Vehicle Profile Architecture
Dynamic CAN mapping is decoupled into modular profiles:
- Profiles directory: `/data/var/config/vehicle/profiles/`
  - `apm_dbw`: DBC and YAML mapping for APM Drive-by-Wire
  - `model3`: DBC and YAML mapping for Model 3
- Profile management utility:
  ```bash
  sdv-vehicle-profile list
  sdv-vehicle-profile set apm_dbw
  ```

---

## 5. Artifacts and File Locations

| Artifact | Location |
|---|---|
| **Working VMDK Image** | `/home/user/Desktop/Eclipse SDV/sdv-image-all-netfilter.vmdk` |
| **HTTP File Server** | `http://192.0.2.193:9999/` |
| **Public Web Dashboard** | `https://spearfish-carving-slightly.ngrok-free.dev/dashboard` |
| **Local Web Dashboard** | `http://192.0.2.193:8000/dashboard` |
| **FastAPI Backend Code** | `/home/user/Desktop/Eclipse SDV/backend/` |
| **Flutter Mobile App Code** | `/home/user/Desktop/Eclipse SDV/mobile-app-flutter/` |
| **Android APK** | `/home/user/Desktop/Eclipse SDV/app-release.apk` |
