# Requirements: what was asked, how it changed, where it stands

## 1. Original requirements (Sep, chat 1)
Source: your first brief and checklist (`sources/antigravity-transcripts/1-...`).
1. Reusable SDV platform ("develop once, configure per vehicle, deploy across vehicles"); ARM64 and x86-64.
2. Stack made of Eclipse projects (KUKSA, COVESA VSS, Velocitas, Kanto, Ankaios, Zenoh, OpenSOVD); vehicle-specific parts limited to profile, VSS mapping, DBC and adapter.
3. First-time VSS mapping by the operator; after that everything **auto-runs at boot**; Eclipse, industry partner and KLE Tech logos as a start-up screen, then a digital dashboard.
4. Online install on the vehicle; version updates when internet is present, with a notification the user can accept or postpone; no manual pulls.
5. Mobile app (Android and iOS, later app stores) that connects to **its own vehicle** over the internet, shows telemetry and diagnostics, lock/unlock (later dropped), update notification with "now / later".
6. The Jetson must not be disturbed by user-side problems; fleet hub keeps vehicle details only, not raw logs.
7. Everything on Git.

## 2. Revised requirements (Sep to Oct, chat 2)
- Use **official** Eclipse repos only; priority order: (1) KUKSA, Open Vehicle API, VSS; (2) S-CORE, Leda; (3) Velocitas; (4) Symphony, LMOS; (5) later OpenSOVD, openDuT.
- Jetson = central hub and build machine; vehicle = its own Linux, internet only, independent of the hub's network.
- Demo use cases: vehicle status and telemetry, companion lock/unlock, remote diagnostics; telemetry dashboard with speed, steering angle, battery, mode (F/N/R), indicators.
- Real-time dashboard on the vehicle itself, remote status on the Flutter app, OTA with consent, proof of OTA on video.

## 3. Final scope (25 Nov, industry partner v3)
| # | Use case | Final status |
|---|---|---|
| UC1 | Live telemetry anywhere | Verified (real vehicle signals, owner app) |
| UC2 | Fleet management | Verified |
| UC3 | Remote diagnostics | Verified (agent, plain-language report, OpenSOVD) |
| UC4 | App update without restart | Verified |
| UC5 | OS update with owner consent | Verified (2 Dec) |
| UC6 | Automatic rollback | Verified (real on 30 Nov; demonstrated 2 Dec) |
| UC7 | Remote deployment | Verified (2 Dec) |
Out of scope by decision: companion lock/unlock, AI emergency braking. Remote brake hold proposal reviewed, not built.

## 4. Non-functional requirements that emerged
Consent before install; install only in safe state (Neutral, speed ≤0.2, battery ≥30 %); signed OS bundles; automatic rollback; resumable downloads; per-owner data scoping; staff refused from the internet; read-only toward the vehicle; plain-language diagnostics; offline-tolerant vehicle (queueing, Last Will, persistent sessions); no secrets in documents.

## 5. Eclipse projects: planned vs delivered
| Project | Planned | Delivered |
|---|---|---|
| Leda, Kanto, KUKSA, VSS, Velocitas, Mosquitto, hawkBit | Yes | Yes |
| Symphony | Yes | Yes (0.49.4, bridge to hawkBit, tested 2 Dec) |
| OpenSOVD | Later | Yes (0.2.0, real data, read-only) |
| LMOS | Yes | Yes (ARC 0.235.0, local model, 4 agents) |
| Zenoh | Chat 1 and 2 | Router included in the v2 image; not part of the v3 data path |
| Ankaios | Chat 1 | Not used |
| S-CORE, Open Vehicle API, openDuT | Yes | Not done (evaluation items) |
