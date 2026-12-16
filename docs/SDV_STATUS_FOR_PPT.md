# KLE industry project Eclipse SDV demonstrator - project status
Collected 30 Nov 2026 18:05 IST from vehicle APM-DBW-01 and the Jetson hub (no secrets included).

## 1. Architecture
- Vehicle: Eclipse Leda (Yocto kirkstone, x86-64) in VMware, A/B slots with RAUC and systemd-boot.
- Hub: NVIDIA Jetson AGX Orin, Docker Compose, public HTTPS through Tailscale Funnel.
- Clients: mobile app (Flutter), web dashboard, in-vehicle cockpit.
- Data flow: CAN (simulated) -> can-feeder -> KUKSA databroker (COVESA VSS) -> vehicle-gateway -> local Mosquitto -> uplink -> hub -> app/dashboard.

## 2. Eclipse projects used
| Project | Where | Role |
|---|---|---|
| Leda | vehicle | OS distribution |
| Kanto | vehicle | container management |
| KUKSA databroker 0.4.1 | vehicle | VSS signal broker |
| Velocitas | vehicle app | vehicle-gateway 1.1.0 |
| OpenSOVD | vehicle app | SOVD diagnostics gateway (mock data) |
| Mosquitto + Paho | vehicle and hub | MQTT |
| hawkBit 1.2.1 | hub | OTA campaigns with consent |
| Symphony 0.49.4 | hub | desired-state app deployment (bridge to hawkBit) |
| Not used | - | LMOS, openDuT |

## 3. Use cases
| UC | Description | Status |
|---|---|---|
| 1 | Live telemetry from anywhere | Working |
| 2 | Fleet management (presence, versions) | Working (one vehicle) |
| 3 | Remote diagnostics | Working |
| 4 | App update without reboot | Demonstrated (Velocitas gateway, cockpit via Symphony) |
| 5 | OS update with user consent | Download, consent, install, boot into slot B demonstrated; 3.1.4 then failed its health check, so no successful permanent update yet |
| 6 | Automatic rollback | Demonstrated on 30 Nov: databroker failed in 3.1.4, vehicle returned to 3.0.0 by itself |
| 7 | Deployment from another network | Public hub address works; not separately tested from a third network |
| - | Companion lock/unlock, AI emergency braking | Out of scope |

## 4. Current vehicle state (live)
- OS version: 3.0.0; booted slot: A
- Slots: rootfs.1 (B): inactive, bad; rootfs.0 (A): booted, good
- Update agent: rolled_back - New version failed its checks; back on 3.0.0
- Containers: databroker=Running, node-red-example=Running, seatservice-example=Running, opensovd=Running, can-feeder=Running, feedergps=Running, vehicle-gateway=Running, hvacservice-example=Running, sua=Running, zenoh=Running, can-sim=Running, cockpit=Running
- Services: sdv-uplink=active, sdv-ota-agent=active, sdv-diag-agent=active, sdv-can-setup=active, container-management=active, mosquitto=active
- Apps: can-feeder 1.0.0, can-sim 1.0.0, vehicle-gateway 1.1.0, cockpit 1.0.3, opensovd 0.1.1

### System
```json
{
 "load": [
  "0.60",
  "0.41",
  "0.18"
 ],
 "mem_total": "4012052 kB",
 "mem_available": "3460052 kB",
 "data_free_mb": 2081,
 "data_total_mb": 5863,
 "uptime_s": 186.11,
 "temps_c": []
}
```
### CAN
```json
{
 "source": {
  "source": "sim",
  "real_frames": 0,
  "sim_frames": 1778,
  "real_if": "can0",
  "real_present": false,
  "t": 1796042149397
 },
 "can0": {
  "present": false
 },
 "vcan0": {
  "ifindex": 4,
  "ifname": "vcan0",
  "flags": [
   "NOARP",
   "UP",
   "LOWER_UP"
  ],
  "mtu": 72,
  "qdisc": "noqueue",
  "operstate": "UNKNOWN",
  "linkmode": "DEFAULT",
  "group": "default",
  "txqlen": 1000,
  "link_type": "can",
  "promiscuity": 0,
  "min_mtu": 0,
  "max_mtu": 0,
  "linkinfo": {
   "info_kind": "vcan"
  },
  "num_tx_queues": 1,
  "num_rx_queues": 1,
  "gso_max_size": 65536,
  "gso_max_segs": 65535,
  "stats64": {
   "rx": {
    "bytes": 14560,
    "packets": 1820,
    "errors": 0,
    "dropped": 0,
    "over_errors": 0,
    "multicast": 0
   },
   "tx": {
    "bytes": 14560,
    "packets": 1820,
    "errors": 0,
    "dropped": 0,
    "carrier_errors": 0,
    "collisions": 0
   }
  }
 }
}
```
### Faults
```json
{
 "active": [],
 "history": [
  {
   "code": "F-CAN-SILENT",
   "severity": "critical",
   "state": "cleared",
   "text": "No vehicle CAN data for more than 2 s",
   "first_t": 1795683779248,
   "last_t": 1796041976951,
   "count": 5
  },
  {
   "code": "F-KUKSA-DOWN",
   "severity": "critical",
   "state": "cleared",
   "text": "KUKSA Databroker is not reachable",
   "first_t": 1795683779250,
   "last_t": 1796041974947,
   "count": 6
  },
  {
   "code": "F-APP-DOWN",
   "severity": "critical",
   "state": "cleared",
   "text": "One or more vehicle apps are not running",
   "first_t": 1795683801420,
   "last_t": 1796024571796,
   "count": 2
  }
 ]
}
```
### Latest telemetry summary
```json
{
 "vid": "APM-DBW-01",
 "t": 1796042152869,
 "speed": 0.0,
 "soc": 86.0,
 "gear": 0,
 "steer": 0,
 "can_source": "sim"
}
```

