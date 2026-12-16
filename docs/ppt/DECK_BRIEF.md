# Brief: build the KLE industry project Eclipse SDV progress deck (26 slides)

Give this file to Claude Code on the laptop, together with the folder it sits in. Everything needed is here:
facts, slide plan, assets and the technical recipe. Use only the facts below; do not reuse the old
architecture (FastAPI telemetry POST, Cloudflare/ngrok tunnels, K3s, "under 40 ms" claims, lock/unlock, AEB).

## Deliverable
- `KLE_Industry_Eclipse_SDV_Progress.pptx`, 16:9 (13.333 x 7.5 in), **26 slides**, speaker notes on every slide.
- Audience: our guide and the industry partner team. Live presentation, about 35-40 minutes.
- Style: professional, light theme like the old deck (`old_deck.pptx`): white backgrounds, navy + teal,
  dark navy title / section / closing slides. Fonts: Arial (headings bold). No accent bars or title underlines.
- Motion: the six looping MP4 videos in `videos/` (autoplay, loop until next slide), plus native PowerPoint
  fade transitions and staggered entrance fades on diagram / card slides. Do NOT use GIFs (they played too
  fast and skipped steps).

## Palette
| Role | Hex |
|---|---|
| Navy (dominant, titles, dark slides) | 0F2A4A |
| Teal (accent, success path) | 0EA5A4 |
| Amber (highlight, in progress) | F59E0B |
| Red (failure / rollback) | E5484D |
| Green (done) | 22A06B |
| Text | 1B2430 |
| Muted text | 5B6B7F |
| Panel tint | F4F7FB |
| Lines | CBD5E1 |

## Assets in this folder
| File | Use |
|---|---|
| `videos/01_telemetry_flow.mp4` (33.5 s) + `_poster.png` | slide 9 |
| `videos/02_can_decode.mp4` (16.7 s) + poster | slide 10 |
| `videos/06_diagnostics.mp4` (20.5 s) + poster | slide 13 |
| `videos/05_app_update.mp4` (24.8 s) + poster | slide 16 |
| `videos/03_ota_consent.mp4` (23.5 s) + poster | slide 18 |
| `videos/04_rollback.mp4` (22.7 s) + poster | slide 21 |
| `img/cockpit.png` | slide 12 (real render of the cockpit app, sample values) |
| `anim.py` | source of the videos (re-render with `python3 anim.py videos`; needs Pillow + imageio-ffmpeg) |
| `SDV_STATUS_FOR_PPT.md` | live status snapshot of 30 Nov (vehicle state, hub services, update history) |
| `old_deck.pptx` | previous deck, for look and feel only |

## Technical recipe
- Build with the pptx skill (pptxgenjs or python-pptx). Speaker notes via the notes API, never on the slide.
- Video: insert the MP4 with its poster frame, about 9.0 x 5.06 in at left (x 0.6, y 1.7), with a narrow
  "what to watch" panel on the right. Make it autoplay and loop: in the slide's `p:timing`, the main
  sequence starts automatically (`<p:cond evt="onBegin" delay="0"><p:tn val="2"/></p:cond>`) with a
  `presetClass="mediacall"` effect `<p:cmd type="call" cmd="playFrom(0.0)">` on the video's spid, and a
  `<p:video><p:cMediaNode><p:cTn repeatCount="indefinite" .../></p:cMediaNode></p:video>` node for looping.
- Transitions: `<p:transition spd="med"><p:fade/></p:transition>` on every slide (push for section dividers).
- Entrance animations: fade (presetID 10), first "after previous", rest "with previous" with 150-250 ms steps.
- Validate with the skill's `validate.py`, render to images and check every slide (overflow, overlap).
- Charts native (slide 19).

## Verified facts (use exactly these)
**Project**: KLE Technological University x industry partner, Eclipse SDV edge-to-cloud demonstrator, vehicle id
`APM-DBW-01`. Status date 30 Nov 2026.

**Scope agreed with our industry partner** (everything except companion lock/unlock and AI emergency braking):
UC1 live telemetry from anywhere · UC2 fleet management · UC3 remote diagnostics · UC4 app update without
restart · UC5 OS update with user consent · UC6 automatic rollback · UC7 deployment from another team's
network. Definition of done also: workload deploy/stop/restart/update, five recorded failure scenarios,
handover docs.

