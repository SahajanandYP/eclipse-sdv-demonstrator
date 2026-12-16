# 12. Failure cases (conceptual)

Purpose: to explain **what can go wrong, how the system notices, what it does by itself, what people see, and how it recovers**, and to be honest about what is not covered.
This chapter is conceptual. Each case says where its behaviour is **verified** (seen on the real system), **designed** (follows from the code but was not provoked), or **gap**
(not handled). Physical failure injection (pulling cables, killing power, scripted fault runs) is the next phase; section 12.10 describes the tests that phase should run.

## 12.1 How to read a case
Each case answers the same questions: **Trigger** (what happens), **Detection** (how the system knows), **Automatic response** (what it does without a person), **Seen by** (owner, operator, app, console),
**Recovery**, **Data and safety impact**, **Evidence** (how we know), **Gaps**.

## 12.2 The failure model
Faults are grouped by where they arise. A failure in one domain must not silently corrupt another.

| Domain | Examples | Principal protection |
|---|---|---|
| Vehicle signals | Bus silent, bus error, wrong decoding, steering controller unreachable, low battery | Freshness checks, source flag, listen-only access, validated profiles |
| Vehicle computer | App crash, data broker down, overload, disk full, power loss, wrong clock | Fault monitor, retry loops, state on a separate data partition, A/B slots |
| Vehicle link | Hotspot drops, DNS or captive portal, Tailscale down | Outbound reconnect, message queueing, resumable downloads, local operation |
| Hub | API, broker, database, hawkBit, registry or host failure | Docker restart policy, state rebuild, retained messages, bounded queues |
| Update pipeline | Corrupt or unsigned bundle, too large, install failure, bad release, competing updates | Verification, spare slot, health check, rollback, bridge rules, pre-flight warnings |
| People and process | Owner not in a safe state, operator error, duplicate vehicle id, shared credentials | Blocked reasons, warnings, scoping, ACLs |
| AI layer | Model down, wrong judgement, history read as current, misrouting | Fixed-rule fallback, safety net, labels, evaluation suite, read-only tools |

### Design rules that recur
| Rule | Where it shows |
|---|---|
| **Fail safe, not silent.** A missing answer is an error or "unknown", never an empty or healthy-looking value | OpenSOVD fault list, health report for an offline vehicle, `can_source = none` |
| **Read-only toward the vehicle.** Failures of our software cannot move the vehicle | Listen-only CAN, no Modbus write code; the only actuation is the opt-in Auto-mode lock in 12.9, done by the DBW stack |
| **The old version stays until the new one proves itself.** | A/B slots, app manifest restore, health check |
| **Retry with back-off, resume where possible.** | Uplink reconnect (1 to 30 s), feeder to data broker (2 s), downloads with Range requests, Modbus back-off |
| **Bound everything.** Queues, retries, time, text length | 2000 queued vehicle messages, 500-queue per client, 20 stalled download attempts, 120 s per AI answer |
| **State outlives the process.** | Identity, apps, faults and update state on `/data`; users and events in PostgreSQL; retained messages |
| **Tell the truth about age.** Every consumer can see how old data is | `age_ms`, summary timestamp, dimming in the app |

## 12.3 Severity classes used here
| Class | Meaning | Example |
|---|---|---|
| S1 Integrity or safety | Wrong behaviour of the vehicle or a wrong, trusted value | Remote actuation (only the opt-in lock in 12.9); wrongly decoded brake shown as real |
| S2 Loss of a function | A use case stops until recovery | Hub unreachable; update stuck |
| S3 Degraded | Function works with reduced quality | Steering stale; AI text replaced by basic text |
| S4 Cosmetic | Wrong wording or colour | An "Earlier:" prefix |

