# Comprehensive 15-Item SDV Production Platform Plan

---

## Overview

This plan addresses all 15 checklist requirements for the complete **Eclipse SDV Platform**:

```
+-------------------------------------------------------------------------------------------------------------------------+
|                                                   SYSTEM ARCHITECTURE                                                   |
+-------------------------------------------------------------------------------------------------------------------------+

  [ CENTRAL JETSON AGX ORIN (Cloud / Edge Server) ]
  ├── 1. Jetson User & Fleet Admin App (GUI & API inspecting user profiles, driver licenses, vehicle owners, and fleets)
  ├── 2. Central OTA Notification & Release Control Plane (Stages updates, broadcasts update notifications to mobile app)
  ├── 3. Resilient Error Isolation (Receives vehicle crash/fault alerts without system corruption)
  └── 4. Central Zenoh WAN Router & Fleet Registry

  [ VEHICLE ONBOARD STACK ]
  ├── 5. Priority Auto-Run Systemd Service
  ├── 6. Startup Splash & Needle Sweep Sequence (Eclipse SDV, industry partner, KLE Tech branding + odometer self-test)
  ├── 7. First-Time VSS Onboarding & Calibration Wizard (interactive CAN / J1939 / OBD-II / DBC importer)
  ├── 8. Generalized Open-Source VSS Signal Mapping Catalog (Standard OBD-II, J1939, EV Battery CAN)
  ├── 9. Local Eclipse KUKSA Databroker & 5 Velocitas Applications
  └── 10. BLE Proximity & Local Wi-Fi Bridge

  [ MOBILE COMPANION APP (iOS & Android) ]
  ├── 11. Flutter Cross-Platform App with BLE Proximity Keyless Entry + Remote Internet Cloud Telematics
  ├── 12. OTA Update User Consent Modal & Notification Engine ("Software Update Available: Install Now / Later")
  ├── 13. Visual Connection & Pairing Guide (Step-by-step pairing walkthrough)
  └── 14. App Store & Google Play Store Deployment Configurations & Fastlane Pipeline
```

---

## 15-Item Task Breakdown

### Task 1: User Profile & Fleet Management App on Jetson
- **Component**: `central_server/admin_app.py` & `central_server/registry/user_service.py`
- **Features**: GUI and REST endpoint for managing user profiles, assigned vehicle permissions, driver preferences (seat/speed limits), and digital key authentication tokens.

### Task 2: Generalized Open-Source CAN & VSS Mapping Catalog
- **Component**: `config/standard_vss_catalog.json` & `vehicle_adapters/base/catalog_mapper.py`
- **Features**: Pre-loaded open-source mapping tables for:
  - **Standard OBD-II PIDs** (Speed 0x0D, RPM 0x0C, Throttle 0x11, Battery Voltage 0x42)
  - **Standard SAE J1939 PGNs** (PGN 65265 Cruising Speed, PGN 65226 DTCs, PGN 65262 Engine Temp)
  - **Standard Open EV CAN** (BMS SoC, Cell Voltages, Inverter Temperatures)
  - **Custom DBC importer** (VIRYA APM, etc.)

### Task 3: One-Line Online Installation Script
- **Component**: `deployment/scripts/install_vehicle_online.sh`
- **Features**: `curl -sSL https://raw.githubusercontent.com/.../install_vehicle_online.sh | bash`
  - Detects architecture (`ARM64` / `x86_64`), installs required dependencies, configures systemd priority startup, and initiates first-time setup.

### Task 4: First-Time VSS Onboarding Wizard
- **Component**: `tools/onboard_vehicle_vss.py`
- **Features**: Interactive terminal / GUI wizard:
  1. Detects CAN / virtual bus.
  2. Offers standard templates (OBD-II, J1939, EV Skateboard, Custom DBC).
  3. Validates live frame reception.
  4. Generates verified `config/vss_mapping.yaml`.

### Task 5: Visual Guide for Mobile Installation & Connection
- **Component**: `docs/mobile_install_and_connection_guide.md` & `docs/mobile_setup_widget.html`
- **Features**: Clean step-by-step visual tutorial showing how to install APK/TestFlight, pair via Bluetooth Low Energy or QR code scan, and connect over remote cloud telematics.

### Task 6: OTA Notification & User-Controlled Update Workflow
- **Component**: `applications/ota_manager_app.py` & Mobile App OTA Notification Banner
- **Features**: When connected to internet, vehicle detects new version on Jetson $\rightarrow$ pushes notification to mobile companion $\rightarrow$ user taps `[Install Now]` or `[Dismiss]` $\rightarrow$ atomic update with health-check and automated rollback.

### Task 7 & 8: Mobile App with Remote Telematics & BLE
- **Component**: `mobile_app/` & `mobile_bridge/ble_proximity_handler.py`
- **Features**: Dual-mode connection:
  - **Near vehicle**: Connects over Bluetooth Low Energy (instant keyless entry lock/unlock).
  - **Far away**: Seamlessly switches to Cloud / Internet mode via Central Jetson Hub.

### Task 9: App Store & Google Play Store Deployment Configurations
- **Component**: `docs/app_store_deployment.md`, `mobile_app/android/`, and `mobile_app/ios/`
- **Features**: Production `build.gradle`, `AndroidManifest.xml` permissions, iOS `Info.plist` (Bluetooth/Location keys), and Fastlane CI/CD automation.

### Task 10: 100% Eclipse SDV Alignment
- All layers strictly use **Eclipse KUKSA**, **COVESA VSS v4.0**, **Eclipse Velocitas**, **Eclipse OpenSOVD**, **Eclipse Zenoh**, **Eclipse Ankaios**, and **Eclipse Kanto**.

### Task 11: BLE Proximity Detection
- Native BLE GATT server and proximity rssi signal strength monitoring.

### Task 12: Startup Splash & Cluster Needle Sweep (Eclipse, industry partner, KLE Tech)
- **Component**: `dashboard/native_cluster.py`
- **Features**:
  - Full-screen automotive OEM boot sequence.
  - Displays **Eclipse SDV**, **industry partner**, and **KLE Technological University** logos.
  - Dynamic gauge needle sweep (0 $\rightarrow$ 60 $\rightarrow$ 0 km/h) with warning light self-test before entering live cluster mode.

### Task 13: Jetson Error Isolation & Fault Notification
- **Component**: `central_server/registry/fault_notifier.py`
- **Features**: Vehicle faults and crash reports trigger asynchronous alerts on Central Registry without interrupting Jetson core daemons.

### Task 14 & 15: Full Git Documentation & Final Summary
- All changes committed to Git with comprehensive guides.

---

## Verification Plan

1. **Automated Unit & E2E Tests**: Test admin user service, open-source VSS catalog mapping, OTA notification workflow, and BLE proximity logic.
2. **Dashboard Boot Test**: Run `python3 dashboard/native_cluster.py` to verify the Eclipse, industry partner, and KLE Tech splash screen and needle sweep animation.
3. **Admin User Profile Test**: Verify user profile creation and digital key assignment on the Central Server.
4. **Mobile Guide & App Test**: Verify Flutter mobile app and interactive visual connection guide.