**Status per use case**
| UC | Status |
|---|---|
| UC1 | Working end to end (CAN sim -> phone/dashboard) |
| UC2 | Working, one vehicle (presence, versions, apps) |
| UC3 | Working (7 diagnostic resources, live fault events) |
| UC4 | Demonstrated: 6 app updates without reboot |
| UC5 | Partly: download, consent, install into slot B and automatic boot into B demonstrated; 3.1.4 then failed its health check, so no permanent OS update yet |
| UC6 | Demonstrated by a real failure on 30 Nov (automatic rollback) |
| UC7 | Public hub address works from the internet; not yet tested from a separate site |
| - | LMOS, openDuT: not started. Lock/unlock, AEB: out of scope |

**Eclipse projects in use (9) + standard**
| Project | Where | Role / version |
|---|---|---|
| Eclipse Leda | vehicle | OS distribution, Yocto kirkstone (poky 4.0.35), genericx86-64 |
| Eclipse Kanto | vehicle | container management (kanto-cm, auto-deployer) |
| Eclipse KUKSA | vehicle | Databroker 0.4.1, gRPC :55555 |
| Eclipse Velocitas | vehicle app | vehicle-gateway 1.1.0 (Python SDK, VSS vehicle model) |
| Eclipse OpenSOVD | vehicle app | upstream gateway 0.1.1, mock data, :7690, pass-through via diag agent |
| Eclipse Mosquitto | vehicle + hub | MQTT brokers |
| Eclipse Paho | vehicle | MQTT client library in all services |
| Eclipse hawkBit | hub | 1.2.1 (repacked for arm64), consent-based OTA, DDI polling 30 s |
| Eclipse Symphony | hub | 0.49.4 standalone, desired-state app deployment via our bridge |
| COVESA VSS | vehicle | standard signal names |

**Vehicle edge** (Eclipse Leda VM in VMware on the laptop, virtual SATA, UEFI):
- Boot: systemd-boot, two entries (slot A / slot B); RAUC A/B with custom backend and trial boot
  (EFI one-shot `LoaderEntryOneShot`); compatible `KLE-SDV-Leda-genericx86-64`.
- Disk: ESP, rescue, slot A /dev/sda4, slot B /dev/sda5 (763,421,696 bytes), /data 6 GB (apps, config, OTA state).
- Platform services: sdv-uplink, sdv-ota-agent, sdv-diag-agent, sdv-health-check, sdv-can-setup, sdv-apps, data.mount.
- App containers: can-sim 1.0.0, can-feeder 1.0.0, vehicle-gateway 1.1.0 (Velocitas), cockpit 1.0.3,
  opensovd 0.1.1. Plus Leda's own: databroker, sua, zenoh, feedergps, seatservice-example,
  hvacservice-example, node-red-example. **12 containers running.**
- CAN: DBW status frame, extended id `0x12910109`, 8 bytes, 10 Hz; simulator on vcan0, real PCAN-USB on can0
  supported (500 kbit/s, listen-only). Byte layout: 0 gear (00 P, 01 D, 03 R), 1 throttle %, 2-3 steering
  int16 LE x0.1 deg, 4 brake %, 5 SoC %, 6-7 speed uint16 LE x6/140 km/h.
  Example frame `01 23 38 FF 00 56 8C 00` = Drive, 35 %, -20.0 deg, 0 %, SoC 86 %, 6.0 km/h.
- VSS signals: Vehicle.Speed, Vehicle.Powertrain.TractionBattery.StateOfCharge.Current,
  Vehicle.Powertrain.Transmission.CurrentGear, Vehicle.Chassis.SteeringWheel.Angle,
  Vehicle.OBD.ThrottlePosition, Vehicle.Chassis.Brake.PedalPosition.
- Gateway publishing: `live` changed signals only (deadbands), max 20 Hz + 1 s keyframe; `summary` 1 Hz
  retained; `meta` retained.
