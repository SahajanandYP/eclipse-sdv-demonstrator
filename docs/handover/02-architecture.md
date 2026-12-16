# 2. Architecture

## 2.1 The system in one picture
```
 VEHICLE (APM-DBW-01)                                   INTERNET                 HUB (Jetson, Docker)
┌──────────────────────────────────────────┐                                  ┌────────────────────────────────┐
│ Drive-by-wire controller ── CAN 500 kbit │                                  │ Caddy (one entry point)        │
│ Steering controller ─────── Modbus TCP   │                                  │   /mqtt  -> Mosquitto          │
│            │                              │                                  │   /DEFAULT/controller -> hawkBit│
│  PEAK PCAN-USB (listen only)             │                                  │   /api, /ws -> SDV API         │
│            │ passed into the VM           │                                  │   /v2 (GET only) -> registry   │
│ ┌──────────▼───────────────────────────┐ │   Tailscale Funnel (HTTPS)       │ Mosquitto  PostgreSQL          │
│ │ Eclipse Leda VM (Yocto, A/B slots)    │ │  ◄──────────────────────────────►│ SDV API (FastAPI)              │
│ │  can-feeder ─► KUKSA Databroker (VSS) │ │   vehicle connects OUT only      │ hawkBit  registry:2            │
│ │  vehicle-gateway ─► local Mosquitto   │ │                                  │ Symphony + bridge              │
│ │  cockpit (display)  opensovd (SOVD)   │ │                                  │ Fleet console (host process)   │
│ │  sdv-uplink  sdv-ota-agent            │ │                                  │ Ollama + LMOS ARC agents       │
│ │  sdv-diag-agent  sdv-health-check     │ │                                  │   (host processes)             │
│ └───────────────────────────────────────┘ │                                  └───────────────▲────────────────┘
└──────────────────────────────────────────┘                                                  │ HTTPS
                                                                          Owner app / web   ◄──┘ (owner login)
                                                                          Fleet console (localhost, staff login)
```

## 2.2 Parts and responsibilities
| Part | Responsibility | Chapter |
|---|---|---|
| Vehicle OS image (Leda + `meta-sdv-kle`) | Boots, runs the services and containers, holds two system slots and a data partition | 3 |
| Feeder, Databroker, gateway | Turn bus values into standard signals and fleet messages | 4 |
| Uplink | The single outbound connection to the hub (MQTT over WebSocket, TLS) | 3 |
| Update agent, RAUC, health check | Consent-based installs and automatic rollback | 6 |
| Diagnostics agent | Answers diagnostic requests, raises and clears faults | 3, 12 |
| Hub API | Accounts, live data fan-out, history, diagnostics requests, update decisions, health report, assistant | 5 |
| hawkBit, registry | Distribution of OS bundles and app manifests/images | 6 |
| Symphony and bridge | Desired-state deployment of apps | 6 |
| Fleet console | Operator's view and control | 7 |
| Owner app | The owner's view | 8 |
| AI assistant | Plain-language health and answers | 9 |
| OpenSOVD server | Standard diagnostics over HTTP on the vehicle | 10 |

## 2.3 Data paths
### Telemetry (vehicle to phone)
CAN or Modbus -> **can-feeder** (reads the profile, decodes) -> **KUKSA Databroker** (VSS) -> **vehicle-gateway** (changed
signals up to 20 Hz, a full keyframe every second, a 1 Hz summary) -> local Mosquitto -> **sdv-uplink** -> hub Mosquitto ->
**SDV API** (keeps the latest state, stores history in PostgreSQL, fans out over WebSocket) -> **app**. The cockpit display
reads the same local messages and needs no internet.

### Diagnostics (hub to vehicle and back)
App or console -> API `GET /vehicles/{id}/diag/{resource}` -> MQTT `diag/req` -> **diagnostics agent** on the vehicle ->
MQTT `diag/res/{id}` -> API -> caller. Resources: components, faults, can, system, ota, logs, sovd (a pass-through to OpenSOVD).

