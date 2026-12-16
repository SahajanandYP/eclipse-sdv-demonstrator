// Sections A, B, C and the catalogue/architecture explainers
const { P, ORG, FONT, FONTB, slide, text, box, jTag } = require('../lib');
const T = require('./tpl');
const { card, grid, NOTE } = require('./catalog');

const SEC = { B: 'Eclipse SDV ecosystem', C: 'Scope and our stack' };

function catalogSlide(pres, o) {
  const s = slide(pres, { kicker: `Eclipse SDV ecosystem  |  catalogue ${o.n} of 4`, title: o.title, sub: o.sub, section: SEC.B, notes: o.notes });
  grid(s, o.cards, null, o.cols, 1.65, o.rows);
  text(s, NOTE + ' Thick teal border: on the industry shortlist.', 0.5, 6.82, 12.3, 0.2, { size: 8.5, color: P.mute });
  return s;
}

module.exports = {
  // ---------------- Section A ----------------
  team: (pres) => {
    const s = slide(pres, { kicker: 'Introduction', title: 'The team', sub: 'Three students and our guide', section: 'Introduction', notes: 'Introduce each teammate with their name and what they owned in the project, then the guide.' });
    const names = ['Teammate 1', 'Teammate 2', 'Teammate 3', 'Guide'];
    names.forEach((n, i) => {
      const w = 2.85, g = 0.31, x = 0.5 + i * (w + g), y = 1.85;
      s.addText('Photo', { x: x + 0.7, y, w: 1.45, h: 1.45, shape: 'ellipse', fill: { color: 'FFFFFF' }, line: { color: P.amber, width: 1.5, dashType: 'dash' }, fontFace: FONT, fontSize: 11, color: P.warnText, align: 'center', valign: 'middle', isTextBox: true });
      box(s, x, y + 1.65, w, 2.3, `${n}: name`, 'Role\nWhat this person owned in the project', { fill: 'FFFFFF', line: P.amber, dash: 'dash', size: 14, color: P.warnText, bodySize: 12, bodyColor: P.warnText });
    });
    text(s, 'Names, roles and photos to be added by the team.', 0.5, 6.1, 12.3, 0.4, { size: 12, color: P.warnText });
    return s;
  },
  agenda: (pres) => {
    const s = slide(pres, { kicker: 'Introduction', title: 'What we will walk through', sub: 'Seven parts, from the open-source ecosystem to what we built and learnt', section: 'Introduction', notes: 'The deck goes from the ecosystem we chose from, to what we chose and why, to how each use case works, to how it is engineered and what it showed, and ends with what we learnt.' });
    const items = [['Eclipse SDV ecosystem', 'All active projects and the complete stack'], ['Scope and our stack', 'Use cases, the shortlist, our architecture, maturity'], ['Use cases', 'Eight flows, each with a diagram and a live animation'], ['Engineering', 'Hardware, dependencies, integration, validation, safety'], ['Our setup and results', 'Why we built it this way, and what it showed'], ['What we learnt', 'Lessons and the questions that point to SDV'], ['Limits and handover', 'What is not done, what comes next, what our industry partner receives']];
    items.forEach(([h, d], i) => {
      const col = i < 4 ? 0 : 1, row = i < 4 ? i : i - 4, x = 0.5 + col * 6.25, y = 1.75 + row * 1.22;
      s.addText(String(i + 1), { x, y, w: 0.75, h: 0.75, shape: 'ellipse', fill: { color: P.teal }, fontFace: FONTB, fontSize: 20, color: P.white, align: 'center', valign: 'middle', margin: 0, isTextBox: true });
      text(s, h, x + 0.95, y - 0.03, 4.9, 0.4, { bold: true, size: 17, color: P.ink });
      text(s, d, x + 0.95, y + 0.38, 4.9, 0.4, { size: 12.5, color: P.sub });
    });
    return s;
  },
  glance: (pres) => T.stats(pres, { kicker: 'Introduction', title: 'The project at a glance', sub: 'An open-source software-defined vehicle platform, run over the internet only', section: 'Introduction',
    notes: 'The goal was to show that an Eclipse SDV stack can do what a connected-vehicle product does: live data, fleet management, diagnostics and safe, consent-based updates, with the vehicle and the phone on different networks and no LAN dependency.',
    stats: [{ v: '37', l: 'projects in the Eclipse SDV working group, all reviewed' }, { v: '6 of 9', l: 'shortlisted Eclipse projects are integrated; 3 are evaluation items' }, { v: '7', l: 'use cases verified, plus an AI health assistant, each with a diagram and an animation' }, { v: '0', l: 'open ports on the vehicle: it always calls out to the hub' }],
    body: 'Goal: prove that open-source Eclipse SDV components can run a complete vehicle service chain, from CAN signals on a drive-by-wire skateboard to fleet management, diagnostics, safe owner-approved updates and an AI health assistant, with the vehicle, hub and phone each on a different network.' }),

  evolution: (pres) => T.steps(pres, { kicker: 'Introduction', title: 'How the architecture evolved', sub: 'From a Jetson-first prototype to a vehicle, a hub and an internet-only link', section: 'Introduction', fs: 11.5,
    notes: 'The first design in early September treated the Jetson as the vehicle computer and used custom code. We judged it obsolete and restarted with official Eclipse projects: the Jetson became the hub and build machine, and each vehicle got its own Linux. We then built Leda, moved from QEMU to VMware and a generic x86 target, replaced HTTP through temporary tunnels with MQTT over WebSocket and Tailscale Funnel, re-scoped with our industry partner on 25 November, shipped OS updates with a real rollback on 30 November, and added owner features, the AI assistant and OpenSOVD by 2 December. The reset was a decision, not a mistake.',
    steps: [
      { h: '7 to 8 Sep', b: 'Jetson-first prototype: custom runtime, pygame cockpit, manual updates, cloud tunnel', proof: 'Judged obsolete', org: 'x' },
      { h: 'Sep reset', b: 'Official Eclipse projects only; Jetson becomes hub and build machine; each vehicle has its own Linux', proof: 'Fresh start', org: 'e' },
      { h: 'Sep to Oct', b: 'Leda built with Yocto; QEMU, then VMware and generic x86; PCAN passed in; hawkBit and RAUC', proof: 'Vehicle boots, CAN flows', org: 'e' },
      { h: '25 Nov', b: 'industry partner v3 scope: seven use cases; hub on Docker with Tailscale Funnel; MQTT replaces HTTP', proof: 'UC1 to UC4 live on 26 Nov', org: 'b' },
      { h: '30 Nov', b: 'Bigger slots, resumable downloads, one-shot boot; a real rollback after a failed update', proof: 'Rollback worked', org: 'x' },
      { h: '1 to 2 Dec', b: 'Owner accounts, health report and assistant, OpenSOVD 0.2.0, Symphony test', proof: 'UC5 to UC7 verified', org: 'b' },
      { h: '2 to 8 Dec', b: 'Fifteen-chapter handover documentation, failure cases and this review', proof: 'Handover ready', org: 'b' },
    ] }),
  // ---------------- Section B ----------------
  whatIsSdv: (pres) => T.cols(pres, { kicker: 'Eclipse SDV ecosystem', title: 'What makes a vehicle software-defined', sub: 'Features come from software that can change after the vehicle is built', section: SEC.B,
    notes: 'In a conventional vehicle each function lives in its own ECU with its own firmware and changes only in the workshop. In a software-defined vehicle the functions are software on shared computers, use standard signal names, run in containers and can be updated over the air. This is the change the Eclipse SDV projects support, and it is what our demonstrator shows end to end.',
    cards: [
      { h: 'Hardware-defined vehicle', items: ['One ECU per function, fixed firmware', 'Signals named differently by every supplier', 'Updates only in the workshop', 'Diagnostics read in the garage', 'Features fixed when the car leaves the factory'], accent: P.sub },
      { h: 'Software-defined vehicle', items: ['Functions are software on shared computers', 'Standard signal names (COVESA VSS)', 'Apps in containers, updated over the air', 'A/B system updates with automatic rollback', 'Remote diagnostics and fleet data from anywhere'], accent: P.tealD, fill: P.tealL, line: P.teal, lineW: 2 },
      { h: 'Why open source', items: ['No single supplier owns the platform', 'Parts can be swapped, e.g. one orchestrator for another', 'Public code can be reviewed and tested', 'Eclipse projects are designed to fit together', 'Costs shared across the industry'], accent: P.sub },
    ] }),
  groupInNumbers: (pres) => {
    const s = slide(pres, { kicker: 'Eclipse SDV ecosystem', title: 'The Eclipse SDV group in numbers', sub: '37 projects, grouped by the part of the vehicle they serve', section: SEC.B,
      notes: 'The working group lists 37 projects. We sorted them by purpose. Vehicle data and APIs, and communication middleware, are the largest groups; architecture, quality and community is the biggest of the supporting groups. The grouping is ours; the Eclipse list itself is flat. Source: projects.eclipse.org, checked 2 Dec 2026.' });
    const data = [['Microcontroller', 3], ['OS and runtime', 4], ['Orchestration', 4], ['Communication middleware', 5], ['Vehicle data and APIs', 5], ['Apps and app tooling', 4], ['Cloud, fleet and AI', 3], ['Diagnostics and testing', 3], ['Architecture, quality and community', 6]];
    s.addChart('bar', [{ name: 'Projects', labels: data.map((d) => d[0]), values: data.map((d) => d[1]) }], {
      x: 0.5, y: 1.6, w: 8.0, h: 5.2, barDir: 'bar', chartColors: [P.teal], catAxisLabelFontFace: FONT, catAxisLabelFontSize: 12, catAxisLabelColor: P.ink, valAxisHidden: true, valGridLine: { style: 'none' }, catGridLine: { style: 'none' },
      showValue: true, dataLabelFontSize: 12, dataLabelFontFace: FONT, dataLabelColor: P.ink, dataLabelPosition: 'outEnd', showLegend: false, catAxisOrientation: 'maxMin', valAxisMaxVal: 7,
    });
    box(s, 8.9, 1.75, 3.93, 2.2, 'Our reading', 'The Eclipse list has no layers. We placed each project by what it does, so the full stack on the next slides is easy to compare with our own.', { fill: P.soft, line: P.line, size: 16, bodySize: 14, align: 'left', valign: 'top', margin: [12, 16, 8, 16] });
    box(s, 8.9, 4.2, 3.93, 2.3, 'Not in the list', 'Kanto, hawkBit and Mosquitto, which we use, are Eclipse projects outside this working-group list. COVESA VSS and RAUC are not Eclipse projects at all.', { fill: P.soft, line: P.line, size: 16, bodySize: 14, align: 'left', valign: 'top', margin: [12, 16, 8, 16] });
    return s;
  },
  catVehicleData: (pres) => catalogSlide(pres, { n: 1, title: 'Vehicle data, APIs and apps', sub: 'How vehicle signals become something an app can use', cols: 3, rows: 3,
    notes: 'These projects sit between the raw vehicle signals and the apps. KUKSA is the data broker and Velocitas is the app toolchain; both are in our stack. Open Vehicle API is the vehicle abstraction layer we evaluated. Chariott, Ibeji and the Automotive API Framework are alternative or complementary abstractions. Autowrx is a prototyping platform; SDV-LVL is a taxonomy of SDV capability levels.',
    cards: [
      { name: 'Eclipse Kuksa', desc: 'Data layer between vehicle signals and applications, using the VSS signal model.', short: true },
      { name: 'Eclipse Velocitas', desc: 'Toolchain and SDKs for building containerized and non-containerized in-vehicle apps.', short: true },
      { name: 'Eclipse Open Vehicle API', desc: 'Tools and runtime for a vehicle abstraction layer over signals and events.', short: true },
      { name: 'Automotive API Framework', desc: 'Separates app logic from the base software so suppliers can contribute building blocks.' },
      { name: 'Eclipse Chariott', desc: 'Metadata-driven middleware that lets in-vehicle apps find and use each other\'s services.' },
      { name: 'Eclipse Ibeji', desc: 'Modernises in-vehicle software development and lifecycle management.' },
      { name: 'Eclipse Autowrx', desc: 'Open-source implementation of the digital.auto vehicle app prototyping initiative.', state: 'Incubating' },
      { name: 'Eclipse SDV-LVL', desc: 'A shared taxonomy of SDV capability levels, modelled on the SAE autonomy levels.', state: 'Incubating' },
      { name: 'Ambient Light Services', desc: 'Showcase of adaptive lighting concepts for different driving scenarios.' },
    ] }),
  catOs: (pres) => require('./catalog').osRuntime(pres),
  catComms: (pres) => catalogSlide(pres, { n: 3, title: 'Communication, cloud, fleet and AI', sub: 'How data moves inside the vehicle and between vehicle and cloud', cols: 4, rows: 2,
    notes: 'Zenoh, iceoryx, eCAL, uProtocol and p3com are communication middleware options for moving data between processes and ECUs. We used plain MQTT with Mosquitto between vehicle and hub because it is simple and works over the internet. Symphony, LMOS and the SDV Developer Console are the cloud and fleet projects; Symphony and LMOS are in our stack.',
    cards: [
      { name: 'Eclipse Zenoh', desc: 'Low-overhead pub/sub, query and storage stack for constrained devices.', state: 'Incubating' },
      { name: 'Eclipse iceoryx', desc: 'Zero-copy shared-memory communication; iceoryx2 is the current generation.', state: 'Mature' },
      { name: 'Eclipse eCAL', desc: 'Interprocess and networked middleware for high-throughput data.' },
      { name: 'Eclipse uProtocol', desc: 'Transport-agnostic layered communication protocol.' },
      { name: 'Eclipse p3com', desc: 'High-level API for arbitrary communication interfaces.', state: 'Incubating' },
      { name: 'Eclipse Symphony', desc: 'End-to-end orchestration framework for applications and devices.', short: true },
      { name: 'Eclipse LMOS', desc: 'Platform for building and running AI agent systems.', short: true },
      { name: 'SDV Developer Console', desc: 'Integrates lifecycle tooling from development through release.', state: 'Incubating' },
    ] }),
  catTools: (pres) => catalogSlide(pres, { n: 4, title: 'Diagnostics, testing, security and community', sub: 'What makes the stack testable, safe and easy to join', cols: 3, rows: 3,
    notes: 'OpenSOVD gives standard ISO 17978 diagnostics; openDuT automates test benches; OpenXilEnv runs embedded functions on a PC. Heimlig is firmware for a hardware security module. The Trustable Software Framework and ArchE support quality and architecture work. Blueprints, Landscape and Hephaestus help people find, use and contribute to the projects.',
    cards: [
      { name: 'Eclipse OpenSOVD', desc: 'Open implementation of ISO 17978 service-oriented vehicle diagnostics.', short: true },
      { name: 'Eclipse openDuT', desc: 'Framework for automating automotive software test and validation.', short: true },
      { name: 'Eclipse OpenXilEnv', desc: 'Lightweight software- and hardware-in-the-loop environment on a PC.', state: 'Incubating' },
      { name: 'Eclipse Heimlig', desc: 'Rust firmware for a hardware security module (HSM).', state: 'Incubating' },
      { name: 'Trustable Software Framework', desc: 'Practical approaches to quantifying software engineering risk.' },
      { name: 'Eclipse ArchE', desc: 'Model-based systems engineering tool for architecture modelling.' },
      { name: 'SDV Blueprints', desc: 'Example blueprints showing how to apply SDV technologies together.' },
      { name: 'SDV Landscape', desc: 'Continuously maintained overview of SDV-related Eclipse projects.' },
      { name: 'Eclipse Hephaestus', desc: 'Tooling that lowers the effort for contributors to join SDV projects.', state: 'Incubating' },
    ] }),

  // ---------------- Section C ----------------
  useCases: (pres) => T.table(pres, { kicker: 'Scope and our stack', title: 'industry use cases and what we delivered', sub: 'Everything in the industry scope except companion lock/unlock and AI emergency braking, which were set aside by agreement', section: SEC.C, 
    notes: 'This is the agreed scope. The five industry use cases became seven in our plan because telemetry splits into live data and fleet management, and updates split into app update, OS update with consent and automatic rollback. All seven were verified by the team, the last three on 2 December; we added an eighth, the AI health report and assistant, which passed its 20 evaluation questions.',
    head: ['industry partner use case', 'Our use case', 'Status'], widths: [3.2, 4.8, 4.33], rowH: 0.57, fs: 12,
    rows: [['Vehicle status and telemetry', '1  Live telemetry anywhere', 'Verified on the real vehicle'], ['Vehicle status and telemetry', '2  Fleet management', 'Verified; a second vehicle is added by script'], ['Remote diagnostics', '3  Remote diagnostics (own agent, then OpenSOVD)', 'Verified, with the AI report and OpenSOVD'], ['Remote OTA update', '4  App update without restart', 'Verified many times'], ['Remote OTA update', '5  OS update with owner consent', 'Verified on 2 Dec'], ['Remote OTA update', '6  Automatic rollback', 'Verified: real on 30 Nov, shown on 2 Dec'], ['Deployment and handover', '7  Remote deployment on another network', 'Verified on 2 Dec'], ['Added by us', '8  AI health report and assistant', 'Verified; 20 of 20 evaluation questions']],
    foot: 'Out of scope by agreement: companion lock/unlock and AI-assisted emergency braking.' }),
  shortlist: (pres) => T.cols(pres, { kicker: 'Scope and our stack', title: 'The industry shortlist and what we did with each', sub: 'Six of the nine shortlisted Eclipse projects are integrated; three are evaluation items', section: SEC.C, fs: 11.5, hs: 14,
    notes: 'industry shortlisted nine Eclipse projects. Leda, KUKSA, Velocitas, Symphony, OpenSOVD and LMOS run in our stack; OpenSOVD serves live data through a small Rust server we wrote on its library, and LMOS ARC powers the AI assistant with a local model. COVESA VSS is the signal model used throughout. S-CORE, Open Vehicle API and openDuT were not integrated; they remain evaluation items, and openDuT is the candidate for automating the physical failure tests. Kanto, hawkBit, Mosquitto and RAUC are not on the shortlist but each is essential to a feature, so they are in the stack.',
    cards: [
      { h: 'Running in our stack', items: ['Leda: vehicle OS image, A/B updates (3.2.0)', 'KUKSA 0.4.1: vehicle data broker', 'COVESA VSS: standard signal names', 'Velocitas: gateway app (1.1.1)', 'Symphony 0.49.4: desired state to hawkBit', 'OpenSOVD 0.2.0: standard diagnostics', 'LMOS ARC 0.235.0: AI assistant'], accent: P.tealD, fill: P.tealL, line: P.teal, lineW: 2 },
      { h: 'Not done: evaluation items', items: ['S-CORE: in-vehicle middleware', 'Open Vehicle API: vehicle-function abstraction', 'openDuT: automated testing, planned for the failure tests', 'Zenoh and the self-update agent ship with Leda but are not used'], accent: P.navy },
      { h: 'Supporting, added by us', items: ['Kanto: container runtime on the vehicle', 'hawkBit: update campaigns and consent', 'Mosquitto: MQTT between vehicle and hub', 'RAUC: A/B system updates'], accent: P.navy, foot: 'Eclipse projects or open standards outside the shortlist' },
    ] }),
  layers1: (pres) => T.table(pres, { kicker: 'Scope and our stack', title: 'Stack layers explained: hardware and operating system', sub: 'What each layer does, what fills it and why', section: SEC.C, fs: 12.5, rowH: 1.7,
    notes: 'The lowest layers are physical. The skateboard produces CAN frames and the PEAK adapter brings them into the vehicle computer, which today is the Leda image running in a VMware virtual machine on the laptop. Leda is built with Yocto and brings the container runtime Kanto and the RAUC A/B update mechanism. We chose Leda because it is the Eclipse project that already integrates these pieces, and a VM keeps the demonstration reproducible on any laptop.',
    head: ['Layer', 'What it does', 'What fills it', 'Why we chose it', 'Talks to'], widths: [1.7, 3.0, 2.9, 3.0, 1.73],
    rows: [['Hardware', 'Produces CAN frames, brings them into the computer, hosts the vehicle VM', 'Skateboard APM-DBW-01 (CAN 500 kbit/s, steering on Modbus TCP), PEAK PCAN-USB listen-only, laptop with VMware', 'Real drive-by-wire data without risking a real vehicle', 'OS (SocketCAN)'], ['OS and runtime', 'Boots, keeps two system copies, runs containers', 'Eclipse Leda 3.2.0 (Yocto kirkstone, kernel 5.15), RAUC with systemd-boot, Kanto; 1.5 GiB slots', 'Leda already integrates the Eclipse pieces; RAUC gives safe A/B updates', 'Hardware below, data layer above']] }),
  layers2: (pres) => T.table(pres, { kicker: 'Scope and our stack', title: 'Stack layers explained: vehicle data and apps', sub: 'From a CAN frame to named signals to useful vehicle apps', section: SEC.C, fs: 12.5, rowH: 1.7,
    notes: 'The data layer turns a raw CAN frame into named signals. Our can-feeder uses the DBC file to decode the frame and the VSS names to describe it. KUKSA Databroker holds the current value of every signal and lets apps subscribe. The apps run in containers: the Velocitas vehicle-gateway builds the summary for the hub, the cockpit shows it locally and OpenSOVD offers standard diagnostics. The agents handle the connection to the hub, updates and fault detection.',
    head: ['Layer', 'What it does', 'What fills it', 'Why we chose it', 'Talks to'], widths: [1.7, 3.0, 2.9, 3.0, 1.73],
    rows: [['Vehicle data', 'Decodes CAN, names signals, serves them to apps', 'can-feeder 1.0.3 (ours: CAN and Modbus profile to VSS), KUKSA Databroker 0.4.1, COVESA VSS', 'Apps depend on standard names, not on CAN bytes', 'OS below, apps above'], ['Vehicle apps and agents', 'Build summaries, show local data, answer diagnostics, talk to the hub', 'Velocitas gateway 1.1.1, cockpit 1.0.4, OpenSOVD 0.2.0, uplink, OTA agent, diag agent, health check, local Mosquitto', 'Small containers can be updated without a reboot', 'KUKSA, hub over MQTT']] }),
  layers3: (pres) => T.table(pres, { kicker: 'Scope and our stack', title: 'Stack layers explained: connectivity, hub, AI and clients', sub: 'How the vehicle reaches people on any network', section: SEC.C, fs: 12, rowH: 1.15,
    notes: 'The vehicle always calls out. One public HTTPS address on the Jetson, published with Tailscale Funnel, carries MQTT over TLS for data and HTTPS for the rest, so nothing is opened on the vehicle side. On the hub, the SDV API keeps the fleet state, Mosquitto carries the messages, PostgreSQL stores history, hawkBit and Symphony handle updates and desired state, and the AI service writes the health report and answers questions. The clients are the fleet console, the fleet app and the owner app.',
    head: ['Layer', 'What it does', 'What fills it', 'Why we chose it', 'Talks to'], widths: [1.7, 3.0, 2.9, 3.0, 1.73],
    rows: [['Connectivity', 'One outbound, encrypted path from vehicle to hub', 'MQTT over TLS, Tailscale Funnel, Caddy', 'Works on any network with nothing opened on the vehicle', 'Vehicle and hub'], ['Cloud and fleet', 'Fleet state, history, update campaigns, desired state', 'SDV API (FastAPI), Mosquitto, PostgreSQL, hawkBit 1.2.1, Symphony 0.49.4 and bridge, registry', 'Eclipse projects where they exist; our own code for the fleet logic', 'Vehicle, AI, clients'], ['AI', 'Plain-language health report and read-only assistant', 'LMOS ARC 0.235.0 with qwen2.5:7b on Ollama (local), plus safety rules', 'Owners need words, not fault codes', 'Hub data'], ['Clients', 'Show the fleet and one owner\'s vehicle', 'Fleet console, fleet app, owner app (Android and web)', 'Different people need different views', 'Hub API and WebSocket']] }),
  maturity1: (pres) => T.table(pres, { kicker: 'Scope and our stack', title: 'Maturity and open-source assets: data, OS and apps', sub: 'Release facts read from GitHub and projects.eclipse.org on 2 Dec 2026', section: SEC.C, fs: 11.5, rowH: 0.9,
    notes: 'Release facts were read from GitHub and the Eclipse project pages on 2 December 2026. VSS is not an Eclipse project; it is a COVESA standard. For Velocitas the GitHub release pages could not be read that day, so the table shows what the Eclipse project page lists. Always check the repository for the current release before quoting a number.',
    head: ['Project', 'Status and latest release', 'What is available', 'Repository'], widths: [1.8, 3.6, 4.3, 2.63],
    rows: [['COVESA VSS', 'Not an Eclipse project. v6.1 (17 Sep 2026), MPL-2.0', 'Signal catalogue; vss.json, yaml, csv, idl, fidl and JSON Schema outputs; tools', 'github.com/COVESA/ vehicle_signal_specification'], ['Eclipse Kuksa', 'Incubating. Databroker 0.7.2 (17 Nov 2026), Python SDK 0.6.0, Apache-2.0', 'Rust gRPC VSS broker with CLI and containers; Python client. We run databroker 0.4.1', 'github.com/eclipse-kuksa'], ['Eclipse Velocitas', 'Incubating. Eclipse page lists 0.1.0 (12 May 2023); release pages not readable on 2 Dec', 'SDKs for Python and C++, CLI, templates, vehicle-model generation. Our gateway is a Velocitas app (1.1.1)', 'github.com/eclipse-velocitas'], ['Eclipse Leda', 'Incubating. leda-distro v0.1.0-M3 (20 Nov), Apache-2.0', 'Yocto build setup, QEMU and Raspberry Pi images, pre-integrated SDV components. We run our own image 3.2.0', 'github.com/eclipse-leda'], ['Eclipse Symphony', 'Release 0.49.5 (26 Nov), MIT. We run 0.49.4', 'Symphony API, maestro CLI, providers, Helm chart, containers', 'github.com/eclipse-symphony/symphony']],
    foot: 'Lifecycle states from projects.eclipse.org; releases from each GitHub releases page, 2 Dec 2026.' }),
  maturity2: (pres) => T.table(pres, { kicker: 'Scope and our stack', title: 'Maturity and open-source assets: AI, diagnostics and testing', sub: 'Release facts read from GitHub and projects.eclipse.org on 2 Dec 2026', section: SEC.C, fs: 11.5, rowH: 0.9,
    notes: 'These are the shortlisted projects that we evaluated or are still bringing in. For LMOS, S-CORE, Open Vehicle API and OpenSOVD no release number could be confirmed from the pages read, so none is quoted; check the repositories. openDuT has an active release line.',
    head: ['Project', 'Status and latest release', 'What is available', 'Repository'], widths: [1.8, 3.6, 4.3, 2.63],
    rows: [['Eclipse LMOS', 'Apache-2.0. Release not confirmed on 2 Dec', 'Operator, runtime, router and the ARC agent framework (Kotlin). We run ARC 0.235.0 with a local model', 'github.com/eclipse-lmos'], ['Eclipse S-CORE', 'Incubating, Apache-2.0. Not integrated: evaluation item', 'Core libraries, communication, lifecycle, persistency, diagnostics, crypto, time', 'github.com/eclipse-score'], ['Eclipse Open Vehicle API', 'Apache-2.0. Proof-of-concept oriented. Not integrated: evaluation item', 'Vehicle abstraction tools and runtime (C++)', 'github.com/eclipse-openvehicle-api'], ['Eclipse OpenSOVD', 'Incubating, Apache-2.0. No release listed on the project page', 'SOVD core and gateway, protocol adapters. The upstream image serves mock data, so we run our own Rust server on the library (0.2.0)', 'github.com/eclipse-opensovd'], ['Eclipse openDuT', 'v0.10.2 (12 Jun), Apache-2.0; newer pre-release 0.11.0 canary (26 Oct)', 'Test framework for ECUs on distributed real and virtual test benches. Not integrated: candidate for the failure tests', 'github.com/eclipse-opendut']],
    foot: 'Lifecycle states from projects.eclipse.org; releases from each GitHub releases page, 2 Dec 2026.' }),
  maturity3: (pres) => T.table(pres, { kicker: 'Scope and our stack', title: 'Maturity and open-source assets: the supporting components', sub: 'Not on the shortlist, but each one makes a feature possible', section: SEC.C, fs: 11.5, rowH: 0.9,
    notes: 'Kanto, hawkBit, Mosquitto and RAUC are the supporting components. hawkBit is a mature Eclipse project; RAUC is not an Eclipse project. The Kanto release shown is the latest on its GitHub page, dated by its release timestamp.',
    head: ['Project', 'Status and latest release', 'What it does for us', 'Repository'], widths: [1.8, 3.6, 4.3, 2.63],
    rows: [['Eclipse Kanto', 'v1.0.0 (release timestamp 10 Jun 2024)', 'Container management on the vehicle', 'github.com/eclipse-kanto/kanto'], ['Eclipse hawkBit', 'Mature. Release 1.2.1 (Nov 2026), EPL-2.0. We run 1.2.1', 'Update campaigns, consent, update status', 'github.com/eclipse-hawkbit/hawkbit'], ['RAUC', 'Not an Eclipse project. v1.15.2, LGPL-2.1', 'Signed A/B system updates on the vehicle', 'github.com/rauc/rauc'], ['Eclipse Mosquitto', 'No GitHub releases published; distributed as packages and images', 'MQTT broker on the vehicle and on the hub', 'github.com/eclipse-mosquitto/ mosquitto']],
    foot: 'Lifecycle states from projects.eclipse.org; releases from each GitHub releases page, 2 Dec 2026.' }),
  customize: (pres) => T.cols(pres, { kicker: 'Scope and our stack', title: 'What we customised and what we built ourselves', sub: 'Used as released, configured or adapted, and new code that joins the parts together', section: SEC.C, fs: 11.5, hs: 14,
    notes: 'This is the integration story. Many components were used as released and only configured. Some needed adaptation, such as the Leda image, which we rebuilt with our own boot entries, data partition and signing key. The glue is ours: the can-feeder, the gateway, the three vehicle agents, the hub API and its contract, the bridge from Symphony to hawkBit, the fleet console, the two mobile apps and the AI health service.',
    cards: [
      { h: 'Used as released', items: ['KUKSA Databroker', 'COVESA VSS signal names', 'Mosquitto on vehicle and hub', 'hawkBit and PostgreSQL on the hub', 'Kanto and RAUC', 'Symphony API'], accent: P.navy },
      { h: 'Configured or adapted', items: ['Leda image: systemd-boot entries, 1.5 GiB slots, 6 GiB data, own signing CA', 'RAUC with a custom one-shot boot backend', 'Kanto: kernel networking options, auto-deployer', 'VSS subset for our skateboard signals', 'OpenSOVD: our own Rust server on its library'], accent: P.tealD, fill: P.tealL, line: P.teal, lineW: 2 },
      { h: 'Built by our team', items: ['can-feeder: CAN and Modbus profile engine to VSS', 'vehicle-gateway, uplink, OTA agent and diag agent', 'SDV hub API and its contract', 'Symphony to hawkBit bridge', 'Fleet console, fleet app and owner app', 'Consent rules, health report and assistant'], accent: P.warnText, fill: P.amberL, line: P.amber, lineW: 2 },
    ] }),
  ledaChanges: (pres) => T.table(pres, { kicker: 'Scope and our stack', title: 'What we changed in Eclipse Leda', sub: 'About 13 upstream files patched and about 25 new files; the Yocto build ran 5902 tasks with 0 errors', section: SEC.C, fs: 11.5, rowH: 0.8,
    notes: 'Leda is the integration project we build on, and the changes show what it takes to make it ours. We added a generic x86 target so it boots in VMware, replaced U-Boot, which crashed the virtual machine with a triple fault, by systemd-boot, and wrote the boot entries for two slots. We enlarged the slots so a full bundle fits, replaced the public example signing authority with our own, and wrote a custom RAUC backend that boots a new slot once and only keeps it after our health check passes. We patched Kanto for networking and cleanup, and added our own layer, meta-sdv-kle, with six services.',
    head: ['Area', 'What we changed', 'Why'], widths: [2.1, 6.3, 3.93],
    rows: [['Build', 'Own kas file for genericx86-64; build disk on a loop-mounted image; cache kept', 'Leda only built for QEMU; the Jetson disk was too small'], ['Boot', 'systemd-boot instead of U-Boot; two boot entries, slot A and slot B', 'U-Boot caused a CPU triple fault in the VM'], ['Partitions', 'Two root slots of 1536 MiB, data partition of 6144 MiB', 'A full bundle did not fit the old slots; apps ran out of space'], ['RAUC', 'Own signing CA (RSA 4096); custom one-shot boot backend; full and minimal bundles', 'Safe trial boot and rollback; the example CA key is public'], ['Kanto', 'Kernel networking options, HOME fix, auto-deployer, conservative snapshot cleanup', 'Container networking panics; a leftover snapshot broke KUKSA'], ['Our layer meta-sdv-kle', 'Six services (CAN setup, apps, uplink, OTA agent, diag agent, health check), data mount, app manifests', 'Brings the platform into the image']] }),
};