- Simulator scenarios: drive (60 s cycle: 8 s parked, accelerate to 6 km/h, cruise with steering, brake),
  idle, hard_brake (brake 90 %), low_battery, can_silent.
- In-vehicle cockpit app: draws gauges on the VM screen (framebuffer 1024x768, 32 bpp) and serves the same
  view on http://<vm>:8090; Space/Esc = console, both Shift keys = back; reads only the local broker, so it
  works without internet.

**MQTT contract** (`sdv/fleet/{vid}/...`): presence (retained, LWT offline) · meta · live · summary ·
event/{type} · ota/state · ota/cmd · diag/req · diag/res/{id} · sim/cmd. Vehicle MQTT user = its id; ACL
allows only its own topic tree.

**Fleet hub** (NVIDIA Jetson AGX Orin, JetPack 6.2.1, Docker Compose):
eclipse-mosquitto:2 · postgres:16-alpine · sdv-hub-api 3.0.0 (FastAPI) · hawkBit 1.2.1 arm64 ·
registry:2 (read-only from the internet) · caddy:2 · symphony-api 0.49.4 · symphony-bridge.
Public entry: Tailscale Funnel https://hub.example.com -> Caddy :8080 (/mqtt, /api, /ws, /v2,
hawkBit device API). hawkBit management only on the tailnet (:8443).
Hub API: /api/v1/healthz, auth/login, users, vehicles, vehicles/{vid}, history, events, diag/{resource},
ota, sim; WebSocket /ws.

**Clients**: Flutter mobile app, web dashboard (live gauges, presence, faults, simulator scenarios, OTA
buttons Install now / When parked / Skip / Restart now / Restart later), in-vehicle cockpit.

**Diagnostics**: resources components, faults, can, system, ota, logs, sovd. Fault codes: F-CAN-SILENT (no CAN
data > 2 s), F-CAN-BUSOFF, F-KUKSA-DOWN, F-APP-DOWN, F-BATT-LOW (< 15 %), F-HUB-OFFLINE. Raised and cleared
automatically, pushed live.

**OTA flow**: release.sh uploads a signed RAUC bundle to hawkBit -> agent polls (30 s) -> resumable HTTPS
download + SHA-256 -> state `offered` -> driver consent -> RAUC verifies signature, writes inactive slot ->
`restart_required` -> one-shot trial boot -> health check within 180 s (KUKSA reachable, local MQTT, all
apps running, vehicle data flowing) -> mark good (success) or mark bad + re-activate other slot + reboot.
Security: own CA "KLE SDV Root CA" / "KLE SDV Release Signing" (public Leda example key no longer trusted),
per-vehicle hawkBit target token, per-vehicle MQTT credentials, read-only registry, consent for every update.
Bundle sizes: minimal image 709,386,240 bytes fits slot B (763,421,696); full image 793,804,800 does not.
OS bundle (minimal) about 180 MB.

**App updates delivered without reboot (hawkBit log)**: 26 Nov 16:21 vehicle-gateway 1.1.0 (Velocitas) ·
26 Nov 17:24 opensovd 0.1.1 · 30 Nov 13:00 / 13:12 / 13:16 / 13:18 cockpit 1.0.0, 1.0.1, 1.0.2, 1.0.3.
Symphony objects: target `apm-dbw-01`, solution + solution version per app, instance per deployment; the
HTTP provider calls symphony-bridge, which creates the hawkBit module + "app" distribution set and assigns it
as a soft update (idempotent).

**30 Nov OS update story (honest)**: 3.1.0 full bundle too big for slot B -> switched to minimal bundles ·
3.1.2 written to B but boot switch failed (EFI variables not mounted, value written in pieces) -> fixed slot
script · 3.1.4 downloads dropped over the hotspot -> made downloads resumable · 3.1.4 (action 50):
downloaded, consent, installed, **booted slot B automatically (17:56)**, databroker could not start (old
snapshot on shared /data) -> health check failed -> **automatic rollback to 3.0.0 (18:01-18:03)**, 12/12
containers running, health OK. Next: 3.1.5 with safe snapshot cleanup.