## 5. Hub services
| Service | Image | State |
|---|---|---|
| api | sdv-hub-api:3.0.0 | running |
| caddy | caddy:2 | running |
| hawkbit | sdv-hawkbit:1.2.1 | running |
| mosquitto | eclipse-mosquitto:2 | running |
| postgres | postgres:16-alpine | running |
| registry | registry:2 | running |
| symphony | ghcr.io/eclipse-symphony/symphony-api:0.49.4 | running |
| symphony-bridge | python:3.11-slim | running |

App images in the hub registry: sdv/opensovd: 0.1.1; sdv/sdv-can-feeder: 1.0.0; sdv/sdv-can-sim: 1.0.0; sdv/sdv-cockpit: 1.0.0, 1.0.1, 1.0.2, 1.0.3; sdv/sdv-vehicle-gateway: 1.0.0, 1.1.0
Release files: sdv-image-all-v3.0.0.vmdk, sdv-rauc-bundle-full-v3.0.0.raucb, sdv-rauc-bundle-full-v3.1.0.raucb, sdv-rauc-bundle-full-v3.1.1-broken.raucb, sdv-rauc-bundle-minimal-v3.1.2.raucb, sdv-rauc-bundle-minimal-v3.1.4.raucb

## 6. Update history (hawkBit)
| Action | Time | Release | Last status | Last message |
|---|---|---|---|---|
| 1 | 26-Nov 14:57 | vehicle-gateway:1.1.0 | canceled | Downloaded and verified; waiting for user consent |
| 2 | 26-Nov 16:10 | opensovd:0.1.1 | canceled |  |
| 3 | 26-Nov 16:10 | vehicle-gateway:1.1.0 | canceled |  |
| 4 | 26-Nov 16:10 | vehicle-gateway:1.1.0 | canceled |  |
| 5 | 26-Nov 16:11 | leda-os:3.1.0 | canceled |  |
| 6 | 26-Nov 16:11 | opensovd:0.1.1 | canceled |  |
| 7 | 26-Nov 16:11 | vehicle-gateway:1.1.0 | canceled |  |
| 8 | 26-Nov 16:11 | opensovd:0.1.1 | canceled |  |
| 9 | 26-Nov 16:12 | vehicle-gateway:1.1.0 | canceled |  |
| 10 | 26-Nov 16:12 | opensovd:0.1.1 | canceled |  |
| 11 | 26-Nov 16:12 | vehicle-gateway:1.1.0 | canceled |  |
| 12 | 26-Nov 16:13 | vehicle-gateway:1.1.0 | canceled |  |
| 13 | 26-Nov 16:13 | opensovd:0.1.1 | canceled |  |
| 14 | 26-Nov 16:13 | vehicle-gateway:1.1.0 | canceled |  |
| 15 | 26-Nov 16:14 | vehicle-gateway:1.1.0 | canceled |  |
| 16 | 26-Nov 16:14 | opensovd:0.1.1 | canceled |  |
| 17 | 26-Nov 16:14 | opensovd:0.1.1 | canceled |  |
| 18 | 26-Nov 16:15 | vehicle-gateway:1.1.0 | canceled |  |
| 19 | 26-Nov 16:15 | opensovd:0.1.1 | canceled |  |
| 20 | 26-Nov 16:15 | opensovd:0.1.1 | canceled |  |
| 21 | 26-Nov 16:16 | opensovd:0.1.1 | canceled |  |
| 22 | 26-Nov 16:16 | vehicle-gateway:1.1.0 | canceled |  |
| 23 | 26-Nov 16:16 | opensovd:0.1.1 | canceled |  |
| 24 | 26-Nov 16:17 | opensovd:0.1.1 | canceled |  |
| 25 | 26-Nov 16:17 | opensovd:0.1.1 | canceled |  |
| 26 | 26-Nov 16:18 | vehicle-gateway:1.1.0 | canceled |  |
| 27 | 26-Nov 16:18 | opensovd:0.1.1 | canceled |  |
| 28 | 26-Nov 16:18 | vehicle-gateway:1.1.0 | canceled |  |
| 29 | 26-Nov 16:18 | opensovd:0.1.1 | canceled |  |
| 30 | 26-Nov 16:19 | opensovd:0.1.1 | canceled |  |
| 31 | 26-Nov 16:19 | vehicle-gateway:1.1.0 | canceled |  |
| 32 | 26-Nov 16:19 | opensovd:0.1.1 | canceled |  |
| 33 | 26-Nov 16:20 | vehicle-gateway:1.1.0 | canceled |  |
| 34 | 26-Nov 16:20 | opensovd:0.1.1 | canceled |  |
| 35 | 26-Nov 16:20 | vehicle-gateway:1.1.0 | canceled |  |
| 36 | 26-Nov 16:20 | opensovd:0.1.1 | canceled |  |
| 37 | 26-Nov 16:21 | opensovd:0.1.1 | canceled |  |
| 38 | 26-Nov 16:21 | vehicle-gateway:1.1.0 | finished | Apps updated without restart |
| 39 | 26-Nov 17:24 | opensovd:0.1.1 | finished | Apps updated without restart |
| 40 | 30-Nov 11:39 | leda-os:3.1.0 | error | Download failed: HTTPSConnectionPool(host='hub.example.com', port=443): Read timed out. |
| 41 | 30-Nov 11:42 | leda-os:3.1.0 | error | rauc install failed: % Copying image to rootfs.1 failed.
 99% Updating slots failed.
