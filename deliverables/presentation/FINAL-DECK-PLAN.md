# Final review deck: plan for approval

KLE Tech University industry project: Eclipse Software-Defined Vehicle demonstrator. Draft plan dated 2 Dec 2026. Nothing has been built yet.

## 1. Approach

- **Format.** 16:9 widescreen, like the old deck. The output is a native, editable PowerPoint file with real shapes for every diagram, not pictures.
- **Tools.** Anthropic's pptx skill (PptxGenJS) builds the deck. The looping data-flow videos are short MP4 clips rendered from animated diagrams and embedded in the slides so they loop on their own. If a video can't be rendered, the fallback is a PowerPoint animation of the same diagram.
- **Content source.** The Jetson's final handover documents, once copied to this laptop. They override anything older. Until they arrive, the plan uses the status notes on this laptop. Places marked **[J]** need the Jetson's final facts.
- **Visual system** (used on every slide so the architecture reads the same everywhere):
  - Light background, dark navy text, teal as the single accent colour.
  - One fixed colour per stack layer: Hardware gray, OS and runtime purple, Vehicle data blue, Vehicle apps teal, Connectivity amber, Cloud and fleet coral, AI pink, Tools and testing green.
  - One status code on every architecture and component slide: solid border = implemented and shown, dashed = evaluated or partial, faded = out of scope or phase 2. A small legend sits in the corner.
  - Each slide has one headline that states its point, at most about 6 lines of body text, and speaker notes with the full explanation, so slides stay readable rather than crowded.
- **Old-deck corrections.**
  - The old catalogue listed six projects that are not in the Eclipse SDV working group's official list: Cantian, AICE, AgDrive, AutoCore, Data Space and Security Core. They are dropped.
  - The real list (checked today on projects.eclipse.org) has 37 projects. Old slides missed several, including SDV-LVL, AutoSD Integration, Trustable Software Framework, Automotive API Framework, CANought, ArchE, OpenBSW, Autowrx, Heimlig, Leda Incubator and Ambient Light Services.
  - The old architecture slides also describe superseded paths: HTTP POST telemetry over a Cloudflare tunnel, OTA that installed by itself, and "under 40 ms" numbers that our later measurements do not support. All of that is replaced with the final internet-only MQTT design.

## 2. Slide outline (about 60 slides in 7 sections)

### Section A: Opening (4 slides)
1. **Title.** Project name, KLE Tech University industry project logos, review date.
2. **Team.** Three teammates and the guide: photo, name, role and what each person owned. *Needs names, roles and photos from you.*
3. **Agenda.** The 7 sections, with a progress marker that reappears on each section divider.
4. **Project at a glance.** One sentence of goal; 4 numbers (Eclipse projects used, use cases delivered, OS updates shipped, rollback proven); a thumbnail of the final architecture. **[J]** for the final numbers.

### Section B: The Eclipse SDV ecosystem (6 slides)
5. **What a software-defined vehicle is.** Hardware-first versus software-defined, shown in two columns: features in code, updates over the air, standard signals, apps separated from ECUs.
6. **The Eclipse SDV working group in one view.** The 37 projects counted by category, with a clean category map.
7–9. **Active project catalogue.** Card grids, not tables. Each card shows the project, a one-line purpose and its state (incubating or mature), with our shortlisted projects highlighted.
   - Slide 7, vehicle data, APIs and apps: KUKSA, Velocitas, Open Vehicle API, Automotive API Framework, Chariott, Ibeji, Autowrx, SDV-LVL, Ambient Light Services.
   - Slide 8, OS, runtime and orchestration: Leda, Leda Incubator, AutoSD Integration, S-CORE, Ankaios, BlueChi, Pullpiri, CANought (Kanto), Muto, ThreadX, OpenBSW.
   - Slide 9, communication, cloud, AI, diagnostics, testing, security and community:
     - Communication: Zenoh, iceoryx, eCAL, uProtocol, p3com.
     - Cloud, fleet and AI: Symphony, LMOS, SDV Developer Console.
     - Diagnostics and testing: OpenSOVD, openDuT, OpenXilEnv.
     - Security and quality: Heimlig, Trustable Software Framework, ArchE.
     - Community: Blueprints, Landscape, Hephaestus.
   - A footnote names the non-Eclipse standards and tools we also use: COVESA VSS, RAUC and Kanto's parent ecosystem.
