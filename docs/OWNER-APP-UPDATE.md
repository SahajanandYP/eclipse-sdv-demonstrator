# Owner app update (for the app session): what changed on the hub and the vehicle, and what the app must do

Full endpoint details are in `OWNER-APP-API.md` (copy: `scp user@192.0.2.3:~/sdv-platform/docs/OWNER-APP-API.md .`; the address is the
Jetson on the phone hotspot and can change). Hub address for the app stays `https://hub.example.com`.
Checked on the live hub on 2 Dec: `GET /vehicles/{vid}/health` answers; `/api/v1/mail` reports email not set up yet.

## 1. Health screen: plain language instead of names and numbers
Use `GET /api/v1/vehicles/{vid}/health` (written by an AI assistant on the hub, always about the owner's own vehicle).
- Show a status banner coloured by `status` (`ok` green, `attention` amber, `problem` red, `offline` grey) with `headline`, and `summary` below it.
- Then `items[]` in the order given (most important first): `title`, `text`, an icon by `level` (`ok`, `info`, `warn`, `bad`), and `action` ("what you can do") when not empty.
- Never show fault codes or raw names in the main view. `items[].codes` and the `technical` object go only on a "Technical details" screen (replace today's raw health screen with it).
- `ai_state`: `pending` means the AI summary is still being written and the text shown is the basic rule-based one. Show "Writing summary..." and call again every 5 s (stop after about 60 s), then refresh every 30-60 s or on pull-to-refresh. `ready` = AI text, `unavailable` = basic text only (assistant off).
- Show a small chip: "AI summary" when `source` is `ai`, "Basic summary" when `rules`.
- The first AI report after the model has been idle can take about a minute; never block the screen on it.

## 2. New "Ask" screen: questions in plain words
`POST /api/v1/vehicles/{vid}/assistant` with `{question}` (up to 500 characters) returns `{answer, ai: true}`.
- Spinner while waiting, timeout 150 s. Errors: 400 bad question, 429 "wait a moment" (also when the assistant is busy), 503 "assistant not available", 504 "took too long". Show the server's `detail` text.
- Label every answer "AI-generated, can be wrong". It only reads data and cannot control the vehicle; if a user asks it to, the answer says so.
- Keep the conversation on the phone only (the hub keeps no history). Suggested starter questions: "Is my vehicle okay?", "Why hasn't my update installed?", "What does this warning mean?".

## 3. Faults and diagnostics
Build the fault list from the health `items` with `level` warn or bad. Keep your own code-to-text table only as a fallback when the report is unavailable.

## 4. Vehicle data changed (vehicle now runs can-feeder 1.0.3 and gateway 1.1.1)
- **Steering is real now** (read from the vehicle's Modbus controller): `Vehicle.Chassis.SteeringWheel.Angle`, whole degrees, about +-30; also `summary.steer`. Show it on the real vehicle.
- **Brake**: `Vehicle.Chassis.Brake.PedalPosition` is now 0 or 100 on the real vehicle, meaning released or applied (the vehicle reports a state, not a progressive pedal). Show "Brake: Applied / Released" (50 or more = applied). Stop hiding the brake on the real bus. **Throttle stays hidden**: it is always 0 and not available.
- **Parking brake**: new `summary.park_brake` (true, false, or missing/null = unknown) and live signal `Vehicle.Chassis.ParkingBrake.IsEngaged`. Show "Parking brake: On / Off / -". Not yet checked against the real brake, so do not make it prominent.
- `GET .../history` works again (hub fix, 2 Dec 17:12): optional battery chart, `signal=Vehicle.Powertrain.TractionBattery.StateOfCharge.Current`, points are `[isoTime, value]`. Points older than that time have wrong timestamps.
- `latency_ms` is still unreliable: do not show it.

## 5. Sign-in: invitation codes instead of passwords set by the administrator
Owners now receive an 8-character one-time code by email (shown `ABCD-EFGH`, valid 48 hours, destroyed after 5 wrong tries) and choose their own password. Add:
- Screen "I have a code": email, code, new password twice (8-72 characters). `POST /api/v1/auth/accept-invite {email, code, password}` returns `{token, user}`: signed in. Spaces, dashes and lower case in the code are accepted. 400 = wrong or expired code.
- Screen "Forgot password": email, then the same code screen. `POST /api/v1/auth/forgot {email}` always returns `{message}` whatever the email (it never says whether the account exists). 429 = asked again within a minute, 503 = email not available.
- Email sending is **not set up on the hub yet**, so no invitation mails are going out. The owner account that already exists can still sign in with its password.

## 6. Unchanged
Login, `/me`, change password, vehicles, events, diag (`components`, `system`, `faults`, `ota`), update decisions, WebSocket.

## Testing
Needs the phone and the Jetson on the same working network (the college Wi-Fi blocks the hub; use the phone hotspot) and a real owner login. Check: health banner colours for an online and an offline vehicle, an AI answer, steering moving while the wheel turns, brake applied/released, and the plain error messages when the assistant is off.
