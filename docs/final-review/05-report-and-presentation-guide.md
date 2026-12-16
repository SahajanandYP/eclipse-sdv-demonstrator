# Guide: report and presentation for the final review

## Suggested report outline (about 25 to 35 pages)
1. Introduction and objectives (from `04-requirements.md`, section 1 to 3)
2. Background: Eclipse SDV projects and the role of each (`../handover/01`, `04-requirements.md` section 5)
3. Evolution of the architecture: first attempt, revision, v3 (`01-timeline.md`; explain why the first design was dropped)
4. Final architecture: vehicle, hub, clients, data path, networks (`../handover/02`, `03`, `04`, `05`)
5. Eclipse Leda customisation (`03-leda-changes.md`)
6. Use cases UC1 to UC7: design, implementation, evidence (`../handover/06` to `10`, `14`)
7. Safety and security (`../handover/11`)
8. Failure cases and resilience (`../handover/12`; conceptual, physical tests as future work)
9. Challenges and solutions (`02-issues-and-fixes.md`: choose 10 to 12 strongest)
10. Verification and results (`../handover/14`, numbers below)
11. Limitations and future work (`../handover/15`)
12. Conclusion; appendices: file map, glossary, version table

## Presentation outline (about 20 slides, 15 to 20 minutes)
Title; Problem and goal; Eclipse projects used; Architecture; Data path; Vehicle platform (Leda changes); Hub; UC1 and UC2 demo; UC3 diagnostics and the assistant; UC4 app update; UC5 consent OS update; UC6 rollback (show the real 30 Nov incident); UC7 remote deployment; Security; Failure model; Challenges and how they were solved (3 best stories); Results and numbers; Limits and roadmap; Thank you.
Best "story" slides: (a) the architecture reset in September, (b) U-Boot triple fault to systemd-boot with one-shot boot, (c) the 30 Nov real rollback, (d) wrong brake frame found by physical test, (e) AI safety net (offline vehicle called healthy).
Existing material to reuse: the 30-slide handover deck draft (`../handover/deck-draft/`, link below), `../ppt/` kit, and the diagrams in `sources/antigravity-reports/` (old v2, redraw for v3).

## Numbers you can quote
- 7 use cases verified; 8 Eclipse projects plus LMOS integrated; 3 not done.
- OS slots 1536 MiB each, data 6144 MiB; Leda patched in about 13 upstream files plus about 25 new files.
- Yocto build: 5902 tasks, 2750 recipes parsed, 0 errors (3.0.1 log).
- Live data: gateway live at up to 20 Hz, summary 1 Hz; uplink queue 2000 messages.
- Update rules: speed ≤0.2, battery ≥30 %, commands expire after 10 minutes, download stall limit 20 attempts.
- Assistant: qwen2.5:7b, about 22 tokens/s on the Jetson; 20 of 20 evaluation questions; OpenSOVD tests 23 checks.
- Chat history: three Antigravity conversations (719, 4016 and 345 steps), nine Claude Code sessions, 846 typed instructions between 25 Nov and 8 Dec.

## Gaps to fill before the review
- Screenshots and a short screen recording of: owner app, console, health report, OTA consent, rollback.
- Photos of the physical vehicle and the CAN/Modbus setup.
- A fresh end-to-end run on the final image (3.2.0) the day before.
- Deck: 15 of 30 handover slides are drafted; the remaining slides need writing and publishing.
- Decide whether to present the failure cases as "designed, tests pending" (honest) or run a few physical tests first (T1, T3c, T5c in `../handover/12-failure-cases.md`).