10. **Complete Eclipse SDV architecture stack.** Every catalogue project placed on one layered stack: microcontroller and RTOS at the bottom, then high-performance compute OS, runtime and orchestration, communication middleware, vehicle data and APIs, vehicle apps, and cloud, fleet and AI at the top. Tools, testing and security run as side columns. This is a full-width diagram.

### Section C: Scope and our stack (9 slides)
11. **industry use cases and our final scope.** The 5 industry use cases mapped to our 7 (plus the AI health feature), with in-scope and out-of-scope marks: companion lock/unlock and AI emergency braking are out by agreement.
12. **Shortlisted Eclipse projects (industry partner final shortlist).**
    - Core: KUKSA, COVESA VSS, Velocitas, Leda, Symphony, LMOS, S-CORE, Open Vehicle API.
    - Phase 2: OpenSOVD, openDuT.
    - Plus the supporting pieces we added: Kanto, Mosquitto, hawkBit, RAUC.
    - Each one is marked implemented, evaluated or phase 2. **[J]** for the final status of S-CORE, Open Vehicle API and openDuT.
13. **Our architecture stack.** Every component is named in it, from bottom to top:
    - Skateboard (DBW) and PEAK PCAN-USB.
    - Leda OS with RAUC A/B and systemd-boot.
    - Kanto and containerd.
    - can-feeder, which maps the DBC to VSS, then KUKSA Databroker.
    - Vehicle apps: the Velocitas gateway, cockpit and OpenSOVD.
    - Vehicle agents: uplink, OTA agent, diag agent, and Mosquitto on the vehicle.
    - The internet link (Tailscale Funnel, HTTPS and MQTT over TLS).
    - The Jetson hub: API, Mosquitto, PostgreSQL, hawkBit, Symphony with its bridge, the LMOS assistant, Caddy and the registry.
    - Clients: fleet console, fleet app, owner app and web.
14–16. **Each stack layer explained.** One slide per pair of layers, with the same layer colours:
    - Slide 14: hardware and OS.
    - Slide 15: runtime and vehicle data.
    - Slide 16: apps, connectivity, cloud and clients.
    - Each layer gets what it does, which project fills it, why that choice, and its interface to the layers above and below.
17–18. **Current maturity and available open-source assets.** One card per shortlisted project (10 cards, 5 per slide), each showing:
    - State and latest release, re-checked online at build time with the date.
    - Repository link.
    - Main assets (binaries, SDKs, images).
    - What we actually used.
19. **Customization and integration approach.** Three columns: used as-is, configured or adapted, built new by us.
    - Built new by us: the can-feeder DBC-to-VSS mapping, the vehicle gateway, the uplink, OTA and diag agents, the hub API and contract, the Symphony-to-hawkBit bridge, the image changes (boot entries, data partition, signing), the fleet console, the two mobile apps, the AI health report and assistant.
    - **[J]** to confirm the final list.

### Section D: Use cases in depth (16 slides, 2 per use case)
Each use case gets two slides.
- **The block diagram.** Numbered hops, with the protocol on every arrow (CAN, gRPC, MQTT topic, HTTPS, WebSocket), one real data sample at each stage, and the Eclipse projects involved.
- **The looping data-flow video.** Packets move along the same diagram for about 8–12 s, with 3 key facts beside it (latency, conditions, what the user sees).

The use cases:
- UC1, live telemetry anywhere.
- UC2, fleet management.
- UC3, remote diagnostics (with OpenSOVD).
- UC4, app update without restart (hawkBit and Symphony to Kanto).
- UC5, OS update with owner consent (RAUC A/B).
- UC6, automatic rollback.
- UC7, remote deployment from another network.
- UC8, AI vehicle health and assistant (LMOS, read-only), shown in the owner app.

