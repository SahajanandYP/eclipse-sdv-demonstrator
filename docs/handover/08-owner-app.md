# 8. Owner app

## 8.1 What it is
"My Vehicle" is a Flutter app (Android; a web version runs from the same source) for a **vehicle owner**. It was built by the app team on the laptop
from the interface documents in this repository; the hub is its only back end. The app is version **1.1.0+4**. It signs in with an owner account,
so an owner sees only their own vehicle(s). Earlier prototypes signed in with the hub admin account and showed the whole fleet; that design was
replaced because fleet access is an operator function.

## 8.2 Screens
| Screen | Content | Hub interface |
|---|---|---|
| Sign in | Email and password; **I have a code** (invitation); **Forgot password** | `/auth/login`, `/auth/accept-invite`, `/auth/forgot` |
| Vehicle | Live speed, battery, gear, steering, brake (applied or released), parking brake, data source, data age; real data only; throttle hidden (not available); a "simulated" notice when the source is the simulator; stale data dimmed after 5 s or when offline | WebSocket `/ws`, `GET /vehicles/{id}` |
| Health | Status banner (ok, attention, problem, offline), plain headline and summary, items with an icon by level and "what you can do"; a chip says whether the text is AI-written or basic; raw names and numbers only under *Technical details* | `GET /vehicles/{id}/health` |
| Ask | A chat with the assistant; answers labelled "AI-generated, can be wrong"; the conversation stays on the phone | `POST /vehicles/{id}/assistant` |
| Updates | The offer, progress, why it is waiting, and the owner's choices: install when parked, later, skip (not for mandatory), restart now or later | `ota/state` via WebSocket, `POST /vehicles/{id}/ota` |
| Account | Change password | `POST /me/password` |

Behaviour worth knowing: reconnects automatically with backoff and checks `/me` after a failed connection (a rejected WebSocket handshake gives HTTP 403, not close code 4401);
a password change signs the old socket out and the app reconnects with the new token; the health screen polls every 5 s while the AI text is being written (up to about 65 s) and then every 45 s.

## 8.3 Interface summary
The binding documents are `docs/OWNER-APP-API.md` and `docs/OWNER-APP-UPDATE.md`. Key points:
- Base URL `https://hub.example.com` (editable on the sign-in screen). Bearer token on every call except login; 12-hour tokens.
- Vehicle object: `vid`, `presence`, `age_ms`, `meta`, `summary {speed, soc, gear, steer, park_brake, can_source}`, `ota`, `faults`, `live` (VSS path to value).
- Health report: `status`, `headline`, `summary`, `items[] {title, text, level, action, codes}`, `source` (`ai` or `rules`), `ai_state` (`ready`, `pending`, `unavailable`), `generated_ms`, `technical`.
- Errors are `{"detail": text}`; status codes used: 400, 401, 403 (staff account on the public path), 404 (vehicle not available to the account), 409, 422, 429, 503, 504.

## 8.4 Status
The app team first tested it against a simulation of the documented interface; the project team reported the app complete on 2 Dec; the history chart is not built; the debug signing key is used for the demo build (a release key is needed before wider distribution).
