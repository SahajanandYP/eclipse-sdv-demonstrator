# KLE industry project Eclipse SDV demonstrator: handover documentation

Status: 2 December 2026. Vehicle id `APM-DBW-01` (an APM drive-by-wire skateboard). Hub: an NVIDIA Jetson AGX Orin.

This folder is the complete handover of what was built, how it works and why it was built that way. It is written
for an engineer who was not part of the project and has to operate, extend or evaluate it. Nothing in it contains a
password, token or key; where a secret is needed, the document says where it lives.

## Reading order
| # | Chapter | Read it to understand |
|---|---|---|
| 1 | [Overview and scope](01-overview-and-scope.md) | What the project is, which use cases and Eclipse projects it covers, and their status |
| 2 | [Architecture](02-architecture.md) | The system as a whole: parts, data paths, trust boundaries, networks |
| 3 | [Vehicle platform](03-vehicle-platform.md) | The vehicle operating system image, its services, apps and configuration |
| 4 | [Vehicle data path](04-vehicle-data-path.md) | How a CAN or Modbus value becomes a standard signal, and how to add another vehicle model |
| 5 | [Hub](05-hub.md) | The fleet hub: services, API, accounts, security model |
| 6 | [Updates and lifecycle](06-ota-and-lifecycle.md) | Consent-based OS and app updates, rollback, orchestration with Symphony |
| 7 | [Fleet console](07-fleet-console.md) | The operator's web console |
| 8 | [Owner app](08-owner-app.md) | The vehicle owner's mobile app and its hub interface |
| 9 | [AI assistant (Eclipse LMOS)](09-ai-assistant.md) | The AI health explainer and helper, and how it is kept safe |
| 10 | [OpenSOVD](10-opensovd.md) | The standard diagnostic interface with real vehicle data |
| 11 | [Security](11-security.md) | Controls in place, trust model, known gaps |
| 12 | [Failure cases](12-failure-cases.md) | The failure model: what can go wrong, how the system detects it and reacts, what remains open |
| 13 | [Operations runbook](13-operations-runbook.md) | Starting, stopping, backing up and troubleshooting |
| 14 | [Verification](14-verification.md) | What was tested, how, and what has not been tested |
| 15 | [Decisions, lessons, roadmap](15-decisions-and-roadmap.md) | Why things are the way they are, problems found, what comes next |
| A | [Appendix](appendix.md) | File map, versions, ports, glossary |

## Other documents in `docs/`
`CONTRACT.md` (interface contract, topics and payloads), `CAN-PROFILES.md` (writing a CAN profile),
`OWNER-APP-API.md` (owner app interface), `ECLIPSE-NEXT.md` (status of the second round of Eclipse projects),
`BUILD-IMAGE.md` (building the vehicle image), `VEHICLE-1-SETUP.md` (putting the image on a vehicle computer),
`HANDOVER.md` (the earlier run book). The chapters here supersede the status documents of 26 to 30 November.

## Conventions
- "Vehicle" is the Eclipse Leda virtual machine on the vehicle computer. "Hub" is the Jetson with its Docker services.
- "Owner" is a person who owns a vehicle and sees only that vehicle. "Staff" is a hub administrator or engineer.
- Times are local (IST). A "slot" is one of the two system partitions, A or B.
- Statements marked **verified** were observed on the real vehicle or hub; **designed** means the behaviour comes from
  the code or design but was not observed; **not done** means it does not exist yet.