### Section E: Engineering (7 slides)
36. **Hardware platform.** The actual setup with photos: the laptop and Leda VM (x86-64), the Jetson AGX Orin hub, the PEAK PCAN-USB, the skateboard APM-DBW-01 (CAN 500 kbit/s), the phone hotspot network, and each device's role. **[J]** for specifications.
37. **Dependencies across components.** A dependency graph with three edge types: needs to run, data dependency, optional. It makes clear what fails if each part stops.
38. **Integration flow.** The order in which we brought the parts together, each step with its proof: image, runtime, data spine, uplink, hub, OTA, apps, AI.
39. **Development and validation flow.** The build pipeline: Yocto cache build, then VMDK and signed RAUC bundles, then hawkBit; apps go to the registry, then Kanto. The validation steps: mock-hub tests, health checks, the five failure scenarios.
40. **Security and update-safety controls.** Signed bundles, consent rules (Neutral, standstill, battery level), owner accounts, the read-only assistant, and no secrets in apps. **[J]** from the security chapter.
41. **Failure cases and how the system reacts.** CAN silent, low battery, hub restart, container crash, bad OTA. **[J]** from chapter 12.
42. **Known gaps (stated honestly).**
    - The PCAN delay investigation: what we measured and the likely cause.
    - Email invitations are not set up.
    - The debug-signed APK.
    - Latency figures from the hub are unreliable.

### Section F: Our setup and results (about 10 slides)
43. **Our setup and why we chose it.**
    - Why a VM and not the skateboard ECU.
    - Why a Jetson hub.
    - Why internet only (the college Wi-Fi limits).
    - Why MQTT and not HTTP polling.
    - Why hawkBit with RAUC.
    - Why owner consent.
44–45. **How it all works, end to end.** A walkthrough of one drive: power on, data flows, a fault appears, an update is offered, it installs and restarts, it is checked.
46. **Results in numbers.** A dashboard of measured latency, OTA download and install times, rollback time, health and assistant timings, each with its date. **[J]**
47–50. **Photo results.** The setup, the console, the owner app, the cockpit. *Your photos.*
51–52. **Video results.** Demo clips for telemetry, OTA with consent, rollback and the assistant. *Your videos.*

### Section G: Close (about 8 slides)
53. **Conclusion.** What was asked, what was delivered, how far the stack proved itself.
54. **What we learnt.** Technical lessons (Yocto, A/B boot, CAN, contracts) and team lessons.
55–57. **"Why SDV?": questions we asked ourselves, with our answers.** These cover:
    - "We could read CAN with a Python script, so why isn't that reliable?" (single process, no standard signal names, no access control, no safe updates, no recovery).
    - "Why a databroker instead of apps reading CAN directly?"
    - "Why VSS?"
    - "Why containers?"
    - "Why A/B OTA rather than copying files?"
    - "Why ask the owner before updating?"
    - "Why MQTT over a hub, and not phone-to-car?"
    - "Why open-source Eclipse rather than proprietary stacks?"
    - "What happens when the network drops?"
58. **Limits and roadmap.** From the demonstrator to a physical-vehicle phase. **[J]** from chapter 15.
59. **Handover.** What industry partner receives: documents, images, apps, the hub, and how to run them.
60. **Thank you and questions.**

## 3. What I need from you before building
1. **Approval** of this outline, or changes to it.
2. **The Jetson handover folder** copied to `final-docs-pack\08-jetson-handover` (command above). It supplies every **[J]** item.
3. **Team details**: the names, roles and photos of the 3 teammates and the guide.
4. **Your photos and videos** of the setup and the demos, for slides 47–52.
5. **Logos** (KLE, industry partner) if you want them on the title slide.

## 4. How I'll build it
- I'll build section by section and show each section to you for review.
- The diagrams are native shapes, so you can still edit them in PowerPoint.
- The maturity and release facts get re-checked online, with links, on the build date.
