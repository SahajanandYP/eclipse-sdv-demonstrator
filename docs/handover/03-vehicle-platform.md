# 3. Vehicle platform

## 3.1 The image
The vehicle runs an **Eclipse Leda** image (Yocto kirkstone, machine `genericx86-64`, kernel 5.15) with our layer
`yocto/meta-sdv-kle`. It is delivered as a VMware disk (`sdv-image-all-*.wic.vmdk`) and as signed update bundles.
Version 3.2.0 is current.

| Item | Detail |
|---|---|
| Partitions | boot (UEFI, systemd-boot), `root_a` 1536 MiB, `root_b` 1536 MiB, `data` 6144 MiB (label `data`) |
| Boot | systemd-boot with two entries; each carries `rauc.slot=A` or `B` so RAUC knows the booted slot |
| Slot switching | RAUC with `bootloader=custom`. The backend script sets the EFI variable `LoaderEntryOneShot` so the next boot tries the new slot once; the health check then marks it good, or marks it bad and returns to the other slot |
| Update bundle | Signed with the project CA (`~/sdv-keys`, RSA 4096); compatible string `KLE-SDV-Leda-genericx86-64`; the **minimal** bundle (about 172 MB) is the one to send |
| Root login | Password required (hash set in the build); the public Leda example CA was replaced |
| CAN | Kernel modules for virtual CAN and the PEAK USB adapter; a udev rule configures any `can*` interface when it appears |
| Time | From the host (VMware); needed for TLS |

Version history: 3.0.0 first v3 image; 3.1.x boot-switch, download and cleanup fixes; **3.2.0** both slots 1.5 GiB so the
full bundle fits, EFI variables mounted by the switch script, resumable downloads, safe snapshot cleanup, duplicate-container
protection, health-check and diagnostics fixes, and the current default app manifests.

## 3.2 Configuration
| File | Purpose |
|---|---|
| `/etc/sdv/sdv.conf` | Defaults shipped in the image (`VEHICLE_ID=UNPROVISIONED`, CAN names, `OTA_MIN_SOC=30`) |
| `/data/etc/sdv/sdv.conf` | **Per-vehicle identity and credentials** (permissions 600): `VEHICLE_ID`, `HUB_HOST`, `MQTT_URL`, `MQTT_USER`, `MQTT_PASSWORD`, `HAWKBIT_URL`, `HAWKBIT_TENANT`, `HAWKBIT_TOKEN`, `SOVD_URL`; optional `BATTERY_SCALE`, `CAN_BITRATE` |
| `/etc/sdv/apps/*.json` | Default app manifests shipped in the image |
| `/data/etc/sdv/apps/*.json` | Manifests installed by updates; they override the defaults and survive OS updates |
| `/data/sdv/` | Update agent state, downloads, fault log, health result |

The `data` partition is shared by both slots, so identity, installed apps and state survive a slot switch.

## 3.3 Vehicle services (systemd)
| Service | Purpose | Key behaviour |
|---|---|---|
| `sdv-can-setup` | Creates `vcan0` and configures any real CAN interface | Real bus is **listen-only**, 500 kbit/s, automatic restart on bus errors |
| `sdv-apps` | Makes sure every app in the manifests exists and runs as a Kanto container | Waits up to 180 s for the container manager; removes duplicates; retries until all exist |
| `sdv-uplink` | The one connection to the hub | MQTT over WebSocket and TLS; persistent session; Last Will `offline`; queues up to 2000 messages while the link is down; forwards `meta`, `live`, `summary`, `event/#`, `ota/state`, `diag/res/#` up and `ota/cmd`, `diag/req`, `sim/cmd` down |
| `sdv-ota-agent` | Consent-based updates | Chapter 6 |
| `sdv-diag-agent` | Diagnostic answers and fault monitoring | Below and chapter 12 |
| `sdv-health-check` | Post-boot verdict | Chapter 6 |

### Diagnostics agent
Answers requests on `diag/req` with `diag/res/{id}`: `components` (OS version, container states, service states, installed
apps), `faults` (active and history), `can` (interface state and statistics), `system` (load, memory, storage, uptime, temperatures),
`ota` (RAUC slot status and agent state), `logs`, and `sovd` (a read-only pass-through to the OpenSOVD server).
It also **monitors** and raises or clears faults, persisted in `/data/sdv/faults.json`:

| Code | Meaning | Raised when | Severity |
|---|---|---|---|
| F-CAN-SILENT | No vehicle data | No CAN source, or no summary for more than 3 s | critical |
| F-CAN-BUSOFF | Bus error | Real CAN interface is bus-off or error-passive | warning |
| F-KUKSA-DOWN | Data broker unreachable | TCP connection to the broker fails | critical |
| F-APP-DOWN | An app is not running | A manifest app is not in state Running (checked every 10 s) | critical |
| F-BATT-LOW | Battery below 15 % | Only with a live CAN source | warning |
| F-HUB-OFFLINE | No connection to the hub | Defined, **never raised today** (a vehicle cannot report its own disconnection; the hub detects it from the Last Will) | – |

Faults are published as events on `event/fault` and kept in a list, so they survive a restart.

## 3.4 Containers and apps
Apps run as **Kanto** containers, created from OCI images that the vehicle pulls from the hub registry. An app is described
by a small manifest: name, version, image, container arguments, optional command, and whether the vehicle's non-secret settings
are passed as environment variables.

| App | Version | Purpose |
|---|---|---|
| `databroker` | 0.4.1 (Eclipse KUKSA) | Signal store, VSS |
| `can-feeder` | **1.0.3** | Reads CAN and Modbus via a profile, writes signals (chapter 4) |
| `vehicle-gateway` | **1.1.1** | Eclipse Velocitas app: signals to fleet messages; includes park brake |
| `cockpit` | 1.0.4 | Dashboard on the VM screen (framebuffer, tty1) and web view on port 8090; keyboard: Space opens the console, both Shift keys return |
| `opensovd` | **0.2.0** | Standard diagnostics server with real data (chapter 10) |
| `can-sim` | 1.0.1 | Simulated drive-by-wire vehicle on `vcan0`; **not installed** on the real vehicle |
| Platform examples | – | zenoh, self-update agent, HVAC and seat examples, GPS feeder, Node-RED: shipped with Leda, unused |

Safe container handling (learned from incidents): the manager lists containers before creating; creating retries three times;
duplicates are removed by id; the snapshot cleanup deletes a snapshot only when container management answers and no container
claims it.

## 3.5 Provisioning a vehicle
1. On the hub: `./scripts/add-vehicle.sh <ID>` creates the MQTT login (username equals the vehicle id), a hawkBit target with its
   own token and `vehicles/<ID>.sdv.conf`. Run it once per id.
2. Put the file on the vehicle as `/data/etc/sdv/sdv.conf` (a local-network copy that is then deleted; the file holds secrets).
3. Reboot. The vehicle connects, downloads its apps (the first run takes minutes on a hotspot) and appears in the hub.
4. Register its details in the fleet console; invite its owner.
A fresh copy of the image, never a clone of a configured vehicle, is used for each new vehicle.