## 12.4 Detection mechanisms (catalogue)
| Mechanism | Detects | Where |
|---|---|---|
| Last Will `presence: offline` and retained `online` | Vehicle disconnects | Hub API, console, app |
| Data freshness (`age_ms`, summary time) and `can_source` | Stale or missing vehicle data | Gateway, diagnostics agent, app, health report |
| Fault monitor (every 2 s, apps and bus every 10 s) | CAN silent, bus error, data broker down, app down, low battery | Diagnostics agent |
| Container state listing | App not running | Diagnostics agent, `components`, health report |
| Health check after a slot switch | Broken new OS | `sdv-health-check` |
| Checksums and signatures | Corrupt or untrusted update files | Update agent, RAUC |
| Time limits and retries | Dead peers, slow answers | Everywhere (diagnostic request 5 s, Modbus 1 s, Ollama 120 s) |
| hawkBit feedback | Update outcomes per step | hawkBit, console history |
| Rate limits | Abuse, loops | Login, questions, invitations |
| Evaluation suites | Regressions in the AI | `hub/assistant/eval` |

## 12.5 The five scenarios of the scope

### Case 1: CAN silent (the vehicle bus stops delivering data)
| | |
|---|---|
| **Trigger** | Adapter unplugged, vehicle switched off, bus fault, wrong bitrate |
| **Detection** | The feeder sees no frame for 1.5 s and reports source `none`; the diagnostics agent raises **F-CAN-SILENT** (critical) when the source is none or no summary arrived for more than 3 s |
| **Automatic response** | Fault event raised; `can_source: none` in the summary and meta; battery fault suppressed (no live source); update installs blocked ("no vehicle CAN data"); the health check is **not** failed by this (the data path is alive; a switched-off vehicle must not cause a rollback) |
| **Seen by** | Owner app: readings hidden or dimmed, health banner "problem", plain text "no data from the vehicle controller" with what to check; operator: fault in the console; assistant explains it |
| **Recovery** | Automatic when frames return: the source flips back, the fault is cleared (a `cleared` event), updates unblock |
| **Impact** | Without the source check the data broker and gateway would keep reporting the **last** values as if current. S1 risk if a consumer ignores the source. The hub shows the source and age everywhere |
| **Evidence** | Verified on the real vehicle and with the simulator scenario `can_silent` (earlier sessions); the faults for this case appear in the vehicle's fault history |
| **Gaps** | Last values remain in the data broker until overwritten; consumers must check the source. Low-battery fault has no hysteresis (see Case 2) |

### Case 2: Low battery
| | |
|---|---|
| **Trigger** | State of charge falls below a threshold |
| **Detection** | **F-BATT-LOW** (warning) below 15 % with a live source; the update agent compares against `OTA_MIN_SOC` (30 %) |
| **Automatic response** | Fault event; an approved update **waits** ("battery below 30 %"), it does not fail; the health report shows the battery item; the assistant explains that updates install above 30 % |
| **Seen by** | Owner: battery item and advice to charge; operator: fault; update card shows the blocked reason |
| **Recovery** | Automatic when the level rises: the fault clears at 15 % or more, the update proceeds at 30 % when the other conditions hold |
| **Impact** | An update interrupted by an empty battery is the risk this rule avoids. Charging mid-install is not modelled |
| **Evidence** | Verified with the simulator scenario `low_battery`; the blocked reason text is exercised in the AI evaluation |
| **Gaps** | No hysteresis (a level hovering near 15 % could raise and clear repeatedly); the battery percentage's scaling (whole or half percent) depends on `BATTERY_SCALE` and has been checked against the vehicle's own indicator only informally |

