# Owner app: companion lock/unlock and Auto/Manual badge (planned interface, 10 Dec 2026)

Status: **interface agreed for the app; hub side not built yet.** The feature is OFF by default on the hub (feature flag) and only works
while the vehicle's physical Auto Mode button is on. Build the app so it hides the section when the fields are missing or the call answers 503.

Meaning (demo use case, Auto Mode only):
- **Lock** = the vehicle applies the brake and stops its auto sequence.
- **Unlock** = the vehicle releases the brake. It does **not** drive by itself. Restarting the sequence is a local action on the vehicle.

## New fields on the vehicle object (`GET /api/v1/vehicles/{vid}` and WebSocket `snapshot`/`summary`)
| Field | Type | Meaning |
|---|---|---|
| `dbw` | object or null | `{mode: "auto"|"manual", seq_running: bool, estop: bool, llc_stop: bool, interlock: bool, brake_applied: bool, t: ms}` (null if the vehicle never sent it) |
| `lock` | object or null | `{locked: bool, ok: bool, reason: string or null, t: ms}`: the state the **vehicle confirmed** |
| `lock_available` | bool | Hub decides: feature on AND vehicle online AND `dbw.mode == "auto"` AND `dbw` fresh (< 5 s) AND no e-stop, LLC stop or interlock |

## New WebSocket messages
| `type` | Fields |
|---|---|
| `dbw` | `vid, dbw` |
| `lock` | `vid, lock` |

## New call
`POST /api/v1/vehicles/{vid}/lock` with `{"locked": true}` or `{"locked": false}`.
A reply only means the request was sent: `{"sent": true}`. Follow the `lock` messages for the result.
Errors (`{"detail": "..."}`): 403 not your vehicle, 409 not allowed now (offline, not in Auto, moving, e-stop/interlock/LLC stop: show `detail`),
429 wait a few seconds, 503 feature switched off on the hub.

## App behaviour
1. Vehicle screen: an **AUTO / MANUAL** badge from `dbw.mode` (hide it if `dbw` is null).
2. Show the **Lock / Unlock** section only when `dbw.mode == "auto"`. The button is enabled only when `lock_available` is true.
3. Always ask for confirmation: "Apply the brake?" / "Release the brake? The vehicle will not move by itself."
4. After tapping, show "Waiting for vehicle..." until a `lock` message arrives with the requested state, or for at most 10 s, then
   "No confirmation from the vehicle".
5. Show Locked/Unlocked **only** from `lock.locked` (the vehicle's confirmation), never from the button press. If `lock.ok` is false show `lock.reason`.
6. Show a brake indicator from `dbw.brake_applied`.
7. Never offer drive, speed or sequence controls.