### Updates (hub to vehicle)
Operator publishes in the console -> `release.sh` uploads to **hawkBit** and assigns a soft update to the vehicle -> the
vehicle's **update agent** polls hawkBit over HTTPS, downloads in the background, verifies it, publishes an *offer* on
`ota/state` -> the owner decides (`ota/cmd`) -> install when conditions hold -> report back to hawkBit and `ota/state`.

### AI and the owner's questions
App -> API (login and vehicle checked) -> one-request **ticket** for that vehicle -> assistant service -> agent calls
read-only tool routes on the API with that ticket -> local model writes the answer -> API checks it -> app.

## 2.4 Networks and exposure
| Path | Protocol | Who | Exposure |
|---|---|---|---|
| `https://hub.example.com/mqtt` | MQTT over WebSocket, TLS | Vehicle | Public (Tailscale Funnel), credentials per vehicle |
| `/DEFAULT/controller/...` | hawkBit device API | Vehicle | Public, per-vehicle token; management API is **not** exposed |
| `/api/...`, `/ws` | REST and WebSocket | Owner app | Public; owner accounts only |
| `/v2/...` | Container registry, read only | Vehicle | Public, GET and HEAD only (image list is currently visible: see chapter 11) |
| 127.0.0.1:8003 | SDV API, staff | Console, dashboard | Jetson only |
| 127.0.0.1:8081 | hawkBit management | Operator scripts | Jetson only (and tailnet 8443) |
| 127.0.0.1:5000 / :8082 | Registry push / Symphony | Operator | Jetson only |
| 127.0.0.1:8890 | Fleet console | Operator | Jetson only |
| 172.18.0.1:8087 | AI assistant service | Hub API container | Hub Docker network only |
| 127.0.0.1:11434 | Ollama (local model) | Assistant service | Jetson only |
| 127.0.0.1:7690 (in the VM) | OpenSOVD | Diagnostics agent | VM only |

The college Wi-Fi blocks Tailscale; the hub, vehicle and phone must use a network that allows it (a phone hotspot works).

## 2.5 Trust boundaries
1. **Internet to hub:** only four path groups reach the hub through Caddy; everything else returns 404.
2. **Hub staff to hub owners:** staff accounts are refused from the internet (Caddy marks public requests with `X-SDV-Via: public`).
3. **Owner to owner:** every API call re-reads the account and its assigned vehicles from the database.
4. **Hub to vehicle:** the vehicle accepts only what arrives on its own MQTT topics and from hawkBit with its own token. Update bundles are verified against the project's signing key.
5. **AI to data:** the agent reaches data only through ticket-checked, read-only routes; it cannot choose the vehicle.
6. **Vehicle to vehicle bus:** listen-only. Nothing the platform runs can transmit on the CAN bus or write to the Modbus controller.

## 2.6 Key design decisions
| Decision | Reason | Alternative not taken |
|---|---|---|
| Vehicle connects out over MQTT/WebSocket | Works behind any NAT and hotspot; one connection to protect | Inbound connections to the vehicle |
| Update consent on the vehicle, hawkBit "soft" assignments | The owner, not the server, decides when to install | Forced updates |
| A/B slots with a custom boot-switch | Safe trial boot and automatic rollback | In-place updates |
| Signals in VSS through a profile-driven feeder | A new vehicle model needs a file, not code | Code per vehicle |
| Owner accounts scoped in the API, not in the app | The server enforces who sees what | Trusting the app |
| AI explains, rules guard | A small local model can misjudge; fixed rules keep status honest | AI alone, or rules alone |
| Standard library plus small services where possible | Few dependencies on a constrained, offline-ish system | Large frameworks |

## 2.7 Single points of failure (today)
The hub is one Jetson on one phone hotspot behind one Tailscale link; the vehicle is one VM on one computer. Both are
acceptable for a demonstrator and are the first things to harden for production (chapter 15). Failure behaviour is in chapter 12.
