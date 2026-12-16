# Final review dossier: Eclipse SDV demonstrator (1 Sep to 8 Dec 2026)

Purpose: one place with everything needed to write the final-review **report** and **presentation**. It was assembled on 8 Dec 2026 from the Antigravity logs, the Claude Code session logs, the project documents and the Leda build changes. No secrets are included (tokens, passwords and e-mail addresses were redacted from every copied file).

## Read in this order
| File | What it gives you |
|---|---|
| `01-timeline.md` | The whole project in dated phases, from the first Antigravity chat to today |
| `02-issues-and-fixes.md` | Every difficulty, error and warning we know of: cause, fix, evidence, and how confident the entry is |
| `03-leda-changes.md` | Exactly what we changed in Eclipse Leda (kas, kernel, partitions, RAUC, boot, Kanto, recipes) and why |
| `04-requirements.md` | What was asked for, how it changed (scope decisions), and the final requirement status |
| `05-report-and-presentation-guide.md` | Suggested report outline, slide outline, numbers to quote, and what is still missing |
| `../handover/` | The 15-chapter technical documentation (architecture, OTA, security, failure cases). Use it for detail |
| `sources/` | The raw material, redacted (see the map below) |

## Source map (`sources/`)
| Folder | Content | Period |
|---|---|---|
| `antigravity-transcripts/1-...initial-jetson-first-attempt.txt` | Antigravity chat 1 (719 steps): first plan, VIRYA skateboard, Jetson as the platform, autorun service, mobile app ideas, cloud tunnel | 7 to 8 Sep |
| `antigravity-transcripts/2-...leda-build-and-demo.txt` | Antigravity chat 2 (4016 steps): architecture revision, Leda build on the Seagate loop disk, QEMU/VMware boot, Kanto/KUKSA/Velocitas, hawkBit, RAUC OTA, demo recordings | Sep to 28 Oct |
| `antigravity-transcripts/3-...continue-claude-code.txt` | Antigravity chat 3 (laptop side): continue from the Claude Code log, check hub, OTA, Symphony, gateway, build 3.2.0 | 1 Dec |
| `antigravity-reports/` | Reports and plans Antigravity wrote: master technical report with a 15-item bug register, architecture plan, component verification, network guide, session summaries, diagrams | Sep to Oct |
| `claude-code/user-requests-25nov-8dec.txt` | Every instruction you typed to Claude Code (846 messages), dated | 25 Nov to 8 Dec |
| `leda-changes/` | Patches, untracked recipes, `meta-sdv-kle` layer, `local.conf` | Nov |
| `platform-docs/` | Contract, scope, use cases, status reports, owner-app API, resume notes | Nov to Dec |
| `desktop-docs/` | Jetson discovery report (25 Nov, includes the full upstream-change diff), demo briefings, network guide, system report | Oct to Nov |
| `logs/` | Yocto build log for 3.0.1 and the app image build log | 26 Nov |

## Caveats
- The Antigravity transcripts come from its search index: they hold your messages and the assistant's replies as text, and most terminal output you pasted, but not all tool output or images. User screenshots are kept by Antigravity at `~/.gemini/antigravity/brain/<conversation id>/.user_uploaded/` (about 25 images; not copied, because they are large). They are good candidates for slides.
- Antigravity's chat 1 and 2 are the **old architecture**. Chat 1 treated the Jetson as the vehicle computer; the project later moved to Jetson = hub and Leda VM = vehicle. State this clearly in the report as an evolution, not a mistake.
- Between 28 Oct and 25 Nov there is no log on this machine. Anything in that window comes from file dates only (the Jetson discovery report of 25 Nov shows what existed).
- Entries marked **verified** were seen working; **per transcript** means the log says it was fixed but I did not re-test it; **open** means not resolved.
- `sources/desktop-docs/DEMO_*`, `ECLIPSE_SDV_*` and the Antigravity reports describe the **old v2 setup** (HTTP telemetry through temporary tunnels, ngrok/Cloudflare, Model 3 DBC). `platform-docs/USE-CASES-v3.md` says not to use them for the current system; use them only for history. **Use-case numbering (current):** UC1 live telemetry, UC2 fleet, UC3 remote diagnostics, UC4 app update, UC5 OS update with consent, UC6 automatic rollback, UC7 remote deployment.
- The Seagate drive was only read (project folders, no writes). Personal folders on it were not opened.
