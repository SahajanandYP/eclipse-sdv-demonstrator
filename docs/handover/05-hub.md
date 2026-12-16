# 5. Hub

## 5.1 Services
All services run in Docker Compose (`hub/docker-compose.yml`) on the Jetson and restart automatically.

| Service | Image / source | Role | Network |
|---|---|---|---|
| `caddy` | caddy:2 | The only public entry point; routes four path groups, marks public requests | 127.0.0.1:8080 (published through Funnel) |
| `mosquitto` | eclipse-mosquitto:2 | Vehicle messaging; password file and per-vehicle ACL; persistent sessions, 1000 queued messages, 7-day session expiry | internal, WebSocket 9001 |
| `postgres` | postgres:16 | Users, owner assignments, invitations, vehicles, telemetry history (7 days), events; also hawkBit's database | internal |
| `api` | `hub/api` (FastAPI, Python 3.11) | The SDV API | internal; 127.0.0.1:8003 for staff |
| `hawkbit` | Eclipse hawkBit 1.2.1, rebuilt for arm64 | Update server | internal; management on 127.0.0.1:8081 |
| `registry` | registry:2 | Container images for vehicle apps | internal; push on 127.0.0.1:5000, read-only through Caddy |
| `symphony` | Eclipse Symphony 0.49.4 (standalone) | Desired-state orchestration | 127.0.0.1:8082 |
| `symphony-bridge` | `hub/symphony/bridge.py` | Turns Symphony instances into hawkBit offers | internal |

Host processes (not containers): the **fleet console** (127.0.0.1:8890), the optional web dashboard (127.0.0.1:8888), **Ollama** and the
**assistant service** (chapter 9). Public address: `https://hub.example.com` through Tailscale Funnel to Caddy; hawkBit's
management interface is reachable on the private tailnet only (port 8443).

## 5.2 Interface
The full contract is `docs/CONTRACT.md`; the owner subset is `docs/OWNER-APP-API.md`.
| Group | Endpoints |
|---|---|
| Accounts | `POST /auth/login`, `/auth/accept-invite`, `/auth/forgot`, `GET /me`, `POST /me/password` |
| Staff | `GET/POST /users`, `PUT/DELETE /users/{email}` (owners), `POST /invites`, `GET /mail` |
| Vehicle data | `GET /vehicles`, `/vehicles/{id}`, `/history`, `/events` |
| Diagnostics | `GET /vehicles/{id}/diag/{resource}` |
| Updates | `POST /vehicles/{id}/ota` (the owner's decision) |
| AI | `GET /vehicles/{id}/health`, `POST /vehicles/{id}/assistant` |
| Live | WebSocket `/ws`: `fleet`, `snapshot`, `live`, `summary`, `presence`, `event`, `ota`, `pong` |
| Internal | `/internal/assistant/{tool}` (ticket required, never reachable from the internet) |

Errors are always `{"detail": "text"}` (a missing field returns FastAPI's list form).

## 5.3 Accounts and access
| Role | Who | Where it works | What it sees |
|---|---|---|---|
| `owner` | A vehicle owner | The internet and the Jetson | Only the vehicles assigned to the account: data, history, events, faults, `components`/`system`/`faults`/`can`/`ota` diagnostics, health report, assistant; may decide updates |
| `viewer`, `engineer`, `admin` | Hub staff | **Only on the Jetson** (port 8003). Refused from the internet | The whole fleet. Engineers may read logs and drive the simulator; admins manage users. Viewers cannot decide updates |

How it is enforced:
- Caddy sets `X-SDV-Via: public` on public requests, replacing any client value; the API refuses staff on that path and does not publish `/internal`.
- Every request re-reads the account; tokens carry a fingerprint of the password hash, so a password change or removal ends the session at once. Tokens last 12 hours.
- An owner who asks for another owner's vehicle gets the same answer as for an unknown vehicle.
- The WebSocket filters every message by the account's vehicles and re-checks the account every 15 s (assignments and removals apply to open connections).
- Passwords are bcrypt; 8 to 72 characters; at most 8 failed logins a minute per email.

### Invitation codes
An admin enters an owner's email and vehicles in the console. The hub creates the account with an unknown password and emails a one-time
8-character code (valid 48 hours, destroyed after 5 wrong tries, stored only as a keyed hash). The owner sets their own password in the app.
"Forgot password" works the same way, with the same answer whether or not the account exists and a limit of one request a minute.
Email (SMTP, always TLS) is optional and **not configured**; owner accounts can still be created with a password through the API.

## 5.4 Live data
The API subscribes to `sdv/fleet/+/#`, keeps each vehicle's latest state in memory, writes telemetry in batches to PostgreSQL (kept 7 days),
stores events, and broadcasts to connected clients through bounded queues, so a slow phone never blocks the hub (live data may be dropped;
events and update state are not). After a restart the registry and the active faults are rebuilt from the database, presence comes back from the
retained messages, and the vehicle's own fault list is requested again (chapter 12).

## 5.5 Data stores
| Store | Content | Backup need |
|---|---|---|
| PostgreSQL volume | Users, assignments, vehicles, events, telemetry (7 days), hawkBit data | **Yes** |
| hawkBit artifacts volume | Uploaded update bundles and manifests | Rebuildable from `~/sdv-releases` |
| Registry volume | App images | Rebuildable from the build scripts |
| `hub/.env` | Hub secrets (admin account, JWT secret, passwords) | **Yes, offline** |
| `hub/vehicles/*.sdv.conf` | Vehicle credentials | **Yes, offline** |
| `~/sdv-keys` | Update signing keys | **Yes, offline** (also see chapter 11) |
| `hub/fleet-console/data/registry.json` | Registry details, catalog edits, desired state | **Yes** |

## 5.6 Configuration and scripts
`hub/scripts/`: `init-hub.sh` (first-time setup), `hawkbit-setup.sh`, `add-vehicle.sh`, `release.sh` (publish OS or app updates),
`publish-funnel.sh`, `symphony-setup.sh` (superseded by the console page), `setup-email.sh`, `ollama-model.sh`, `web-dashboard.py`.
Settings come from `hub/.env` (names only here: `HUB_HOST`, `HUB_MQTT_*`, `POSTGRES_PASSWORD`, `JWT_SECRET`, `ADMIN_EMAIL`, `ADMIN_PASSWORD`,
`HAWKBIT_*`, optional `SMTP_*`, `ASSISTANT_URL`).
