# 13. Operations runbook

Short procedures for running the demonstrator. No secrets appear here; credentials live in `hub/.env`, `hub/vehicles/*.sdv.conf` and `~/sdv-keys` (mode 600) and must never be copied into documents, chats or git.

## 13.1 Daily start (after the Jetson boots)
| Step | Action | Check |
|---|---|---|
| 1 | Connect the Jetson to a network that allows Tailscale (the college Wi-Fi blocks it; use the phone hotspot) | `tailscale status` shows connected |
| 2 | Hub containers come back by themselves (`restart: unless-stopped`) | `docker compose ps` in `hub/` shows all services Up |
| 3 | Re-enable the public path if it is off: `publish-funnel.sh` | Public address answers `/api` |
| 4 | Start the assistant: `hub/assistant/run.sh` (starts Ollama if needed) | Health report returns `ai_state: ready` after about a minute |
| 5 | Start the console if needed (loopback only) | Opens on the Jetson |
| 6 | Start the vehicle VM | Vehicle shows **online** in the console within a minute |
| 7 | If Symphony was restarted, use *Send again* in the console | Symphony page lists the target |

## 13.2 Common problems
| Symptom | Likely cause | Action |
|---|---|---|
| Vehicle offline but the VM has internet | Hub path down (Tailscale control link lost, Funnel off) | `systemctl restart tailscaled`, then re-run `publish-funnel.sh`; vehicle reconnects by itself |
| Nothing reachable from the phone | Network blocks Tailscale | Use the hotspot |
| Health report is plain text only | Assistant or Ollama not running or still loading | Run `hub/assistant/run.sh`; wait for the model to load |
| Update stays "waiting" | Install conditions not met | Read the blocked reason: Neutral, speed 0, battery 30 % or more, CAN data present |
| Update "failed" at download | Link dropped or checksum failed | Retry; downloads resume |
| Vehicle rolled back | New slot unhealthy | Read the fault events; fix the release; republish |
| Duplicate vehicle flapping online/offline | Two running vehicles with one id | Stop the old one |
| OpenSOVD faults or versions return an error | Slow VM answer, 3 s wait | Known gap; live signals still work |
| Jetson storage nearly full | Builds and the model | Clean build output; never use the Seagate drive |

## 13.3 Publishing an update
1. Build the release (`vehicle/releases/`, OS bundles on the Yocto build). Mark new signal mappings `test` until verified against a physical action.
2. Sign OS bundles with the project key (kept on the Jetson).
3. Create the software module and distribution in hawkBit through the console; read the pre-flight warnings (downgrade, reinstall, superseded, offline vehicle, pending offer replaced).
4. Assign to the vehicle (soft assignment). The owner consents on the app; install waits for safe conditions.
5. Watch the console history: `downloading`, `offered`, `installing`, `restart_required`, `verifying`, `success` (or `rolled_back`).

## 13.4 Adding a vehicle
Provision with the provisioning script: a vehicle id, broker credentials restricted to that id's topics, a separate hawkBit token. Copy the configuration over scp or USB, never plain HTTP; rotate that vehicle's credentials if it was ever copied over an open link. Then create or link an owner account by invitation code.

## 13.5 Owner accounts
Create in the console; the owner receives a one-time code (shown to the operator, since email is not set up), enters it in the app with a password of their choice. Removing the account ends its sessions at once.

## 13.6 Backups and housekeeping
| Item | Now | Needed |
|---|---|---|
| PostgreSQL (users, events, history) | None | Scheduled dump and offline copy |
| Secrets and signing keys | Only on the Jetson | Offline copies; keys on a hardware token |
| Release files | In `vehicle/releases/` | Keep every released version |
| Disk space | About 5 GB free; `Desktop/src` undecided | Free space before builds |

## 13.7 Never
Never type sudo or other passwords into tools or documents; never print or copy secrets; never write to the Seagate drive; never enable the companion lock outside the conditions in 12.9 (Auto mode only, feature flag on only after the wheels-off test), and never add any other remote actuation.
