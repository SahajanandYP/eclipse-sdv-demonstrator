# How AI agents were used, what they changed and what happened

This project was built by the KLE Tech student team with AI coding agents. The team set the goals, made the decisions, ran the builds and tested on the hardware. This page says what the agents did, including where they were wrong.

## Agents

| Agent | Where it ran | Period | Main work | Record |
|---|---|---|---|---|
| Google Antigravity | Jetson and laptop | 1 Sep to 1 Dec 2026 | First prototype, architecture revision, first Leda build and boot, early OTA, demo material; a final session to check the hub and OTA | `../final-review/sources/antigravity-transcripts/`, `antigravity-reports/` |
| Claude Code (Jetson) | Jetson | 25 Nov to Dec 2026 | v3 platform: hub, vehicle services, Yocto layer, updates and rollback, fleet console, AI assistant, OpenSOVD, handover documents | `../final-review/`, `../handover/` |
| Claude Code (laptop) | Windows laptop | 24 Nov to 16 Dec 2026 | Analysis of the material, architecture design, image checks, fleet and owner apps, delay investigation, decks, documents, video plan, this repository | `laptop-claude-code-log.md` |

The two Claude Code sessions passed work to each other with messages; those messages appear in the laptop log as "Jetson agent (message)".

For the changes inside the open-source projects, see [OPEN-SOURCE-CHANGES.md](OPEN-SOURCE-CHANGES.md).

## Major changes and what happened because of them

| Change | Made by | What happened |
|---|---|---|
| Jetson-first custom prototype | Antigravity, to the team's first brief | Worked partly on the skateboard; wrong CAN decoding, manual updates. Judged obsolete and rebuilt on official Eclipse projects |
| Leda built for x86-64, U-Boot replaced by systemd-boot | Antigravity and team | U-Boot caused a triple fault in the VM; with systemd-boot the image boots |
| v3 design: vehicle calls out over MQTT, hub on Docker, Tailscale Funnel | Claude Code with the team | Replaced temporary HTTP tunnels; works from any network that allows Tailscale |
| A/B slots enlarged, one-shot boot switch, resumable downloads | Claude Code (Jetson) | First OS updates failed (bundle too big, slot not switching); after the fixes updates and a real rollback on 30 Nov worked |
| Owner accounts with server-side scoping | Claude Code (Jetson) | The first owner access used a staff account and could see every vehicle; fixed |
| Brake and steering mapping corrected | Claude Code (Jetson) with physical tests | The vehicle-side frame notes were wrong; a physical test showed it. Steering now comes from Modbus |
| AI assistant on LMOS with a rule-based safety net | Claude Code (Jetson) | The first version greeted every question and once called an offline vehicle healthy; split into separate agents and added fixed rules |
| Owner app "My Vehicle" 1.0.0 to 1.2.0 | Claude Code (laptop) | Built to the hub's API; several mismatches with the real hub were found in review and fixed |
| Companion lock/unlock (app 1.2.0) | Both, after the team's decision on 10 Dec | Brake on/off only, only in the vehicle's Auto mode, hub feature off by default. Tested against a mock hub; a wheels-off test is required before use |
| Decks, presenter guide, video plan | Claude Code (laptop) | Final review done |

## Where an agent was wrong, or work was thrown away

- Laptop agent: claimed Antigravity's speed readings matched a simulator pattern. That was wrong, and it said so.
- Laptop agent: added a "driver" role to a local copy of the hub for the owner app, before the real hub design was known. It was superseded and never deployed.
- Laptop agent: its first owner app assumed hub behaviour that was not true (vehicle list, expired sign-in, lock state); corrected after review.
- Laptop agent: an early slide said a crashed app container is restarted while running. It is not; the slide was corrected.
- Jetson agent: see `../final-review/02-issues-and-fixes.md` for the full list of errors, causes and fixes.

## Still open at the end

Delay of several seconds on the real CAN bus (measured 1 Dec, cause not proven, see `../../tools/can-delay-investigation/`); physical failure tests not run; S-CORE, Open Vehicle API and openDuT not integrated; lock/unlock not tested on the vehicle.
