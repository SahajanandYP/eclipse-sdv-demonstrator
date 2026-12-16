# SDV platform interface contract (v3)

Single source of truth for topic names, payloads and hub API. Vehicle services, hub and mobile app all follow this file.

All traffic goes over the public internet to one hub hostname (`HUB_HOST`, e.g. `sdv-hub.<tailnet>.example.net`,
published with Tailscale Funnel on port 443). Nothing depends on devices sharing a network.

| Path on `https://HUB_HOST` | Backend | Who uses it |
|---|---|---|
| `/mqtt` (WebSocket) | Mosquitto | Vehicles (one persistent session each) |
| `/DEFAULT/controller/...` | hawkBit DDI API | Vehicle OTA agent |
| `/api/...` | SDV API (FastAPI) | Mobile app, web |
| `/ws` | SDV API WebSocket | Mobile app, web |
| everything else | 404 | – |

hawkBit management UI/REST is **not** published; admins reach it over the private tailnet only.

## MQTT topics

`{vid}` = vehicle id, e.g. `APM-DBW-01`. A vehicle's MQTT username is its `{vid}`; the broker ACL lets it use only `sdv/fleet/{vid}/#`.

| Topic | Direction | QoS / retain | Payload |
|---|---|---|---|
| `sdv/fleet/{vid}/presence` | vehicle → hub | 1, retained | `"online"` / `"offline"` (offline is the Last Will) |
| `sdv/fleet/{vid}/meta` | vehicle → hub | 1, retained | `{vid, sw_version, os_slot, can_source, apps:{name:version}, t}` |
| `sdv/fleet/{vid}/live` | vehicle → hub | 0 | `{vid, seq, t:{can,pub}, s:{<VSS path>: value}}` changed signals only, ≤20 Hz |
| `sdv/fleet/{vid}/summary` | vehicle → hub | 0, retained | `{vid, t, speed, soc, gear, steer, fault_count, can_source}` 1 Hz |
| `sdv/fleet/{vid}/event/{type}` | vehicle → hub | 1 | `{vid, t, code, severity, state:"raised"|"cleared", text}` |
| `sdv/fleet/{vid}/ota/state` | vehicle → hub | 1, retained | see OTA state below |
| `sdv/fleet/{vid}/ota/cmd` | hub → vehicle | 1 | `{action, minutes?}` |
| `sdv/fleet/{vid}/diag/req` | hub → vehicle | 1 | `{id, resource, args?}` |
| `sdv/fleet/{vid}/diag/res/{id}` | vehicle → hub | 1 | `{id, ok, data|error}` |
| `sdv/fleet/{vid}/sim/cmd` | hub → vehicle | 1 | `{scenario: "drive"|"idle"|"hard_brake"|"low_battery"|"can_silent"}` |

VSS paths used: `Vehicle.Speed` (km/h), `Vehicle.Powertrain.TractionBattery.StateOfCharge.Current` (%),
`Vehicle.Powertrain.Transmission.CurrentGear` (0 park, 1 drive, -1 reverse),
`Vehicle.Chassis.SteeringWheel.Angle` (deg), `Vehicle.OBD.ThrottlePosition` (%), `Vehicle.Chassis.Brake.PedalPosition` (%).

### OTA state (`ota/state`)

```json
{ "vid": "APM-DBW-01", "t": 1764060631250,
  "state": "idle|downloading|offered|waiting_conditions|installing|restart_required|verifying|success|failed|rolled_back",
  "current": {"os": "3.0.0", "apps": {"vehicle-gateway": "1.0.0"}},
  "offer": {"action_id": "42", "name": "Platform 3.1",
            "modules": [{"type": "os", "name": "leda-os", "version": "3.1.0", "size": 176535473},
                        {"type": "app", "name": "vehicle-gateway", "version": "1.1.0"}],
            "needs_restart": true, "mandatory": false},
  "progress": 0.0, "snoozed_until": null, "blocked_reason": null, "message": "..." }
```

### OTA commands (`ota/cmd`)

| action | meaning |
|---|---|
| `install_now` | install as soon as safety conditions hold (Park, speed 0, SoC ≥ 30 %) |
| `install_when_parked` | same, but wait silently until parked |
| `later` | snooze; `minutes` (default 60) |
| `skip` | reject this offer (reported to hawkBit as closed / failure "skipped by user") |
| `restart_now` | activate the installed OS update and reboot |
| `restart_later` | keep running the current OS; ask again on next app open |

## Hub REST API (`/api/v1`)

All except `/auth/login` and `/healthz` need `Authorization: Bearer <JWT>`.

| Method + path | Purpose |
|---|---|
| `POST /api/v1/auth/login` `{email,password}` | → `{token, user:{email, role}}` |
| `GET /api/v1/vehicles` | fleet list with presence, summary, meta, ota state, active faults |
| `GET /api/v1/vehicles/{vid}` | one vehicle, including last live values |
| `GET /api/v1/vehicles/{vid}/history?signal=Vehicle.Speed&minutes=10` | time series |
| `GET /api/v1/vehicles/{vid}/events?limit=50` | recent events |
| `GET /api/v1/vehicles/{vid}/diag/{resource}` | live diagnostic query (components, faults, can, system, ota, logs) |
| `POST /api/v1/vehicles/{vid}/ota` `{action, minutes?}` | forwards an OTA decision |
| `POST /api/v1/vehicles/{vid}/sim` `{scenario}` | engineer role: change simulator scenario |
| `GET /api/v1/healthz` | hub health |

## Hub WebSocket (`/ws?token=<JWT>`)

Client → hub: `{"op":"sub","vid":"APM-DBW-01"}`, `{"op":"unsub","vid":...}`, `{"op":"ping"}`.

Hub → client (each has `type`):
`fleet` (full list on connect), `summary`, `presence`, `live` (only for subscribed vids), `event`, `ota`, `pong`.