**Measured**: vehicle -> hub telemetry delay median about 1.2 s (0.6-2.2 s, 11 samples, phone 5G hotspot,
traffic goes through the internet and Tailscale). Hotspot throughput in one test: upload 0.3 MB/s, download
0.9 MB/s -> 180 MB about 10 min. College Wi-Fi blocks Tailscale.

**Build**: Yocto kirkstone built on the Jetson (arm64 host, x86-64 target) from a loop image on an external
drive; own layer meta-sdv-kle; `bitbake sdv-rauc-bundle-minimal`; 3.1.4 run: 4,936 tasks, 4,875 from cache.

**Problems found and fixed**: image booted with root=None (own disk layout with A/B entries) · RAUC used old
config (layer order) · /data not mounted (data.mount) · Windows line endings in slot script · containers not
created (`--e` flag) · hawkBit 500s (duplicate admin user) · hub API crash on restart · full bundle too big
(minimal bundles) · boot slot not switching (EFI fix) · downloads restarting from zero (resume) · cockpit
blocking console switch (1.0.3) · databroker snapshot after OS update (not yet fixed, 3.1.5).

## The 26 slides
1. **Title** (dark): Software-Defined Vehicle on Eclipse SDV - edge-to-cloud demonstrator with live
   telemetry, remote diagnostics and safe OTA updates. KLE Tech x industry partner, progress review, 30 Nov 2026.
2. **Executive summary**: stat callouts: 9 Eclipse projects integrated · 5 of 7 use cases demonstrated
   (+2 partly) · 6 app updates without reboot · 1 real automatic rollback · 12/12 containers. Three key messages.
3. **Scope agreed with our industry partner**: UC1-UC7 table, out of scope, definition of done.
4. **System architecture**: native diagram, four columns: vehicle edge | secure transport | fleet hub | clients
   (staggered entrance animation).
5. **Eclipse projects in use**: card grid (where it runs, role, version) + "not yet" chips (LMOS, openDuT,
   S-CORE, Open Vehicle API).
6. **Vehicle edge stack**: layered diagram, hardware -> Leda/RAUC/systemd-boot -> Kanto -> KUKSA + Mosquitto
   -> platform services -> apps.
7. **Fleet hub and connectivity**: Jetson services table + path VM -> hotspot -> internet -> Tailscale Funnel
   -> Caddy, outbound-only vehicle connection.
8. **Section divider**: Use cases 1-3 - data and diagnostics.
9. **Video: live telemetry flow** (01).
10. **Video: decoding the CAN frame** (02).
11. **Telemetry contract and performance**: MQTT topics table + numbers (10 Hz, <=20 Hz, 1 Hz, ~1.2 s median).
12. **In-vehicle cockpit and clients**: cockpit.png + mobile app / dashboard features.
13. **Video: remote diagnostics** (06).
14. **Diagnostics resources and fault codes**: two tables.
15. **Section divider**: Use cases 4-6 - software updates.
16. **Video: app update without reboot** (05).
17. **Symphony desired state + evidence**: objects/bridge diagram + 6 app updates table with timestamps.
18. **Video: OS update with consent** (03).
19. **A/B layout and slot sizing**: partition diagram + native bar chart (709 / 763 / 794 MB) + trial boot.
20. **Update security**: own CA, compatible string, SHA-256, tokens, MQTT ACL, read-only registry, consent.
21. **Video: automatic rollback, 30 Nov** (04).
22. **OS update journey on 30 Nov**: horizontal timeline 3.1.0 -> 3.1.2 -> 3.1.4 with fix under each step;
    resumable downloads and bandwidth numbers; production idea: CDN for bundles.
23. **Problems found and fixed**: table (problem / fix / verified).
24. **Use-case scorecard and known limits**: status pills per UC + limits (simulated CAN, mock OpenSOVD,
    hotspot speed, single vehicle, college Wi-Fi).
25. **Next steps and live demo plan**: 3.1.5, successful UC5 run, planned broken release for UC6, PCAN on the
    skateboard, UC7 from another site, LMOS (needs LLM key), openDuT tests, handover docs; demo run order.
26. **Thank you / questions** (dark).

Speaker notes: 4-7 sentences per slide, what to say + numbers to mention; on video slides, narrate the steps
in order with the timing of the loop.
