# Eclipse SDV demonstrator: vehicle, hub and owner app

An end-to-end software-defined-vehicle demonstrator built on Eclipse projects, running on an
APM drive-by-wire skateboard (vehicle id `APM-DBW-01`) with an NVIDIA Jetson AGX Orin as the fleet hub.

| Use case | What it shows |
|---|---|
| UC1 | Live vehicle telemetry (CAN to standard signals via KUKSA) |
| UC2 | Fleet view, online and offline handling |
| UC3 | Remote diagnostics (OpenSOVD) and an AI health assistant (Eclipse LMOS) |
| UC4 | Application update (Kanto containers, consent in the owner app) |
| UC5 | OS update with consent (RAUC, A/B slots) |
| UC6 | Automatic rollback when the new slot is unhealthy |
| UC7 | Remote deployment orchestration (Eclipse Symphony) |

Eclipse projects used: Leda, Kanto, KUKSA, hawkBit, RAUC, Symphony, LMOS, OpenSOVD (see `docs/ECLIPSE-NEXT.md`).

## Where to start
- **Understand it:** `docs/handover/README.md` (15 chapters plus appendix).
- **Run it:** `docs/handover/13-operations-runbook.md`, then `hub/scripts/start-demo.sh`.
- **Build the vehicle image:** `docs/BUILD-IMAGE.md` and `yocto/`.
- **Project history, issues and fixes:** `docs/final-review/`.

## Layout
| Folder | Content |
|---|---|
| `hub/` | Docker Compose hub: Mosquitto, PostgreSQL, FastAPI, hawkBit, registry, Symphony, Caddy, fleet console, assistant |
| `vehicle/` | Vehicle services (uplink, can-feeder profiles, gateway, agents), apps, release manifests, OpenSOVD |
| `yocto/` | Leda layer changes (`meta-sdv-kle`) |
| `owner-app/` | Flutter owner mobile app source (build with `build_apk.sh`) |
| `legacy-desktop/` | Earlier scripts, Velocitas app and Yocto recipes from the first phase |
| `docs/` | Handover, contracts, runbooks, final-review dossier |

## Setup notes
- Copy `hub/.env.example` to `hub/.env` and generate real secrets. Never commit `.env`, vehicle `*.sdv.conf` files or signing keys.
- Hostnames in manifests (`*.example.net`) belong to the original deployment; replace them with your own domain.
  `docs/CLOUD-MIGRATION-GUIDE.md` describes running the hub on a cloud server.

## Safety
The platform is **read-only toward the vehicle** (listen-only CAN, no Modbus writes). The companion lock/unlock
is built but **off by default** (`LOCK_ENABLED`); it is only meant for Auto mode after a wheels-off test.
This is a research demonstrator, not a production or safety-certified system.

## Licence
Apache License 2.0 (see `LICENSE`). Third-party Eclipse components keep their own licences.

## Evidence and complete record

| What | Where |
|---|---|
| Changes made to the open-source projects while building them, and what happened | `docs/ai-agents/OPEN-SOURCE-CHANGES.md` |
| What the AI agents did, changed, and what happened | `docs/ai-agents/README.md`, full request log in `docs/ai-agents/laptop-claude-code-log.md` |
| Project timeline, every issue and fix, Leda changes, requirements | `docs/final-review/` |
| Technical handover (architecture, updates, security, failure cases) | `docs/handover/` |
| Owner app "My Vehicle" (current), fleet app | `owner-app/`, `fleet-app/` |
| Real CAN delay investigation (tools and raw capture) | `tools/can-delay-investigation/` |
| Final presentation, presenter guide, video script and shoot guide | `deliverables/` |
| Earlier versions, kept as history | `legacy/` |

Built files that are too large for git (OS update bundle, custom Docker images, app packages) are attached to the GitHub Release.

## About this public copy

This is an industry project. Network addresses, host names, user names and raw chat transcripts have been removed or replaced with placeholders
(`hub.example.com`, `192.0.2.x`). Set your own values before running it.
