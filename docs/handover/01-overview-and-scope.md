# 1. Overview and scope

## 1.1 Purpose
The project demonstrates a **software-defined vehicle** (SDV) built from open-source Eclipse projects, on a real drive-by-wire
research vehicle. A vehicle computer runs a Linux platform with containerised applications; a fleet hub in the cloud
(here a Jetson on the internet through Tailscale Funnel) receives its data, runs diagnostics, and delivers software
updates that the vehicle's owner approves. KLE Technological University builds it with our industry partner, whose scope defined the
use cases and the shortlist of Eclipse projects.

The guiding ideas are:
1. **Everything over the internet.** The vehicle connects out to one hub address. Nothing depends on devices sharing a network.
2. **The owner decides.** No software is installed, and no OS is switched, without the owner's consent (unless an update is
   marked mandatory), and only when the vehicle is in a safe state.
3. **Updates are reversible.** An OS update is installed into the spare system partition and becomes permanent only after
   a health check; a failed check rolls the vehicle back by itself.
4. **Read-only toward the vehicle.** The platform listens to the vehicle bus; it never transmits on it. The AI assistant and the
   diagnostic server only read.
5. **Data in standard terms.** Vehicle signals are exposed in the COVESA Vehicle Signal Specification (VSS), so applications do
   not depend on one vehicle's CAN layout.

## 1.2 Scope decisions (made by the project team)
| Decision | Date | Effect |
|---|---|---|
| Everything in the industry scope **except** companion lock/unlock and AI emergency braking | 25 Nov | Lock/unlock was deliberately dropped. A later proposal to control the brake remotely was reviewed on 1 Dec and not built: it needs a safety concept for actuation first (see 12.9). |
| Use Eclipse Symphony, OpenSOVD, Open Vehicle API and LMOS | 1 Dec | LMOS runs on a local model on the hub; Open Vehicle API stays an evaluation. |
| Do not touch the Seagate drive | 1 Dec | The Yocto build disk and the vehicle image stay untouched; space is found on the Jetson. |
| Companion lock/unlock as a limited exception | 10 Dec | Only while the physical Auto Mode button is on; lock = brake on, unlock = brake off, never drives; off by default; see 12.9. |
| No physical failure-injection work yet | 2 Dec | Failure cases are documented conceptually (chapter 12); physical test rigs come later. |

## 1.3 Use cases and status
| # | Use case | What it shows | Status |
|---|---|---|---|
| UC1 | Live telemetry anywhere | Speed, battery, gear, steering, brake, park brake on a phone, from any network | **Verified** on the real vehicle, including steering over Modbus and the brake frame |
| UC2 | Fleet management | Fleet list with presence; registry of vehicle details; software inventory; owner accounts | **Verified**: operator console and hub API; a second vehicle is supported by design (provisioning script) |
| UC3 | Remote diagnostics | Components, versions, faults, CAN status, system health, logs; plain-language health report | **Verified**, including the AI health report and the standard OpenSOVD interface |
| UC4 | App update without restart | A new container version replaces the old one live | **Verified** many times (cockpit 1.0.0 to 1.0.4, can-feeder, gateway, OpenSOVD) |
| UC5 | OS update with consent | Background download, approval, install into the spare slot, restart on approval, new version | **Verified** by the team on 2 Dec |
| UC6 | Automatic rollback | A deliberately broken release fails its health check and the vehicle returns to the previous version | **Verified** by the team on 2 Dec; it also happened for real on 30 Nov (data broker failure) |
| UC7 | Remote deployment | The same image runs on another machine and network and is managed from the hub | **Verified** by the team on 2 Dec |

Also done: Symphony desired-state deployment tested end to end (2 Dec); owner app 1.1.0 built and in test.
Email delivery of invitation codes was built but is **not set up** and is not needed for the demonstration.

## 1.4 Eclipse projects and what each does here
| Project | Role in this system | Where it runs | Status |
|---|---|---|---|
| **Eclipse Leda** | The vehicle's Linux distribution (Yocto), container runtime, update client | Vehicle | In use; custom layer `meta-sdv-kle` |
| **Eclipse KUKSA (Databroker)** | Holds the current value of every vehicle signal in VSS terms | Vehicle container | In use (0.4.1) |
| **COVESA VSS** | The signal model (not an Eclipse project) | Everywhere | In use |
| **Eclipse Kanto** | Container management for the vehicle apps | Vehicle | In use |
| **Eclipse Mosquitto** | Messaging on the vehicle and on the hub | Vehicle and hub | In use |
| **Eclipse hawkBit** | Update server: campaigns, consent, status | Hub | In use (1.2.1, rebuilt for arm64) |
| **RAUC** (not Eclipse) | A/B system updates with signed bundles | Vehicle | In use, with a custom boot-switch backend |
| **Eclipse Velocitas** | Framework for vehicle apps; the telemetry gateway is a Velocitas app | Vehicle container | In use (gateway 1.1.x) |
| **Eclipse Symphony** | Desired-state orchestration: "this vehicle should run app X version Y" | Hub | In use (0.49.4, standalone); bridge to hawkBit |
| **Eclipse OpenSOVD** | Standard (ISO 17978) diagnostic interface | Vehicle container | In use with real data (0.2.0); built in Rust |
| **Eclipse LMOS (ARC)** | Agent framework for the AI health explainer and helper | Hub (host process) | In use with a local model |
| Eclipse Open Vehicle API | Vehicle-function abstraction | – | **Not done**: evaluation only |
| Eclipse S-CORE | In-vehicle middleware | – | **Not done**: evaluation only |
| Eclipse openDuT | Automated testing of the vehicle software | – | **Not done**: planned for the failure scenarios |
| Eclipse Zenoh, Self Update Agent, example services | Shipped with Leda | Vehicle | Present, not used by the platform |

## 1.5 What was built (summary)
| Area | Result |
|---|---|
| Vehicle OS image | Yocto image with our own signing keys, A/B boot, 1.5 GiB slots, data partition, PEAK USB CAN driver |
| Vehicle services | Uplink to the hub, update agent, diagnostics agent, health check, app manager, CAN setup |
| Vehicle apps | CAN/Modbus feeder with vehicle profiles, telemetry gateway, cockpit display, OpenSOVD server, simulator |
| Hub | Mosquitto, PostgreSQL, API, hawkBit, registry, Symphony and bridge, Caddy; public over Tailscale Funnel |
| Accounts | Owner accounts limited to their vehicle; staff accounts only on the hub itself; invitation codes |
| Operator console | Registry, software catalog, publishing, desired state, owners |
| Owner app | Flutter app "My Vehicle" with plain-language health and an assistant |
| AI | Local model on Ollama, four LMOS ARC agents, a rule-based safety net |
| Diagnostics standard | Rust OpenSOVD server with the vehicle's live data |

About 6 000 lines of platform code plus the Yocto layer, with automated tests for the CAN profile engine, the Modbus client,
the feeder, the gateway, the hub assistant interface, owner access rules, and the OpenSOVD server (chapter 14).
