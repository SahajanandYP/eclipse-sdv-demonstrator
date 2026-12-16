# Project timeline (1 Sep to 8 Dec 2026)

## Phase 0: Set-up (1 Sep)
Antigravity installed on the Jetson on 1 Sep. The Jetson (AGX Orin, Ubuntu, arm64) is the development machine. A GitHub repository was created for the work.

## Phase 1: First attempt, Jetson-first design (7 to 8 Sep) [Antigravity chat 1]
- Brief: build a *reusable SDV platform on the Jetson*, with the lab drive-by-wire skateboard as the first vehicle adapter. Planned parts: KUKSA, VSS, Velocitas, Kanto, Ankaios, Zenoh, OpenSOVD.
- Built: install script, `vehicle_stack.py` runtime with a VSS mapping file, a systemd auto-run service, a pygame cockpit dashboard, a central server for fleet and OTA, a Flutter/APK mobile app idea, GitHub Actions APK build.
- Tested on the physical skateboard (x64 board, CAN). Problems: autorun service failed, pygame missing, dashboard showed wrong speed, OTA done by manual pulls, cloud tunnel for the phone.
- Decision at the end: this architecture was **obsolete**; start again with official Eclipse projects.

## Phase 2: Architecture revision (Sep, chat 2 start)
- Rule set by you: use the **official Eclipse repositories** (Leda, S-CORE, Symphony, KUKSA, Velocitas, Open Vehicle API, LMOS), do not rebuild lookalikes. Priority: Vehicle and service layer, Runtime and OS, Application development, Cloud and fleet, later OpenSOVD and openDuT.
- Jetson re-defined as the **central hub (cloud and fleet) and build machine**; each vehicle has its own Linux (x64 or arm64) and is independent.
- Everything old was deleted for a fresh start. Written: architecture plan, component verification, repository audit, implementation plan.

## Phase 3: Leda build (about 26 to 27 Sep) [chat 2]
- Yocto/kas build of Eclipse Leda on the Jetson. The internal disk was too small, so a loop-mounted ext4 image `yocto_build_disk.img` on the **Seagate** drive was used. Overnight builds at home (Jetson in performance mode); power cut and disk-corruption recoveries.
- First image: `qemux86-64`. Booted under QEMU on the personal laptop: login prompt, Kanto, KUKSA databroker running.
- Applications: Velocitas telemetry app, FeederCAN with a DBC and VSS mapping, Zenoh router.

## Phase 4: Make it work end to end (late Sep to 28 Oct) [chat 2]
- Moved from QEMU to VMware and to a **genericx86-64** target (bootable on real PCs). U-Boot replaced by systemd-boot.
- Physical CAN: PEAK PCAN-USB passed through to the VM.
- hawkBit on K3s on the Jetson, then replaced by Docker Compose later; RAUC bundles and the SUA (self-update agent) for OTA.
- FastAPI cloud backend with WebSocket dashboard; ngrok then Cloudflare quick tunnels for the public path; Flutter mobile app built (APK, 5 Oct).
- 28 Oct: two demo use cases recorded (telemetry and OTA), PPT and briefing documents (`DEMO_*`, `Eclipse_SDV_Final_Presentation.pptx`).

## Phase 5: v3 re-scope with our industry use cases (25 Nov) [Claude Code]
- 25 Nov: discovery of the Jetson state; agreed scope **v3**: UC1 live telemetry, UC2 fleet, UC3 remote diagnostics, UC4 app update, UC5 OS update with consent, UC6 automatic rollback, UC7 remote deployment. Lock/unlock, AI emergency braking out of scope. Vehicle id `APM-DBW-01`.
- New repository `sdv-platform` (hub, vehicle, yocto layer `meta-sdv-kle`). Hub on Docker Compose with Tailscale Funnel. Leda patched (see `03-leda-changes.md`).
- 25 to 26 Nov: first v3 images (3.0.x); boot-entry, line-ending, data-mount and Kanto flag problems fixed. 26 Nov: UC1 to UC4 verified live; progress report written.

## Phase 6: OS update and rollback (30 Nov to 1 Dec)
- Slot sizes grown to 1.5 GiB, resumable downloads, boot-switch fix, hub robustness. 30 Nov: 3.1.4 booted but its databroker failed, the health check rolled it back to 3.0.0 by itself (UC6 shown).
- 1 Dec: laptop Antigravity session continued (chat 3): hub start, OTA check, Symphony, gateway update. Release 3.2.0 built on the Seagate drive (`SDV-Vehicle-1`, VMDK plus RAUC bundle, setup guide, checksums).

## Phase 7: Owner features and polish (1 to 2 Dec)
- Owner accounts with server-side scoping and invitation codes; history and fault fixes; park brake in the gateway; CAN and Modbus profile feeder (`apm-dbw-1.0.x`), brake frame correction.
- Fleet console, plain-language **LMOS assistant** (local qwen2.5:7b, 20/20 evaluation), **OpenSOVD 0.2.0** real data, Tailscale outage diagnosis, disk clean-up.
- 2 Dec: you confirmed UC5 (OS update with consent), UC6 (automatic rollback) and UC7 (remote deployment) as done; the Symphony test passed; OpenSOVD and the owner app are done. Email setup was dropped as not needed.

## Phase 8: Handover (2 to 8 Dec)
- Handover documentation (15 chapters plus appendix), conceptual failure cases, and a 30-slide handover deck (15 slides drafted; the laptop session was asked to finish it).
- 8 Dec: final-review preparation (this dossier).
