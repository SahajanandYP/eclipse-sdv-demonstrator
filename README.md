# Eclipse Software-Defined Vehicle demonstrator

An end-to-end software-defined vehicle built from open-source (mostly Eclipse) projects, fed by a real drive-by-wire skateboard.
Signals from the vehicle reach an owner's phone over the internet, the vehicle can be diagnosed and updated remotely, updates need the owner's consent,
a bad update undoes itself, and an AI assistant explains the vehicle in plain words.

Industry project, contributed to by the KLE Technological University student team, 2026.

**Contents:** [The idea](#1-the-idea) · [Architecture](#2-architecture) · [Hardware](#3-hardware) · [Software stack](#4-software-stack) ·
[From CAN frame to phone](#5-from-can-frame-to-phone) · [Use cases](#6-use-cases) · [Updates and rollback](#7-updates-and-rollback) ·
[AI assistant](#8-ai-health-report-and-assistant) · [Safety and security](#9-safety-and-security) · [What we built](#10-what-we-built-and-what-we-reused) ·
[Problems we hit](#11-problems-we-hit-and-what-we-learnt) · [Results and limits](#12-results-limits-and-next-steps) ·
[Repository](#13-repository-layout) · [Running it](#14-running-it) · [AI agents](#15-use-of-ai-agents) · [References](#16-references) · [Licence](#17-licence)

---

## 1. The idea

In a conventional vehicle each function lives in its own control unit, with fixed firmware that changes only in a workshop.
In a **software-defined vehicle (SDV)** functions are software on shared computers: signals have standard names, applications run in containers,
and both applications and the operating system can be updated over the air.

The goal of this project was to find out whether the open-source SDV projects can deliver that as one working chain, with these rules:

1. **Internet only.** The vehicle, the fleet server and the phone may each be on a different network. No LAN dependency.
2. **The vehicle calls out.** Nothing is opened on the vehicle.
3. **The owner decides.** Nothing is installed or restarted without consent.
4. **Read-only toward the vehicle.** The platform listens to the vehicle bus and does not drive it.

**Why not just a Python script reading CAN?** A script serves one reader on one bench. It has no standard signal names, no access control,
no safe update path, no restart supervision and no way to run several applications on the same data. Those are what the SDV stack adds.

## 2. Architecture

```mermaid
flowchart LR
  subgraph V["Vehicle: Eclipse Leda (x86-64 VM)"]
    BUS["CAN 500 kbit/s<br/>+ Modbus TCP"] --> F["can-feeder"] --> K["KUKSA Databroker<br/>(VSS)"] --> G["Velocitas gateway"] --> M["local Mosquitto"] --> U["sdv-uplink"]
    OTA["OTA agent + RAUC"]
    DIAG["diagnostics agent<br/>+ OpenSOVD"]
  end
  subgraph H["Hub: NVIDIA Jetson AGX Orin"]
    C["Caddy"] --> API["SDV API"]
    C --> MQ["Mosquitto"]
    C --> HB["hawkBit"]
    API --- DB[("PostgreSQL")]
    SY["Symphony + bridge"] --> HB
    AI["LMOS agents + local model"] --- API
  end
  subgraph P["People"]
    O["Owner app<br/>(Android, web)"]
    FC["Fleet console and fleet app"]
  end
  U -- "MQTT over TLS (outbound)" --> C
  OTA -- "HTTPS polling" --> C
  API -- "REST + WebSocket" --> O
  API --> FC
```

The hub is published through **Tailscale Funnel** as one HTTPS address; a reverse proxy (Caddy) lets only the needed paths through.
Three kinds of traffic use it:

| Direction | Content | Path |
|---|---|---|
| Up | live data, events, diagnostic answers | vehicle → MQTT → hub API → WebSocket → app |
| Down | update offers, the owner's decisions, diagnostic requests | app or console → hub → hawkBit / MQTT → vehicle |
| Questions | health report and assistant | app → API (account checked) → read-only agent → app |

## 3. Hardware

| Part | Role |
|---|---|
| Drive-by-wire skateboard (vehicle id `APM-DBW-01`) | The vehicle: status frames on CAN at 500 kbit/s; steering angle from a controller on Modbus TCP |
| PEAK PCAN-USB | CAN adapter, **listen-only**, passed into the vehicle VM |
| Laptop with VMware | Hosts the vehicle computer (Eclipse Leda image, x86-64) |
| NVIDIA Jetson AGX Orin (ARM64) | Fleet hub, AI model, and the machine that builds the Yocto image |
| Android phone / any browser | Owner and fleet clients |

The Jetson is our hub and build host. It is **not** a documented Eclipse Leda target.

## 4. Software stack

| Layer | Components (version used) | Origin |
|---|---|---|
| Clients | Owner app "My Vehicle" 1.2.0 (Flutter, Android and web), fleet app, fleet console | ours |
| AI | Health report, assistant; Eclipse LMOS ARC 0.235.0; Ollama with `qwen2.5:7b` | ours + open source |
| Hub services | SDV API (FastAPI), Eclipse hawkBit 1.2.1, Eclipse Symphony 0.49.4 + our bridge, Eclipse Mosquitto, PostgreSQL 16, container registry | open source + ours |
| Connectivity | Tailscale Funnel, Caddy, MQTT over WebSocket/TLS, HTTPS, WebSocket | open source / service |
| Vehicle apps and agents | gateway (Eclipse Velocitas) 1.1.1, cockpit 1.0.4, OpenSOVD 0.2.0, uplink, OTA agent, diagnostics agent, health check | ours + Eclipse |
| Vehicle data | can-feeder 1.0.3, Eclipse KUKSA Databroker 0.4.1, COVESA VSS | ours + open source |
| OS and runtime | Eclipse Leda 3.2.0 (Yocto kirkstone, kernel 5.15), Eclipse Kanto, RAUC, systemd-boot | open source + our layer |

**Eclipse projects integrated:** Leda, Kanto, KUKSA, Velocitas, Mosquitto, hawkBit, Symphony, OpenSOVD, LMOS.
**Evaluated or planned only, not integrated:** S-CORE, Open Vehicle API, openDuT.

## 5. From CAN frame to phone

1. The vehicle sends CAN frames; the steering controller answers over Modbus TCP (read only).
2. **can-feeder** reads a JSON **vehicle profile** (frames, bits, scale, offset) and writes **COVESA VSS** signals. A new vehicle needs a profile, not new code.
3. **KUKSA Databroker** holds the current value of every signal.
4. The **Velocitas gateway** publishes changes (up to 20 per second) and a summary (once a second) to the local broker.
5. **sdv-uplink** keeps one outbound MQTT session; it queues up to 2000 messages while offline and leaves a Last Will so the hub knows when the vehicle is gone.
6. The **SDV API** keeps the latest state, stores history in PostgreSQL and pushes it to the apps over WebSocket.

| VSS signal | Source on this vehicle |
|---|---|
| `Vehicle.Speed` | CAN `0x12910109`, bytes 6-7 |
| `Vehicle.Powertrain.TractionBattery.StateOfCharge.Current` | CAN `0x12910109`, byte 5 |
| `Vehicle.Powertrain.Transmission.CurrentGear` | CAN `0x12910109`, byte 0 |
| `Vehicle.Chassis.SteeringWheel.Angle` | Modbus register 0, tenths of a degree |
| `Vehicle.Chassis.Brake.PedalPosition` | CAN `0x1826FF81`, byte 5 (released or applied only) |
| `Vehicle.Chassis.ParkingBrake.IsEngaged` | CAN `0x12910109`, byte 4 bit 2 (not yet checked against the physical brake) |

Throttle is not available on the real vehicle. Details: [`docs/handover/04-vehicle-data-path.md`](docs/handover/04-vehicle-data-path.md), [`docs/CAN-PROFILES.md`](docs/CAN-PROFILES.md).

## 6. Use cases

| # | Use case | What happens | Main projects | Status |
|---|---|---|---|---|
| UC1 | Live telemetry anywhere | Speed, battery, gear, steering and brake on a phone on another network | Leda, KUKSA, Velocitas, Mosquitto | Verified on the vehicle |
| UC2 | Fleet management | A vehicle appears, goes offline and returns by itself; versions and history | Mosquitto | Verified (one vehicle at a time) |
| UC3 | Remote diagnostics | Components, faults, CAN status, system health; standard SOVD access | Kanto, OpenSOVD | Verified; some SOVD items time out on the VM |
| UC4 | App update without restart | A new container replaces the old one while the vehicle runs | Symphony, hawkBit, Kanto | Verified |
| UC5 | OS update with consent | Background download, approval, install into the spare slot, restart on approval | Leda, RAUC, hawkBit | Verified |
| UC6 | Automatic rollback | A release that fails its health check is undone by the vehicle itself | RAUC, systemd-boot | Verified, including one unplanned rollback |
| UC7 | Remote deployment | The same image on another machine and network is managed from the hub | Leda, hawkBit | Verified |
| + | AI health report and assistant | Plain-language status and answers | LMOS | Verified on an evaluation set (20 of 20) |
| + | Companion lock/unlock | Brake applied or released from the app, only in the vehicle's Auto mode | — | Built, **off by default**, not yet tested on the vehicle |

Faults the vehicle raises: `F-CAN-SILENT`, `F-CAN-BUSOFF`, `F-KUKSA-DOWN`, `F-APP-DOWN`, `F-BATT-LOW`.

## 7. Updates and rollback

The disk has two system slots (A and B, 1536 MiB each) and a shared data partition (6144 MiB).

```mermaid
flowchart LR
  P["Publish signed bundle<br/>in hawkBit"] --> D["Vehicle downloads<br/>in the background"] --> O["Owner approves"] --> S{"Safe state?<br/>Neutral, standing,<br/>battery ≥ 30 %"}
  S -- no --> W["Wait"] --> S
  S -- yes --> I["RAUC writes<br/>the spare slot"] --> R["Owner restarts<br/>one-shot trial boot"] --> H{"Health check"}
  H -- pass --> G["New slot marked good"]
  H -- fail --> B["Old slot boots again<br/>reported as rolled back"]
```

Bundles are signed with the project's own certificate authority (the public Leda example key is not used). Downloads resume after a dropped link.
The health check requires the data broker, local messaging, every app and a live data path. More: [`docs/handover/06-ota-and-lifecycle.md`](docs/handover/06-ota-and-lifecycle.md).

## 8. AI health report and assistant

A local model (`qwen2.5:7b`) runs on the Jetson, so vehicle data does not leave the hub. Agents built with **Eclipse LMOS ARC** look up facts through
read-only tools using a short-lived ticket fixed to one vehicle. Fixed rules guard the result: the status is never better than the facts, and a fault that is only
in the history is shown as "Earlier". The model can be wrong and every answer says so. More: [`docs/handover/09-ai-assistant.md`](docs/handover/09-ai-assistant.md).

## 9. Safety and security

- The CAN interface is listen-only and there is no Modbus write code.
- The one exception to read-only use is the optional lock/unlock (brake only). It is off by default and must be tried with the wheels off the ground first.
- Per-vehicle credentials; owner accounts limited to their own vehicles on the server; staff accounts refused from the internet.
- Signed OS bundles, consent and safe-state rules, automatic rollback.
- **This is a research demonstrator, not a production or safety-certified system.** App images are not yet signed, and there is no secure boot or audit log.

## 10. What we built and what we reused

| Used as released | Configured or adapted | Written for this project |
|---|---|---|
| KUKSA, Mosquitto, hawkBit, PostgreSQL, Symphony, Kanto, RAUC | Eclipse Leda image (boot loader, partitions, signing, kernel options), Kanto recipes, hawkBit repackaged for ARM64 | can-feeder and profile engine, gateway app, uplink, OTA and diagnostics agents, hub API, Symphony bridge, OpenSOVD data server, fleet console, both apps, health report and assistant, `meta-sdv-kle` layer |

All changes made to the open-source projects, why they were needed and what happened: **[`docs/ai-agents/OPEN-SOURCE-CHANGES.md`](docs/ai-agents/OPEN-SOURCE-CHANGES.md)**.

## 11. Problems we hit and what we learnt

| Problem | Cause | Fix | Lesson |
|---|---|---|---|
| First design treated the Jetson as the vehicle | Wrong architecture | Restarted on official Eclipse projects: Jetson = hub, vehicle = own Linux | Settle the architecture before coding |
| VM crashed with a CPU triple fault | U-Boot as x86 boot loader | systemd-boot | Test the boot chain on the real target early |
| First new image had no root device | No boot entries written | Added slot A and B entries | Check the built image, not only the build log |
| OS update failed at 99 % | Slots too small | 1.5 GiB slots | Run an update end to end before a demo |
| Slot never switched | Boot variables not writable as used | One-shot boot backend | |
| Unplanned rollback | A leftover snapshot stopped the data broker | Safer clean-up | The rollback path works; clean-up must be conservative |
| Brake stuck at 49 %, steering constant | Wrong frame notes | Re-measured by physical action | Verify every signal against a real action |
| AI called an offline vehicle healthy | Model judgement | Rule-based safety net | AI explains, rules guard |

Full list: [`docs/final-review/02-issues-and-fixes.md`](docs/final-review/02-issues-and-fixes.md). Timeline: [`docs/final-review/01-timeline.md`](docs/final-review/01-timeline.md).

## 12. Results, limits and next steps

**Measured:** KUKSA to the vehicle's MQTT broker 6 to 65 ms; MQTT to the cockpit 26 to 54 ms; the Yocto build completed 5902 tasks with no errors.

**Not finished or not proven**
- On the real bus a gear change took **3.9 to 6.8 s** to reach KUKSA. The delay is before KUKSA; wiring, termination or listen-only acknowledgement are suspected, not proven ([tools and capture](tools/can-delay-investigation/)).
- Physical failure tests (cable pulls, power cuts) have a written plan but have not been run.
- One hub, no backups; a crashed app is not restarted while the system runs.
- Park brake unverified; accelerator frame unidentified.
- S-CORE, Open Vehicle API and openDuT not integrated.

**Next:** run the physical tests, find the CAN delay, sign app images, add backups, move the hub to a cloud host, roll out to more vehicles.

## 13. Repository layout

| Folder | Content |
|---|---|
| `vehicle/` | Vehicle services, apps, CAN profiles, release manifests, OpenSOVD server |
| `yocto/meta-sdv-kle/` | Our layer for the Eclipse Leda image |
| `hub/` | Docker Compose hub: API, Mosquitto, hawkBit, PostgreSQL, Caddy, Symphony bridge, fleet console, assistant |
| `owner-app/`, `fleet-app/` | Flutter apps |
| `docs/handover/` | 15-chapter technical documentation and appendix |
| `docs/final-review/` | Timeline, issues and fixes, Leda changes, requirements |
| `docs/ai-agents/` | What the AI agents did and changed |
| `tools/` | CAN delay investigation, work-log generator |
| `deliverables/` | Final presentation, presenter guide, video script and shoot guide |
| `legacy/` | Earlier versions, kept as history |

Short animations of the data flows are in [`docs/ppt/videos/`](docs/ppt/videos/). The built OS bundle, custom container images and app packages are not stored in git.

## 14. Running it

This copy contains placeholders (`hub.example.com`, `192.0.2.x`). Set your own values first, and never commit `.env`, vehicle `*.sdv.conf` files or signing keys.

1. **Hub:** copy `hub/.env.example` to `hub/.env`, generate secrets, then follow [`docs/handover/05-hub.md`](docs/handover/05-hub.md) and [`13-operations-runbook.md`](docs/handover/13-operations-runbook.md).
2. **Vehicle image:** [`docs/BUILD-IMAGE.md`](docs/BUILD-IMAGE.md) and [`docs/VEHICLE-1-SETUP.md`](docs/VEHICLE-1-SETUP.md). Create your own signing keys.
3. **Owner app:** in `owner-app/`, run `flutter build apk --release`, or `flutter build web` and then `python tool/web_serve.py --hub https://your-hub`.
4. **Cloud hosting instead of a Jetson:** [`docs/CLOUD-MIGRATION-GUIDE.md`](docs/CLOUD-MIGRATION-GUIDE.md).

Interfaces: [`docs/CONTRACT.md`](docs/CONTRACT.md), [`docs/OWNER-APP-API.md`](docs/OWNER-APP-API.md).

## 15. Use of AI agents

AI coding agents (Google Antigravity and Claude Code) did much of the implementation and documentation. The team set the goals, took the decisions, ran builds and tested on the hardware.
What the agents changed, what happened, and where they were wrong is recorded in [`docs/ai-agents/`](docs/ai-agents/README.md).

## 16. References

No academic paper was used as the design basis; the work rests on the projects, standards and documentation below.

**Eclipse Software Defined Vehicle**
1. Eclipse SDV Working Group. https://projects.eclipse.org/working-group/eclipse-software-defined-vehicle
2. Eclipse Leda (distribution build). https://github.com/eclipse-leda/leda-distro
3. Eclipse Kanto. https://github.com/eclipse-kanto/kanto
4. Eclipse KUKSA Databroker. https://github.com/eclipse-kuksa/kuksa-databroker
5. Eclipse Velocitas, Python vehicle app template. https://github.com/eclipse-velocitas/vehicle-app-python-template
6. Eclipse hawkBit. https://github.com/eclipse-hawkbit/hawkbit
7. Eclipse Symphony. https://github.com/eclipse-symphony/symphony
8. Eclipse OpenSOVD. https://github.com/eclipse-opensovd
9. Eclipse LMOS ARC. https://github.com/eclipse-lmos/arc
10. Eclipse Mosquitto. https://github.com/eclipse-mosquitto/mosquitto

**Standards and specifications**

11. COVESA Vehicle Signal Specification. https://covesa.github.io/vehicle_signal_specification/ (source: https://github.com/COVESA/vehicle_signal_specification)
12. MQTT Version 5.0, OASIS Standard, 2019. https://docs.oasis-open.org/mqtt/mqtt/v5.0/mqtt-v5.0.html
13. Modbus Organization, Modbus specifications. https://www.modbus.org/
14. UAPI.1 Boot Loader Specification. https://uapi-group.org/specifications/specs/boot_loader_specification/
15. ISO 11898, Road vehicles: Controller area network (CAN).
16. ISO 17978, Road vehicles: Service-oriented vehicle diagnostics (SOVD).

**Tools and documentation**

17. Yocto Project. https://docs.yoctoproject.org/
18. RAUC. https://rauc.readthedocs.io/en/latest/
19. Tailscale Funnel. https://tailscale.com/kb/1223/funnel
20. Caddy. https://caddyserver.com/docs/
21. FastAPI. https://fastapi.tiangolo.com/
22. PostgreSQL 16. https://www.postgresql.org/docs/16/
23. CNCF Distribution (container registry). https://distribution.github.io/distribution/
24. Flutter. https://docs.flutter.dev/
25. PEAK-System PCAN-USB. https://www.peak-system.com/PCAN-USB.199.0.html
26. python-can. https://python-can.readthedocs.io/en/stable/
27. LangChain4j. https://github.com/langchain4j/langchain4j
28. Ollama, Qwen2.5 model. https://ollama.com/library/qwen2.5

**Paper about a component used**

29. Qwen Team (An Yang et al.), *Qwen2.5 Technical Report*, arXiv:2412.15115, 2024. https://arxiv.org/abs/2412.15115

## 17. Licence

Code written during this project: Apache License 2.0 ([`LICENSE`](LICENSE)). Third-party projects keep their own licences, and built images include GPL-3.0 components; see [`NOTICE`](NOTICE).
This records our contribution and does not claim ownership of the open-source projects used.
