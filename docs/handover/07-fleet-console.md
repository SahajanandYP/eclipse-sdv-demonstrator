# 7. Fleet console

## 7.1 What it is
A web application for the **operator**, run on the Jetson (`hub/fleet-console/server.py`, Python standard library, `http://127.0.0.1:8890`).
It joins four sources: the SDV API (live state, diagnostics), hawkBit (update history and publishing), the image registry (which versions exist)
and its own registry file (descriptive information). It never shows real-time driving values: the **registry holds what a vehicle is, not what it is doing**.

Start: `cd ~/sdv-platform/hub/fleet-console && python3 server.py`. A demonstration mode with sample data and no connection to anything:
`python3 server.py --demo --port 8891` (sign in with the demo account shown by the program).

## 7.2 Pages
| Page | Purpose |
|---|---|
| **Overview** | Counts (vehicles, on the recommended OS, apps up to date, pending updates); an animated update path (release store, hawkBit, owner consent, fleet); vehicle cards; recent updates |
| **Registry** | One row per vehicle: name, model, fleet, owner, hardware, interface specification, lifecycle (active, maintenance, retired), notes. A detail panel shows identity, reported OS and A/B slot, every container with its state, installed app versions and the vehicle's update history. *Sync from vehicle* refreshes the inventory |
| **Software** | Applications (title, description, Eclipse project, versions with status and notes, how many vehicles run each), OS releases (bundle, size, built date, fleet count), platform containers |
| **Updates** | Publish an **application** update or an **OS** update separately: choose the release, the vehicles, review the warnings, publish; follow each vehicle's rollout; approve for the owner, or withdraw |
| **Desired state** | Declare app versions with Symphony (chapter 6.6) |
| **Owners** | Invite owner accounts, assign vehicles, email a new code, remove |
| **History** | Every update offer with the vehicle's reports |

## 7.3 Security of the console
- Listens on `127.0.0.1` only; a request whose Host header is not local is refused (guards against DNS rebinding).
- Sign-in uses a hub **admin or engineer** account against the Jetson-only API port; owners cannot sign in. Sessions are kept in memory for 12 hours; after 8 failed sign-ins in a minute it waits.
- hawkBit credentials stay on the server; the browser never receives them. All dynamic text is escaped before it is shown, and a strict content-security policy is set.
- Publishing is serialised (one at a time) and runs `release.sh` with validated arguments (no shell expansion of user input).

## 7.4 Data kept by the console
`hub/fleet-console/data/registry.json` (mode 600): vehicle records, edited descriptions and notes of releases, the inventory last synced from each vehicle, and the declared desired state. The catalog seed is `catalog.json`; the seed fills in new entries and never overwrites edits.

## 7.5 Limits
One operator at a time is assumed (no per-user audit trail beyond the hub's `by` field on update decisions); sessions are lost when the console restarts; the web dashboard (`hub/scripts/web-dashboard.py`) is an older, simpler live view for one vehicle.