### Case 3: Hub restart or loss of the hub path
Three different things look alike to the vehicle: a **service** restart (API, broker, database), a **host** restart (the Jetson), and a **path** failure (Tailscale Funnel, the hotspot).
| | |
|---|---|
| **Trigger** | `docker compose restart`, a Jetson reboot or power loss, Tailscale losing its control connection, the phone hotspot dropping |
| **Detection** | The vehicle's uplink sees the connection close and reconnects with back-off (1 to 30 s); the hub sees the vehicle go offline through the Last Will (or a keep-alive timeout) |
| **Automatic response, vehicle** | Local operation continues unchanged: the cockpit, the data broker, local diagnostics, the OpenSOVD server. The uplink queues up to 2000 messages (events and update state use QoS 1; live telemetry is QoS 0 and is dropped); update polling retries each cycle; an interrupted download resumes with a Range request; hub commands queued before the outage are delivered afterwards **unless older than 10 minutes**, which are ignored |
| **Automatic response, hub** | Docker restarts every container (`restart: unless-stopped`); PostgreSQL keeps users, events, history and registry; Mosquitto persists sessions and retained messages (`online`, summary, update state); after an API restart the active faults are rebuilt from the stored events and then **refreshed from the vehicle itself** when it reports online (the vehicle's list is authoritative, which also catches changes missed during the outage); WebSocket clients reconnect with back-off |
| **Seen by** | Owner and operator: vehicle "offline" for the duration, then online; stale warnings must not be shown as current (the health report separates current from earlier) |
| **Recovery** | Service restart: automatic within seconds. Host reboot: containers return by themselves; **manual** steps remain for the Funnel (`publish-funnel.sh` if it is off), the assistant (`run.sh`), the console, and Symphony's in-memory state (the console offers *Send again*). Path failure: restore the path (restart Tailscale, switch networks); the vehicle reconnects by itself and needs no action |
| **Impact** | No vehicle data is lost from the vehicle's point of view except dropped live samples; history has a gap; no update is half-applied because installs are local |
| **Evidence** | Verified: on 2 Dec at 14:10 the Jetson's Tailscale lost its control connection; the public address died, the vehicle showed offline, and after `systemctl restart tailscaled` it reconnected by itself within a minute. Earlier hotspot drops during downloads were absorbed by the resume logic |
| **Gaps** | The hub is a single point of failure (one Jetson, one hotspot, one Tailscale link). A database or disk loss has no backup routine. The Funnel, assistant and console do not start automatically after a reboot. Presence relies on the broker's Last Will and keep-alive timing, so detection of a silent drop can take tens of seconds |

### Case 4: Container (app) crash
| | |
|---|---|
| **Trigger** | An app exits, hangs, or is killed; the data broker restarts; a bad image |
| **Detection** | The diagnostics agent checks the container list about every 10 s and raises **F-APP-DOWN** (critical); the data broker is checked every 2 s (**F-KUKSA-DOWN**) |
| **Automatic response** | The feeder and gateway retry their data broker connection every 2 s, so they recover on their own when the broker returns (the feeder rewrites the full signal set every second); faults are raised as events; the health report and assistant describe it in plain words, naming the affected part |
| **Seen by** | Owner: "A vehicle app is not running" with advice to wait; operator: fault and container state in the registry panel |
| **Recovery** | The faults clear automatically when the container is Running again. **Restarting a crashed container is not guaranteed by our code**: `sdv-apps` starts missing or stopped containers at boot and when it runs again, and Kanto's own restart policy is not set by our manifests (gap) |
| **Impact** | Loss of the app's function only; the OS is unaffected. A crash during an update is covered by the app update's own check and restore |
| **Evidence** | Verified as faults raised and cleared whenever an app is replaced (every update raises and clears F-APP-DOWN briefly); the duplicate-container and leftover-snapshot incidents of 30 Nov were found and fixed through this path |
| **Gaps** | No supervisor restarts a crashed container at runtime; no crash-loop detection; the F-APP-DOWN text names no app in the event (the health report adds it); a short "apps down" during every app update is expected but looks like a fault |

### Case 5: Bad OTA (a faulty or hostile update)
The update pipeline has seven separate lines of defence; each failure stops at the earliest one that can catch it.

| Stage | Failure | Defence | Result |
|---|---|---|---|
| Publish | Wrong vehicle or version, a downgrade, a reinstall, a superseded release | Pre-flight warnings in the console; hawkBit soft assignment | Operator decides knowingly |
| Download | Link drop, timeout | Resumable download, progress, 20-attempt stall limit | Resumes; reports failure only if no progress |
| Download | Corrupt file | Checksum from hawkBit | File deleted; update `failed`; nothing changed |
| Verify | Unsigned, wrongly signed, wrong compatible string | `rauc info` against the project CA before the offer is shown | Update `failed`; nothing changed |
| Consent | Owner declines, ignores, or the vehicle is unsafe | `skip`/`later`; safe-state conditions; offers never install by themselves (except mandatory) | Nothing installs |
| Install | Slot too small, write error | RAUC writes only the **inactive** slot | `failed`; the running system is untouched |
| Activate | The new slot does not boot | One-shot boot entry; the next start uses the old slot | Old version runs |
| Prove | The new slot boots but is unhealthy | Health check (data broker, messaging, apps, data path) | **Automatic rollback** to the previous slot; reported to hawkBit as failure |
| App update | The new container does not run | Replacement checked after 15 s; old manifest restored | Old app runs |
| Competition | Two updates for one vehicle | hawkBit assignment cancels the older pending offer; the Symphony bridge never cancels an active one | One update at a time |

**Evidence:** verified, with real incidents: bundle too large for the old second slot (install failed at 99 %, system unharmed); slot marked bootable failed because EFI variables were not mounted (fixed); several downloads dropped or arrived corrupt (resume and checksum worked); on 30 Nov an update booted but the data broker failed to start, the health check caught it and the vehicle returned to the previous version by itself; the deliberately broken release demonstrated rollback on 2 Dec; the successful OS update (UC5) was verified on 2 Dec.
**Gaps:** the `/data` partition is shared by both slots, so a new version that **changes the format of data** could make a rollback unusable (rule: data formats must stay backward compatible for one version); if the *previous* slot is itself unhealthy there is no third copy (out-of-band reflash needed); an owner can postpone a mandatory update indefinitely with "later" (it then never installs on its own); no staged rollout across several vehicles yet.

## 12.6 Further cases by domain

### Vehicle signals and data quality
| Case | Detection and response | Status |
|---|---|---|
| **Wrong decoding** (observed: a frame believed to be the brake stayed at a constant 49 %; bytes believed to be steering never changed) | Not detectable by the platform itself. Defences: validated profiles, new versions marked `test` until checked against a physical action, the earlier version superseded; the false value was found by comparing with the real brake and removed in the next release | **Verified** (incident); process control, not automatic |
| **Steering controller (Modbus) unreachable** | The feeder keeps CAN data flowing, reports `modbus: down` in its local status, retries with back-off; steering simply stops updating (it is not set to zero) | Designed and tested against a fake device; **gap:** no fault code and no stale marking for steering, so its last value can look current |
| **Bus error (bus-off, error-passive)** | **F-BATT** aside, **F-CAN-BUSOFF** (warning) from the interface state; the adapter restarts the bus after 1 s | Designed |
| **Unknown signal path in a profile** | Optional signals are dropped with a warning; core ones unaffected; a broken profile stops the feeder (no data rather than wrong data) | Tested |
| **Stale values presented as live** | `can_source`, `age_ms`, F-CAN-SILENT; consumers dim stale data | Verified (see Case 1); depends on consumers |
| **Timestamps** | Latency metric lags by minutes; history uses the hub's receive time | Verified (fixed for history; metric hidden) |

### Vehicle computer
| Case | Detection and response | Status |
|---|---|---|
| **Overload or slow VM** (observed: diagnostic answers late; app installs taking ten minutes) | Requests time out (5 s at the hub); the hub reports "did not answer"; updates continue in the background; the health report falls back to what the hub knows | **Verified**; OpenSOVD fault and version items are affected (fix designed) |
| **Data partition full** | Update downloads are cleaned up; the storage figure appears in diagnostics and the health report (a warning below 25 % free, a problem below 10 %) | Designed; **gap:** no vehicle fault code for storage, so only the AI report and rules raise it |
| **Power loss during a download** | Partial file kept; resumed afterwards | Designed |
| **Power loss during an install** | Only the inactive slot is being written; the running slot is untouched; the boot flag is set only after a successful write | Designed; not tested by cutting power |
| **Power loss during the first boot of a new slot** | The one-shot entry is consumed; the next boot uses the old slot | Designed |
| **Wrong system time** | TLS to the hub fails; the vehicle stays offline | Gap (no independent time source) |
| **Duplicate or leftover containers** (observed) | The manager lists before creating, removes duplicates by id, and the snapshot cleanup deletes only unreferenced snapshots when the container manager answers | **Verified** (fixed) |
| **Two vehicles with the same id** (observed: an old VM and the vehicle VM) | They take over each other's session and flap; rule: one id, one running vehicle | Process control |

### Link
| Case | Detection and response | Status |
|---|---|---|
| **Hotspot drops or is slow** (observed many times) | Reconnect with back-off; QoS 1 for important messages; resumable downloads; live samples dropped | **Verified** |
| **Network blocks Tailscale** (the college Wi-Fi) | Hub unreachable from outside; vehicle offline; use another network | **Verified** |
| **Captive portal or no DNS** | Same as above; the vehicle needs an unrestricted internet path | Designed |
| **Stale commands after an outage** | Ignored after 10 minutes | Designed |

### Hub services
| Case | Detection and response | Status |
|---|---|---|
| **API crash or restart** | Docker restart; state rebuilt as in Case 3 | **Verified** (every upgrade) |
| **Mosquitto down** | Vehicles reconnect; sessions and retained messages persist; the API reconnects with back-off | Designed |
| **PostgreSQL down or disk full** | Telemetry batches are dropped (with a log line) while it is down, memory is protected; login and history fail | Designed; **gap:** no backup or restore procedure |
| **hawkBit down** | Vehicle polling fails and retries; an installed state is unaffected; a pending offer stays pending | Designed |
| **Registry down** | App pulls fail and retry; running apps are unaffected | Designed |
| **Symphony restart** | Desired state is lost (in memory); the console shows *Not in Symphony* and re-sends | **Verified** |
| **Jetson storage nearly full** (observed: 94 % used) | Manual clean-up; the model and builds need space | Process control; **gap:** no alert |

### AI layer
| Case | Detection and response | Status |
|---|---|---|
| **Model or assistant service down or slow** | The health report returns the fixed-rule text at once (`ai_state: unavailable`/`pending`); Ask returns 503/504 with a plain message | Tested |
| **AI misjudges** (observed: "offline" vehicle called healthy; storage ignored) | The safety net raises the status and adds missing items; evaluation cases cover them | **Verified** |
| **History read as a current fault** (observed on 2 Dec: "apps not running" shown after a finished update) | Current faults are separated from history in the data and the instructions; the merge downgrades past fault codes to "Earlier:" info | **Verified** (found, fixed, tested) |
| **Misrouting** (a legitimate question refused; small talk causing skipped lookups) | Router examples tightened; small talk handled by a separate agent; 20-question suite | **Verified** (found, fixed, tested) |
| **Invented instructions or other-vehicle data** | Fixed refusal for other vehicle ids; "never invent steps" rule; ticket-bound tools | Tested |
| **Crafted text in a fault message** | The agent is read-only and bound to one vehicle; it cannot act on instructions in data | Designed |

### People and process
| Case | Detection and response | Status |
|---|---|---|
| **Owner not in a safe state** | Update waits; the reason is shown ("shift to Neutral", "stop the vehicle", "charge the battery") | Verified |
| **Operator picks the wrong release** | Console warnings for reinstall, downgrade, superseded or test versions, offline vehicles, replaced pending updates | Designed |
| **Credentials leaked or shared** | Per-vehicle credentials are rotated by re-provisioning; owner accounts removed in the console end sessions at once | Designed |
| **Owner locked out / forgot password** | Invitation code or reset by an admin | Designed (email not set up) |

## 12.7 Residual risk register
| # | Gap | Class | Suggested remedy |
|---|---|---|---|
| 1 | Hub is a single point of failure (one Jetson, one hotspot, one Tailscale link) | S2 | Cloud hosting, redundant links, health alerts |
| 2 | No backup routine for PostgreSQL and the secrets files | S2 | Scheduled dumps plus offline copies |
| 3 | Crashed containers are not restarted at runtime | S3 | Restart policy in the manifests or a supervisor; crash-loop detection |
| 4 | Stale steering after a Modbus failure is not flagged | S3 | A fault code and a stale marker on the signal |
| 5 | No vehicle-side storage fault; no hysteresis on F-BATT-LOW | S3 | Add both |
| 6 | Shared `/data` between slots can defeat a rollback | S2 | Versioned data formats and a compatibility rule for one version back |
| 7 | Both slots unhealthy has no automatic recovery | S2 | Out-of-band recovery procedure; third copy |
| 8 | Mandatory update can be snoozed forever | S3 | Treat "later" on mandatory as invalid |
| 9 | Funnel, assistant, console and Symphony state not restored automatically after a reboot | S3 | Start at boot; persist Symphony state |
| 10 | Wrong decoding is found only by humans | S1 | A cross-check step in the profile release process; physical verification checklist |
| 11 | F-HUB-OFFLINE is defined but never raised; presence depends on keep-alive timing | S4 | Remove or derive from the hub's view |
| 12 | Typed AI answers have no safety net | S3 | Same checks as the report, or restrict answers to report items |

## 12.8 Failure behaviour as a table of "what the owner sees"
| Situation | Owner app | Health banner |
|---|---|---|
| Healthy | Live values | ok |
| CAN silent | Readings hidden | problem |
| Vehicle offline | Values dimmed, "offline" | offline |
| Update waiting | "Waiting: shift to Neutral" | ok or attention |
| Update rolled back | "Returned to the previous version" | attention or ok |
| App restarting during an update | Brief "apps not running" | problem, then ok |
| Hub path down | Cannot connect | n/a |
| AI down | Basic summary | unchanged |

## 12.9 Companion lock/unlock: a limited, opt-in exception (decided 10 Dec)
The platform is read-only toward the vehicle, with one deliberate, limited exception decided by the project team on 10 Dec for the review demo:
**companion lock/unlock while the vehicle's physical Auto Mode button is on.** Lock = the DBW stack applies the brake and stops its auto sequence.
Unlock = it releases the brake. **Unlock never makes the vehicle drive**; restarting the sequence is a local action.

How it is bounded:
| Question | Answer in this design |
|---|---|
| Who actuates | Only the vehicle's own DBW stack (`auto_sequence_node.py` on the Ubuntu host). The SDV platform never writes CAN or Modbus; it only passes a request |
| When it is possible | Only in Auto mode, with no e-stop, LLC stop or interlock; refused otherwise. In Manual mode the button is hidden and nothing can be actuated |
| Path | App -> hub `POST /vehicles/{vid}/lock` (owner-scoped) -> MQTT `sdv/fleet/{vid}/cmd/lock` -> vehicle uplink -> local broker `cmd/lock` -> DBW node |
| Off by default | Hub feature flag `LOCK_ENABLED` (default off): the endpoint answers 503 until switched on |
| Stale or replayed commands | Each command carries a timestamp; the uplink and the vehicle node ignore commands older than 10 s |
| Proof of state | The app shows Locked/Unlocked only from the vehicle's confirmation (`lock/state`), never from the button press |
| Abuse | Owner scoping, rate limit, every request logged as an event (who, when, what); the local broker needs authentication |
| Fail-safe | The DBW fail-safes stay unchanged: brake on at speed 0 and on stale drive commands, deadman, e-stop, manual/auto switch. The vehicle side must re-apply the brake on timeout, lost link, fault or Auto switched off |
| Testing | Wheels off the ground, physical e-stop in hand, two people; only then a flat closed area. The feature stays off until that test passes |

Still open (to settle with the vehicle's safety owner before any wider use): the auto-mode deadman is a software heartbeat sent by a script, not a person;
whether lock may act while the vehicle is moving; and a formal sign-off. AI emergency braking stays a vehicle-local feature (not via the hub).

## 12.10 Concept test plan for the physical phase
Each case becomes a repeatable experiment: stimulus, observation points, pass criteria. The simulator already provides some stimuli (`sim/cmd`: drive, idle, hard_brake, low_battery, can_silent).
openDuT (an Eclipse project for automated testing) is a candidate to drive these as scripted runs and collect the evidence.

| Test | Stimulus | Expect (pass criteria) |
|---|---|---|
| T1 CAN silent | Remove the data source (unplug the adapter, or `can_silent`) | F-CAN-SILENT within 3 s; source `none`; owner banner "problem"; installs blocked; clears within 5 s of return |
| T2 Low battery | Simulator `low_battery`, or lower the reported level | F-BATT-LOW below 15 %; update shows the 30 % reason; no failure state |
| T3a API restart | `docker compose restart api` | App reconnects within 15 s; no vehicle offline; active faults identical afterwards |
| T3b Broker restart | Restart Mosquitto | Vehicle reconnects within 30 s; retained state restored |
| T3c Path loss | Stop Tailscale for 5 minutes | Vehicle offline in the hub; local cockpit unaffected; reconnect without action; a download resumes |
| T3d Host reboot | Reboot the Jetson | Containers up; list of manual steps matches 12.5; no data loss in PostgreSQL |
| T4 Container crash | Stop or kill one app | F-APP-DOWN within 10 s; health report names it; recovery path as designed (gap 3 is measured here) |
| T4b Data broker crash | Stop the data broker | F-KUKSA-DOWN within 2 s; feeder and gateway reconnect without help |
| T5a Corrupt bundle | Alter a byte of a bundle | Checksum failure; update `failed`; nothing installed |
| T5b Unsigned bundle | A bundle signed by another key | `rauc info` rejects; update `failed` |
| T5c Broken release | Build with the fault flag | Health check fails; automatic rollback; hawkBit failure |
| T5d Interrupted download | Cut the link at 50 % | Resumes and completes; checksum correct |
| T5e Power cut during install | Remove power while writing the spare slot | Old system boots; the update can be retried |
| T6 Modbus loss | Disconnect the steering controller | CAN data unaffected; `modbus: down`; steering stops (gap 4 measured) |
| T7 AI down | Stop the assistant | Health report returns the fixed-rule text; Ask returns 503 |
| T8 Wrong decoding | Replace a profile with a wrong frame id | Values stay at defaults; the release process catches it before `recommended` |
Record for each run: start time, stimulus, the hub state at 1 s, 10 s and 60 s, the owner app view, the logs, and whether the pass criteria held; failures feed the residual risk register.

## 12.11 Incident log (what actually happened and what it taught)
| Date | Incident | Cause | Outcome | Lesson |
|---|---|---|---|---|
| 24 to 25 Nov | Image booted with no root device | Own disk layout without boot entries | Rebuilt with A/B entries | Build verification of boot entries |
| 25 to 26 Nov | Slot script failed; data not mounted; app containers not created | Windows line endings; mount unit; wrong container flag | Fixed in 3.0/3.1 | Check scripts inside the built image |
| 26 Nov | hawkBit returned errors; hub API crashed on restart | A duplicate admin user setting; stored JSON read as text | Fixed | Test restart paths |
| 30 Nov | Full OS bundle too big; boot slot not switching; downloads dropped; update stuck in "downloading" | Small slot; EFI variables not mounted and multi-write; no resume | Slots 1.5 GiB; switch script fixed; resumable downloads | Run an update end to end before a demo |
| 30 Nov | Update rolled back | A leftover snapshot stopped the data broker from starting | Automatic rollback worked; cleanup made safe | The rollback path works; cleanup must be conservative |
| 1 Dec | Duplicate feeder containers | Acting on an empty list while container management started | Wait and de-duplicate | Never act on a failed listing |
| 2 Dec | Wrong brake and steering values | Vehicle-side notes about frames were wrong | Mapping corrected, versions superseded | Verify every signal against a physical action |
| 2 Dec | Vehicle offline in the hub | Tailscale on the Jetson lost its control link (hotspot) | Restarted the service; vehicle reconnected itself | Hub path is a single point of failure |
| 2 Dec | Owner health screen showed "apps not running" | The AI read finished events as current | Separated history from current; merge net | The AI needs data labelled for what it is |