100% Installing failed.
L |
| 42 | 30-Nov 12:44 | leda-os:3.1.2 | error | rauc install failed: ailed.
LastError: Installation error: Failed marking slot rootfs.1 bootable: failed to ac |
| 43 | 30-Nov 13:00 | cockpit:1.0.0 | finished | Apps updated without restart |
| 44 | 30-Nov 13:12 | cockpit:1.0.1 | finished | Apps updated without restart |
| 45 | 30-Nov 13:16 | cockpit:1.0.2 | finished | Apps updated without restart |
| 46 | 30-Nov 13:18 | cockpit:1.0.3 | finished | Apps updated without restart |
| 47 | 30-Nov 13:21 | leda-os:3.1.4 | error | Download failed: HTTPSConnectionPool(host='hub.example.com', port=443): Read timed out. |
| 48 | 30-Nov 13:27 | leda-os:3.1.4 | error | Download failed: checksum mismatch for sdv-rauc-bundle-minimal-v3.1.4.raucb |
| 49 | 30-Nov 13:33 | leda-os:3.1.4 | error | Download failed: HTTPSConnectionPool(host='hub.example.com', port=443): Read timed out. |
| 50 | 30-Nov 13:44 | leda-os:3.1.4 | error | Rolled back; running 3.0.0 |

## 7. Problems found and fixed
| Problem | Fix | Verified on vehicle |
|---|---|---|
| Image booted with root=None | own disk layout with A/B boot entries | yes |
| RAUC used old config | layer search order fixed | yes |
| Data partition not mounted | data.mount | yes |
| Windows line endings in slot script | converted | yes |
| App containers not created (-e flag) | --e | yes |
| hawkBit requests failed (duplicate admin user) | removed | yes |
| Hub API crash on restart | parse stored vehicle data | yes |
| Full bundle too large for slot B | use minimal bundles | yes |
| Boot slot not switching (EFI variables not mounted, bad write) | slot script fixed | yes |
| Download restarted from zero after drops | resumable download | yes, on the patched 3.0.0 agent |
| Cockpit blocked console switching | leave graphics mode before switching (1.0.3) | installed; keys not confirmed |
| Databroker not created after OS update (leftover snapshot) | cleanup only when no container exists | not yet written |

## 8. Known limits and next steps
- 3.1.5: safe snapshot cleanup, resumable download built into the image.
- Update downloads over a phone hotspot are slow (about 0.3 MB/s); production design: cloud/CDN storage.
- Vehicle data comes from a CAN simulator; OpenSOVD uses mock data.
- College Wi-Fi blocks Tailscale.
