# Owner app: how to talk to the hub

For the vehicle owner app (one owner, only their own vehicles). Contains no secrets.

**Requires the hub upgrade** with owner accounts (see HANDOVER.md). Owner accounts are invited from the fleet console,
page *Owners*. Never put a hub admin login in the app; the public address refuses it.

Base URL: `https://hub.example.com` (keep it configurable).
Send `Authorization: Bearer <token>` on every call except login. Tokens last 12 hours.
Errors are `{"detail": "..."}`. On 401 (or WebSocket close 4401) return to the login screen.

## Invitation and forgotten password (no sign-in needed)
Owners get an 8-character one-time code by email (shown as `ABCD-EFGH`, valid 48 hours, 5 tries).

| Call | Body | Reply |
|---|---|---|
| `POST /api/v1/auth/accept-invite` | `{email, code, password}` (password 8-72) | `{token, user: {email, role, vehicles}}`: signed in |
| `POST /api/v1/auth/forgot` | `{email}` | `{message}`: same answer whether or not the account exists |

400 = wrong or expired code, or bad password length (show `detail`). 429 = asked again within a minute.
503 = email not set up on the hub. Spaces, dashes and lower case in the code are accepted.

App screens needed: **I have a code** (email, code, new password twice) and **Forgot password** (email, then the same
code screen). After either, store the returned token.

## Sign in
| Call | Body | Reply |
|---|---|---|
| `POST /api/v1/auth/login` | `{email, password}` | `{token, user: {email, role: "owner", vehicles: [vid]}}` |
| `GET /api/v1/me` | | `{email, role, vehicles}` |
| `POST /api/v1/me/password` | `{current, new}` (8-72 characters) | `{token}` (replace the stored token) |

403 = a hub account was used. 429 = too many wrong attempts, wait a minute.
Do not hard-code a vehicle id: use `vehicles` from the reply (may be empty or more than one).

## Vehicle data
| Call | Reply |
|---|---|
| `GET /api/v1/vehicles` | list of the owner's vehicles |
| `GET /api/v1/vehicles/{vid}` | one vehicle, including `live` |
| `GET /api/v1/vehicles/{vid}/history?signal=Vehicle.Speed&minutes=10` | `{points: [[isoTime, value]]}` |
| `GET /api/v1/vehicles/{vid}/events?limit=50` | `[{ts, type, code, severity, state, text}]` |

Vehicle object: `vid, presence ("online"/"offline"/"unknown"), presence_t, age_ms, latency_ms, meta,
summary {t, speed, soc, gear, steer, can_source}, ota, faults [{code, severity, state, text, first_t, last_t, count}]`,
and `live` (signal name -> value).

Units: speed km/h; soc %; gear -1 reverse, 0 neutral, 1 forward; steer degrees. `can_source`: `pcan` (real vehicle),
`sim`, or `none` (no data: show it as such, not as zero). Use `age_ms` to show stale data.
Do not show `latency_ms` yet: it has read several minutes high and is not explained.

Live signals: `Vehicle.Speed`, `Vehicle.Powertrain.TractionBattery.StateOfCharge.Current`,
`Vehicle.Powertrain.Transmission.CurrentGear`, `Vehicle.Chassis.SteeringWheel.Angle`,
`Vehicle.OBD.ThrottlePosition`, `Vehicle.Chassis.Brake.PedalPosition` (throttle and brake are 0 on the real vehicle).

## Live WebSocket
`wss://<host>/ws?token=<token>`. After connecting send `{"op":"sub","vid":"<vid>"}`; `{"op":"ping","t":ms}` for keep-alive.

| `type` | Fields |
|---|---|
| `fleet` | `vehicles` (sent on connect and when the owner's vehicles change) |
| `snapshot` | `vid, vehicle` (with `live`) |
| `live` | `vid, s` (changed signals: merge them), `t` |
| `summary` | `vid, vehicle` |
| `presence` | `vid, presence` |
| `event` | `vid, event_type, event` |
| `ota` | `vid, ota` |
| `pong` | `t, echo` |

## Diagnostics
`GET /api/v1/vehicles/{vid}/diag/{resource}` with `components`, `faults`, `can`, `system` or `ota`
(`logs` and `sovd` are refused to owners). Reply `{ok, data}`. 409 = vehicle offline, 504 = no answer.
- `components`: `os_version, containers {name: state}, services {name: state}, apps {name: version}`
- `faults`: `active [], history []`
- `can`: `source`, `can0`, `vcan0`
- `system`: `load, mem_total, mem_available, data_free_mb, data_total_mb, uptime_s, temps_c`
- `ota`: `rauc {booted, slots}`, `agent`

## Updates (owner consent)
`ota`: `state, current {os, apps}, offer {action_id, name, modules [{type, name, version, size}], needs_restart,
mandatory}, progress (0-1), blocked_reason, message, snoozed_until`.
States: `idle, downloading, offered, waiting_conditions, installing, restart_required, verifying, success, failed,
rolled_back`.

`POST /api/v1/vehicles/{vid}/ota` with `{action, minutes?}`:
| State | Offer buttons |
|---|---|
| `offered`, `waiting_conditions` | `install_when_parked`, `install_now`, `later` (minutes), `skip` (hide if mandatory) |
| `restart_required` | `restart_now`, `restart_later` |

Show `blocked_reason` when present (installing needs Neutral, standstill, CAN data and enough battery).
A reply only means the request was sent; follow the `ota` messages for the result.

## Not available to the app
Publishing updates, other vehicles, the simulator, logs, and the registry details kept in the fleet console
(model, owner name and so on).


## Plain-language health and the assistant (needs the hub upgrade with the assistant)
Both are written by the AI assistant on the hub, always about the owner's own vehicle.

| Call | Reply |
|---|---|
| `GET /api/v1/vehicles/{vid}/health` | health report (below). Answers at once; call again every 5-10 s while `ai_state` is `pending` |
| `POST /api/v1/vehicles/{vid}/assistant` `{question}` (up to 500 characters) | `{answer, ai: true}`. Takes 3-10 s, the first one after a long pause about a minute: show a spinner, use a 150 s timeout |

Health report: `{status, headline, summary, items[], source, ai_state, generated_ms, technical}`
- `status`: `ok`, `attention`, `problem` or `offline`. Colour the banner with it.
- `headline`: one short sentence for the banner. `summary`: two or three plain sentences.
- `items[]`: `{title, text, level, action, codes[], source?}`, most important first. `level` is `ok`, `info`, `warn` or `bad`.
  `action` is what the owner can do (may be empty). `codes` are fault codes (show only under "Technical details").
- `source`: `ai` (written by the assistant, then checked) or `rules` (fixed text, used until the AI report is ready or when
  the assistant is down). `ai_state`: `ready`, `pending` or `unavailable`. Show "Writing summary..." while `pending`.
- `technical`: the raw numbers and names, for a "Technical details" screen.
Questions: 429 = asked too fast or the assistant is busy, 503 = assistant not available, 504 = too slow. Show the AI
answer with a small "AI-generated, may be wrong" note. The assistant only reads data: it cannot control the vehicle.
