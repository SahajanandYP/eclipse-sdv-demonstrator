// Applies the Jetson's final facts (dossier of 8 Dec 2026) to the slide sources. Run once.
const fs = require('fs');
const dir = __dirname + '/slides/';
const rd = (f) => fs.readFileSync(dir + f, 'utf8');
const wr = (f, s) => fs.writeFileSync(dir + f, s);

function rep(file, pairs) {
  let s = rd(file);
  for (const [a, b] of pairs) {
    const n = s.split(a).length - 1;
    if (n !== 1) throw new Error(`${file}: expected 1 match, got ${n} for: ${a.slice(0, 70)}`);
    s = s.replace(a, () => b);
  }
  wr(file, s);
}
// replace a whole entry "  key: (pres) => ..." up to the next entry (or the closing of the module)
function entry(file, key, text) {
  let s = rd(file);
  const start = s.indexOf(`\n  ${key}: (pres)`);
  if (start < 0) throw new Error(`${file}: no entry ${key}`);
  const rest = s.slice(start + 5);
  const m = rest.match(/\n  (\/\/[^\n]*\n  )?\w+: \(pres\)|\n\};/);
  const end = start + 5 + m.index;
  s = s.slice(0, start) + '\n  ' + text.trim() + s.slice(end);
  wr(file, s);
}
function addAfter(file, key, text) { // insert a new entry after an existing one
  let s = rd(file);
  const start = s.indexOf(`\n  ${key}: (pres)`);
  const rest = s.slice(start + 5);
  const m = rest.match(/\n  (\/\/[^\n]*\n  )?\w+: \(pres\)|\n\};/);
  const end = start + 5 + m.index;
  s = s.slice(0, end) + '\n  ' + text.trim() + s.slice(end);
  wr(file, s);
}

// ---------------- use-case data ----------------
rep('ucdata.js', [
  ["['Skateboard', SKATE, 'x']", "['Skateboard', 'CAN frames 0x12910109, 0x1826FF81; steering on Modbus TCP', 'x']"],
  ["['PCAN-USB', 'PEAK adapter, CAN 500 kbit/s into the VM', 'x']", "['PCAN-USB', 'PEAK adapter, listen-only, CAN 500 kbit/s into the VM', 'x']"],
  ["['can-feeder', 'decodes with the DBC, names signals in VSS', 'b']", "['can-feeder', 'profile decodes CAN and Modbus, names signals in VSS', 'b']"],
  ["['KUKSA', 'Databroker serves VSS signals over gRPC :55555', 'e']", "['KUKSA', 'Databroker 0.4.1 serves VSS signals over gRPC :55555', 'e']"],
  ["'ID 0x12910109   500 kbit/s\\nOne status frame carries:\\n  speed, steering angle,\\n  battery state of charge, gear'", "'CAN 500 kbit/s, listen-only\\n0x12910109: speed, battery,\\n  gear, park brake\\n0x1826FF81: brake on / off\\nModbus TCP: steering angle'"],
  ["facts: 'KUKSA to local MQTT 6 to 65 ms; MQTT to cockpit 26 to 54 ms.', j: 'To confirm: phone latency',", "facts: 'Gateway: changes up to 20 per s, summary 1 per s. KUKSA to local MQTT 6 to 65 ms.', j: 'To add: phone latency',"],
  ["the skateboard sends its drive-by-wire status frame on CAN at 500 kbit/s and the PEAK adapter hands it to the vehicle. 3: our can-feeder decodes the frame with the DBC file and gives each value its standard COVESA VSS name.", "the skateboard sends its status frames on CAN at 500 kbit/s (listen-only) and the PEAK adapter hands them to the vehicle; the steering angle comes from a steering controller over Modbus TCP. 3: our can-feeder decodes them with a vehicle profile and gives each value its standard COVESA VSS name."],
  // UC2
  ["['sdv-uplink', 'connects out to the hub by itself', 'b']", "['sdv-uplink', 'connects out; persistent session, queues 2000 messages offline', 'b']"],
  ["['Hub MQTT', 'Mosquitto receives presence and data', 'e'], ['SDV API', 'tracks presence", "['Hub MQTT', 'Mosquitto: presence (Last Will) and data', 'e'], ['SDV API', 'tracks presence"],
  ["facts: 'One vehicle in the fleet so far; a second VM would appear as a second row.', j: 'To confirm: offline detection time',", "facts: 'Verified. A second vehicle is added with a provisioning script.',"],
  // UC3
  ["['Diag agent', 'sdv-diag-agent on the vehicle', 'b']", "['Diag agent', 'sdv-diag-agent: answers, raises and clears faults', 'b']"],
  ["['OpenSOVD', 'SOVD-style access, mock data today', 'e']", "['OpenSOVD', 'standard SOVD access to live data, read-only', 'e']"],
  ["\"text\": \"No vehicle CAN data\\n           for more than 2 s\" }'", "\"text\": \"No vehicle data\\n           for more than 3 s\" }'"],
  ["F-CAN-SILENT   no CAN data > 2 s", "F-CAN-SILENT   no data > 3 s"],
  ["projects: 'Kanto, KUKSA, Leda, OpenSOVD (mock data)', facts: 'Faults clear by themselves when the cause ends.', j: 'To confirm: response time',", "projects: 'Kanto, KUKSA, Leda, OpenSOVD 0.2.0', facts: 'Verified. Faults clear when the cause ends; OpenSOVD fault and version items are slow on the VM.',"],
  ["Faults are raised by the agent, for example no CAN data for more than two seconds, and clear by themselves. OpenSOVD, the Eclipse ISO 17978 project, runs as a container; today it serves mock data, and the hub proxies SOVD requests over the diagnostic channel.", "Faults are raised by the agent, for example no data for more than three seconds, and clear by themselves. OpenSOVD, the Eclipse ISO 17978 project, runs as a container. The upstream image only serves mock data, so we wrote a small Rust server on the OpenSOVD library (0.2.0) that serves the vehicle's live data read-only; its fault and version items are still slow on the VM."],
  ["['OpenSOVD', 'Standard SOVD access, mock data for now']", "['OpenSOVD', 'Standard SOVD access to live data, read-only']"],
  // UC4
  ["'vehicle-gateway : 1.1.0\\ncockpit         : 1.0.3\\nopensovd        : 0.1.1\\n(container images from the hub\\n registry)'", "'vehicle-gateway : 1.1.1\\ncockpit         : 1.0.4\\nopensovd        : 0.2.0\\ncan-feeder      : 1.0.3\\n(images from the hub registry)'"],
  ["projects: 'Symphony, hawkBit, Kanto, Velocitas', facts: 'Demonstrated with the Velocitas gateway 1.1.0 and the cockpit through Symphony.', j: 'To confirm: final app versions',", "projects: 'Symphony 0.49.4, hawkBit 1.2.1, Kanto, Velocitas', facts: 'Verified many times: cockpit, can-feeder, gateway and OpenSOVD.',"],
  // UC5
  ["['Conditions', 'Neutral, standstill, vehicle data, battery', 'b']", "['Conditions', 'Neutral, speed <= 0.2, battery >= 30 %, data present', 'b']"],
  ["['Restart', 'systemd-boot starts the new slot on trial', 'x']", "['Restart', 'one-shot boot into the new slot', 'x']"],
  ["['Health check', 'services and data must come up', 'b']", "['Health check', 'broker, MQTT, apps and data, up to 3 min', 'b']"],
  ["'Slot A  (running)   unchanged\\nSlot B  (update)    written\\n/data   containers and settings\\n        survive the update'", "'Slot A  (running)  1536 MiB\\nSlot B  (update)   1536 MiB\\n/data   6144 MiB: containers and\\n        settings survive the update\\nBundle about 172 MB (minimal)'"],
  ["'Signed bundle, verified by RAUC\\nInstall waits for safe conditions\\nOS activates only on the\\n  restart the owner chooses'", "'Signed with the project CA\\nInstall only in a safe state\\nCommands expire after 10 min\\nOS starts only on the restart\\n  the owner chooses'"],
  ["facts: 'OS update installed, slot switched and verified.', j: 'To confirm: versions and timings',", "facts: 'Verified on 2 Dec: install into the spare slot, restart on approval, new version.', j: 'To add: install timings',"],
  // UC6
  ["facts: 'Shown on 30 Nov: KUKSA failed in a test version and the vehicle returned to its previous version by itself.', j: 'To confirm: rollback time',", "facts: 'Real on 30 Nov (data broker failed); shown again on 2 Dec with a release built to fail.',"],
  ["Rollback was demonstrated on purpose with a version we knew would fail. After the restart", "Rollback happened for real on 30 November and was shown again on 2 December with a release built to fail. After the restart"],
  // UC7
  ["['Same image', 'the Leda VM on another team\\'s machine', 'e']", "['Same image', 'a fresh Leda image on another machine', 'e']"],
  ["'Vehicle id and its credentials\\nEverything else is the same image'", "'A fresh image copy, never a clone\\nOne MQTT user and hawkBit token\\n  per vehicle id (add-vehicle script)'"],
  ["facts: 'The public hub address works from any network we tried.', j: 'To confirm: test from a third network',", "facts: 'Verified on 2 Dec: same image on another machine and network, managed from the hub.',"],
  ["The public address has been used from other networks; a test from a third network with a second vehicle is still to be confirmed.", "The team verified this on 2 December."],
  // UC8
  ["['AI model', 'writes the summary in plain words', 'e']", "['LMOS agents', 'ARC agents with a local model write the summary', 'e']"],
  ["['Assistant', 'answers, never controls the vehicle', 'e']", "['Assistant', 'router, small-talk and vehicle-helper agents; read-only', 'e']"],
  ["projects: 'LMOS (agent platform)', facts: 'Summary ready in about 5 to 25 s when the model is warm; answers in 3 to 10 s.', j: 'To confirm: model and LMOS role',", "projects: 'LMOS ARC 0.235.0, local model qwen2.5:7b on Ollama', facts: 'Report in 5 to 25 s warm, answers 3 to 10 s; 20 of 20 evaluation questions pass.',"],
]);

// ---------------- our stack diagram ----------------
rep('ourstack.js', [
  ["[['Skateboard', 'APM-DBW-01', 'o'], ['PEAK PCAN-USB', 'CAN 500 kbit/s', 'o']]", "[['Skateboard', 'APM-DBW-01', 'o'], ['PEAK PCAN-USB', 'CAN, listen-only', 'o'], ['Steering', 'Modbus TCP', 'o']]"],
  ["['can-feeder', 'DBC to VSS', 'b']", "['can-feeder', 'CAN + Modbus to VSS', 'b']"],
  ["['Assistant', 'read-only Q and A', 'b']]", "['Assistant', 'read-only Q and A', 'b'], ['Ollama', 'local model', 'o']]"],
]);

// ---------------- content.js ----------------
rep('content.js', [
  // glance
  ["{ v: '9', l: 'shortlisted by our industry partner for our stack' }, { v: '8', l: 'use cases built, each with a diagram and an animation' }", "{ v: '6 of 9', l: 'shortlisted Eclipse projects are integrated; 3 are evaluation items' }, { v: '7', l: 'use cases verified, plus an AI health assistant, each with a diagram and an animation' }"],
  ["section: 'Introduction', j: 'To confirm: final numbers',", "section: 'Introduction',"],
  // use case table
  ["j: 'To confirm: final status',\n    notes: 'This is the agreed scope. The five industry use cases became seven in our plan because telemetry splits into live data and fleet management, and updates split into app update, OS update with consent and automatic rollback. We added an eighth: the AI health report and assistant. Status wording is cautious and will be finalised from the handover facts.',", "\n    notes: 'This is the agreed scope. The five industry use cases became seven in our plan because telemetry splits into live data and fleet management, and updates split into app update, OS update with consent and automatic rollback. All seven were verified by the team, the last three on 2 December; we added an eighth, the AI health report and assistant, which passed its 20 evaluation questions.',"],
  ["'Working, phone on another network'", "'Verified on the real vehicle'"],
  ["'Working with one vehicle'", "'Verified; a second vehicle is added by script'"],
  ["'Working; OpenSOVD with mock data'", "'Verified, with the AI report and OpenSOVD'"],
  ["['Remote OTA update', '4  App update without restart', 'Demonstrated']", "['Remote OTA update', '4  App update without restart', 'Verified many times']"],
  ["'Demonstrated, slot switch verified'", "'Verified on 2 Dec'"],
  ["'Demonstrated on 30 Nov'", "'Verified: real on 30 Nov, shown on 2 Dec'"],
  ["'Public address works; third-network test open'", "'Verified on 2 Dec'"],
  ["'Working, read-only'", "'Verified; 20 of 20 evaluation questions'"],
  // shortlist
  ["sub: 'Nine Eclipse projects, plus four supporting components we added', section: SEC.C, fs: 11.5, hs: 14, j: 'To confirm: status of each',", "sub: 'Six of the nine shortlisted Eclipse projects are integrated; three are evaluation items', section: SEC.C, fs: 11.5, hs: 14,"],
  ["Leda, KUKSA, Velocitas and Symphony run in our stack. COVESA VSS is the signal model used throughout. LMOS is the platform behind the AI assistant. OpenSOVD runs as a container with mock data. S-CORE and Open Vehicle API were evaluated rather than integrated. openDuT is planned for the physical phase.", "Leda, KUKSA, Velocitas, Symphony, OpenSOVD and LMOS run in our stack; OpenSOVD serves live data through a small Rust server we wrote on its library, and LMOS ARC powers the AI assistant with a local model. COVESA VSS is the signal model used throughout. S-CORE, Open Vehicle API and openDuT were not integrated; they remain evaluation items, and openDuT is the candidate for automating the physical failure tests."],
  ["items: ['Leda: vehicle OS image with A/B updates', 'KUKSA: vehicle data broker', 'COVESA VSS: standard signal names', 'Velocitas: SDK for the gateway app', 'Symphony: desired state to hawkBit', 'LMOS: platform for the AI assistant']", "items: ['Leda: vehicle OS image, A/B updates (3.2.0)', 'KUKSA 0.4.1: vehicle data broker', 'COVESA VSS: standard signal names', 'Velocitas: gateway app (1.1.1)', 'Symphony 0.49.4: desired state to hawkBit', 'OpenSOVD 0.2.0: standard diagnostics', 'LMOS ARC 0.235.0: AI assistant']"],
  ["{ h: 'Evaluated or partly used', items: ['OpenSOVD: container with mock data', 'S-CORE: evaluated, not integrated', 'Open Vehicle API: evaluated, not integrated', 'openDuT: planned for the physical phase'], accent: P.navy }", "{ h: 'Not done: evaluation items', items: ['S-CORE: in-vehicle middleware', 'Open Vehicle API: vehicle-function abstraction', 'openDuT: automated testing, planned for the failure tests', 'Zenoh and the self-update agent ship with Leda but are not used'], accent: P.navy }"],
  // layers
  ["fs: 12.5, rowH: 1.7, j: 'To confirm: versions',\n    notes: 'The lowest layers", "fs: 12.5, rowH: 1.7,\n    notes: 'The lowest layers"],
  ["'Skateboard APM-DBW-01 (CAN 500 kbit/s), PEAK PCAN-USB, laptop with VMware'", "'Skateboard APM-DBW-01 (CAN 500 kbit/s, steering on Modbus TCP), PEAK PCAN-USB listen-only, laptop with VMware'"],
  ["'Eclipse Leda (Yocto), RAUC with systemd-boot, Kanto and containerd'", "'Eclipse Leda 3.2.0 (Yocto kirkstone, kernel 5.15), RAUC with systemd-boot, Kanto; 1.5 GiB slots'"],
  ["fs: 12.5, rowH: 1.7, j: 'To confirm: versions',\n    notes: 'The data layer", "fs: 12.5, rowH: 1.7,\n    notes: 'The data layer"],
  ["'can-feeder (ours, DBC to VSS), KUKSA Databroker, COVESA VSS'", "'can-feeder 1.0.3 (ours: CAN and Modbus profile to VSS), KUKSA Databroker 0.4.1, COVESA VSS'"],
  ["'Velocitas gateway, cockpit, OpenSOVD, uplink, OTA agent, diag agent, local Mosquitto'", "'Velocitas gateway 1.1.1, cockpit 1.0.4, OpenSOVD 0.2.0, uplink, OTA agent, diag agent, health check, local Mosquitto'"],
  ["fs: 12, rowH: 1.15, j: 'To confirm: hub components',", "fs: 12, rowH: 1.15,"],
  ["'LMOS agent platform with an AI model, plus safety rules'", "'LMOS ARC 0.235.0 with qwen2.5:7b on Ollama (local), plus safety rules'"],
  ["'SDV API (FastAPI), Mosquitto, PostgreSQL, hawkBit, Symphony and bridge, registry'", "'SDV API (FastAPI), Mosquitto, PostgreSQL, hawkBit 1.2.1, Symphony 0.49.4 and bridge, registry'"],
  // maturity
  ["section: SEC.C, fs: 11.5, rowH: 0.9, j: 'To confirm: versions we run',\n    notes: 'Release facts were read", "section: SEC.C, fs: 11.5, rowH: 0.9,\n    notes: 'Release facts were read"],
  ["'Rust gRPC VSS broker with CLI and containers; Python client'", "'Rust gRPC VSS broker with CLI and containers; Python client. We run databroker 0.4.1'"],
  ["'SDKs for Python and C++, CLI, templates, vehicle-model generation'", "'SDKs for Python and C++, CLI, templates, vehicle-model generation. Our gateway is a Velocitas app (1.1.1)'"],
  ["'Yocto build setup, QEMU and Raspberry Pi images, pre-integrated SDV components'", "'Yocto build setup, QEMU and Raspberry Pi images, pre-integrated SDV components. We run our own image 3.2.0'"],
  ["section: SEC.C, fs: 11.5, rowH: 0.9, j: 'To confirm: status of each',", "section: SEC.C, fs: 11.5, rowH: 0.9,"],
  ["'Operator, runtime, router and the ARC agent framework (Kotlin)'", "'Operator, runtime, router and the ARC agent framework (Kotlin). We run ARC 0.235.0 with a local model'"],
  ["'Incubating, Apache-2.0. Check the repositories for the current release'", "'Incubating, Apache-2.0. Not integrated: evaluation item'"],
  ["'Apache-2.0. Release not confirmed on 2 Dec; proof-of-concept oriented'", "'Apache-2.0. Proof-of-concept oriented. Not integrated: evaluation item'"],
  ["'SOVD core and gateway, protocol adapters, classic diagnostic adapter'", "'SOVD core and gateway, protocol adapters. The upstream image serves mock data, so we run our own Rust server on the library (0.2.0)'"],
  ["'Test framework for ECUs on distributed real and virtual test benches'", "'Test framework for ECUs on distributed real and virtual test benches. Not integrated: candidate for the failure tests'"],
  ["section: SEC.C, fs: 11.5, rowH: 0.9, j: 'To confirm: versions we run',\n    notes: 'Kanto, hawkBit", "section: SEC.C, fs: 11.5, rowH: 0.9,\n    notes: 'Kanto, hawkBit"],
  // customise
  ["sub: 'Used as released, configured or adapted, and new code that joins the parts together', section: SEC.C, fs: 11.5, hs: 14, j: 'To confirm: final list',", "sub: 'Used as released, configured or adapted, and new code that joins the parts together', section: SEC.C, fs: 11.5, hs: 14,"],
  ["'Leda image: own boot entries, data partition, signing key', 'VSS subset for our skateboard signals', 'OpenSOVD container with a pass-through', 'Velocitas SDK used for the gateway', 'Symphony targets and providers'", "'Leda image: systemd-boot entries, 1.5 GiB slots, 6 GiB data, own signing CA', 'RAUC with a custom one-shot boot backend', 'Kanto: kernel networking options, auto-deployer', 'VSS subset for our skateboard signals', 'OpenSOVD: our own Rust server on its library'"],
  ["'can-feeder: CAN frame to VSS with a DBC'", "'can-feeder: CAN and Modbus profile engine to VSS'"],
]);

// ---------------- new slides in content.js ----------------
addAfter('content.js', 'glance', `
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
`);
addAfter('content.js', 'customize', `
  ledaChanges: (pres) => T.table(pres, { kicker: 'Scope and our stack', title: 'What we changed in Eclipse Leda', sub: 'About 13 upstream files patched and about 25 new files; the Yocto build ran 5902 tasks with 0 errors', section: SEC.C, fs: 11.5, rowH: 0.8,
    notes: 'Leda is the integration project we build on, and the changes show what it takes to make it ours. We added a generic x86 target so it boots in VMware, replaced U-Boot, which crashed the virtual machine with a triple fault, by systemd-boot, and wrote the boot entries for two slots. We enlarged the slots so a full bundle fits, replaced the public example signing authority with our own, and wrote a custom RAUC backend that boots a new slot once and only keeps it after our health check passes. We patched Kanto for networking and cleanup, and added our own layer, meta-sdv-kle, with six services.',
    head: ['Area', 'What we changed', 'Why'], widths: [2.1, 6.3, 3.93],
    rows: [['Build', 'Own kas file for genericx86-64; build disk on a loop-mounted image; cache kept', 'Leda only built for QEMU; the Jetson disk was too small'], ['Boot', 'systemd-boot instead of U-Boot; two boot entries, slot A and slot B', 'U-Boot caused a CPU triple fault in the VM'], ['Partitions', 'Two root slots of 1536 MiB, data partition of 6144 MiB', 'A full bundle did not fit the old slots; apps ran out of space'], ['RAUC', 'Own signing CA (RSA 4096); custom one-shot boot backend; full and minimal bundles', 'Safe trial boot and rollback; the example CA key is public'], ['Kanto', 'Kernel networking options, HOME fix, auto-deployer, conservative snapshot cleanup', 'Container networking panics; a leftover snapshot broke KUKSA'], ['Our layer meta-sdv-kle', 'Six services (CAN setup, apps, uplink, OTA agent, diag agent, health check), data mount, app manifests', 'Brings the platform into the image']] }),
`);

// ---------------- content2.js ----------------
entry('content2.js', 'hardware', `
  hardware: (pres) => T.cols(pres, { kicker: 'Engineering', title: 'Hardware platform', sub: 'What we used, and what is only our own validation setup', section: SE, fs: 11.5, hs: 14,
    notes: 'The vehicle side is a Leda 3.2.0 image in a VMware virtual machine on a Windows laptop. The PEAK PCAN-USB adapter is passed into the VM and listens to the CAN bus of the drive-by-wire skateboard; the steering angle comes from a separate controller over Modbus TCP, which we only read. The hub is an NVIDIA Jetson AGX Orin running Docker Compose and, as host processes, the local model and the agents. Leda documents QEMU and Raspberry Pi targets; the Jetson is our hub and build machine, not a documented Leda target. Clients are ordinary phones and browsers.',
    cards: [
      { h: 'Vehicle side', items: ['Laptop with VMware (Windows host)', 'Eclipse Leda 3.2.0: x86-64 VM, kernel 5.15, about 4 GB memory', 'PEAK PCAN-USB, listen-only, passed into the VM', 'Skateboard APM-DBW-01: CAN at 500 kbit/s', 'Steering controller read over Modbus TCP (read only)'], foot: 'Vehicle id: APM-DBW-01' },
      { h: 'Hub', items: ['NVIDIA Jetson AGX Orin (ARM64, Ubuntu)', 'Docker Compose: API, Mosquitto, PostgreSQL, hawkBit, Symphony, registry, Caddy', 'Ollama with qwen2.5:7b and the LMOS agents (host processes)', 'Public HTTPS address through Tailscale Funnel', 'Also the Yocto build machine'], foot: 'Not a documented Leda target' },
      { h: 'People and networks', items: ['Phone and browser on any network', 'Vehicle, hub and phone can each be on a different network', 'The college Wi-Fi blocks Tailscale: a phone hotspot is used', 'No LAN dependency'], foot: 'Internet only' },
    ] }),
`);
entry('content2.js', 'dependencies', `
  dependencies: (pres) => T.table(pres, { kicker: 'Engineering', title: 'Dependencies across components', sub: 'What each part needs, and what happens when it stops', section: SE, fs: 12, rowH: 0.7,
    notes: 'The data chain is linear: skateboard, CAN adapter and steering controller, can-feeder, KUKSA, gateway, uplink, hub. Each stage has a failure that is detected and shown. The real bus wins while it delivers frames; with no source at all the vehicle raises F-CAN-SILENT after three seconds and the owner app hides the readings. If the steering controller stops answering only the steering stops updating. KUKSA or an app going down raises a fault; a crashed app is not yet restarted while the system runs, which is a known gap. Updates depend on the hub; the vehicle keeps running without it and queues up to 2000 messages.',
    head: ['Component', 'Needs', 'If it stops'], widths: [2.6, 4.0, 5.73],
    rows: [['can-feeder', 'PCAN adapter, vehicle profile, KUKSA', 'No source: F-CAN-SILENT after 3 s; readings hidden in the app'], ['Modbus steering', 'Steering controller on the network', 'Only steering stops updating; stale value not yet flagged (known gap)'], ['KUKSA Databroker', 'Leda, Kanto', 'Fault F-KUKSA-DOWN; the update health check would fail'], ['Vehicle apps', 'Kanto, KUKSA', 'Fault F-APP-DOWN within 10 s; not restarted at runtime (known gap)'], ['sdv-uplink', 'Local Mosquitto, the internet', 'Hub shows offline; the vehicle queues 2000 messages and reconnects'], ['hub API and hawkBit', 'Docker, PostgreSQL, Caddy', 'No data or offers; the vehicle keeps its current software'], ['RAUC and systemd-boot', 'Two system slots', 'Failed update: automatic return to the previous slot']] }),
`);
entry('content2.js', 'security', `
  security: (pres) => T.cols(pres, { kicker: 'Engineering', title: 'Security and update-safety controls', sub: 'What protects the vehicle, the owner and the update path', section: SE, fs: 11.5, hs: 14,
    notes: 'Four groups of controls, all in place today. Updates are signed by our own authority, because the public example key of Leda is public, and verified before anything is written. The network exposes only four path groups and the vehicle connects out. Accounts are scoped on the server for every request, and staff accounts are refused from the internet. The bus is listen-only, there is no Modbus write code, the AI is read-only, and no remote actuation exists. This is a demonstrator, not a production-grade system; the next slide lists the open gaps.',
    cards: [
      { h: 'Update integrity', items: ['Bundles signed by our own CA (RSA 4096)', 'The public Leda example CA was replaced', 'RAUC verifies before anything is written', 'Install only after consent, in a safe state'] },
      { h: 'Network', items: ['Vehicle connects out only; TLS on the public path', 'Per-vehicle MQTT user, restricted to its own topics', 'Caddy exposes four path groups; all else is 404', 'Admin interfaces stay on the Jetson'] },
      { h: 'Accounts', items: ['bcrypt passwords, tokens tied to the password', 'Owner data scoped on the server, per request', 'Staff accounts refused from the internet', 'One-time codes with expiry and attempt limit'] },
      { h: 'Read-only by design', items: ['CAN is listen-only; no Modbus write code', 'AI tools are read-only and ticket-bound', 'Rules decide status, not the AI', 'No remote actuation exists'] },
    ] }),
`);
addAfter('content2.js', 'security', `
  secGaps: (pres) => T.table(pres, { kicker: 'Engineering', title: 'Security gaps we know, and the fix for each', sub: 'A demonstrator is not production-grade; these are the first things to harden', section: SE, fs: 12, rowH: 0.7,
    notes: 'We list the gaps ourselves. The registry image list is public, app images are not signed, and the signing keys live on the Jetson, so whoever controls the Jetson can sign updates; the fix is an offline authority or a hardware token. The Jetson accepts SSH with a password on the hotspot. The vehicle allows root password login and the cockpit web view has no login. There is no audit log and no secure boot. None of these is hidden from our industry partner.',
    head: ['Gap', 'Risk', 'Fix'], widths: [4.1, 4.0, 4.23],
    rows: [['Registry image list is public', 'App names and code can be read (no secrets in images)', 'Pull credential per vehicle, hide the listing'], ['App images and manifests are not signed', 'A compromised hub could ship code the vehicle runs', 'Sign images, pin digests'], ['Signing keys live on the Jetson', 'Whoever controls the Jetson can sign updates', 'Offline CA, hardware token'], ['Jetson accepts SSH with a password', 'Takeover of the hub', 'Key-only SSH, strong password, firewall'], ['Vehicle root password login; cockpit web view without login', 'Local-network takeover of the VM', 'Per-vehicle keys, fewer privileges, loopback only'], ['No audit log, no secure boot or disk encryption', 'Slow detection; physical access', 'Central logs, enable on the vehicle computer']] }),
`);
entry('content2.js', 'failures', `
  failures: (pres) => T.cols(pres, { kicker: 'Engineering', title: 'Failure cases and how the system reacts', sub: 'Five cases from the scope: designed and partly seen for real, physical tests are the next phase', section: SE, fs: 10.5, hs: 13,
    notes: 'Five scenarios. CAN silent: no summary for three seconds raises F-CAN-SILENT, the source becomes none and the owner app hides the readings. Low battery: below fifteen percent raises F-BATT-LOW, and an OS update waits below thirty percent. Hub restart: the vehicle keeps a persistent session, queues up to 2000 messages and reconnects by itself, and the hub restores active faults from its database. Container crash: F-APP-DOWN is raised within ten seconds and the health report names the app; restarting a crashed app at runtime is a known gap. Bad update: the health check fails and the old slot starts again, which happened for real on 30 November. Physical failure injection has not been run yet.',
    cards: [
      { h: 'CAN silent', items: ['No summary for over 3 s', 'F-CAN-SILENT, source none', 'Readings hidden, banner "problem"', 'Updates blocked; clears when data returns'] },
      { h: 'Low battery', items: ['Below 15 % with a live source', 'F-BATT-LOW (warning)', 'OS update waits below 30 %', 'Owner is told why it waits'] },
      { h: 'Hub restart', items: ['Persistent session, Last Will', 'Queues up to 2000 messages', 'Reconnects by itself', 'Active faults restored from the database'] },
      { h: 'Container crash', items: ['F-APP-DOWN within 10 s', 'Health report names the app', 'Not restarted at runtime: known gap', 'Cleared when it runs again'] },
      { h: 'Bad update', items: ['Health check: broker, MQTT, apps, data', 'Failure: old slot starts again', 'Reported as rolled back', 'Seen for real on 30 Nov'] },
    ] }),
`);
addAfter('content2.js', 'failures', `
  failTests: (pres) => T.table(pres, { kicker: 'Engineering', title: 'Test plan for the physical phase', sub: 'Each case becomes a repeatable experiment; openDuT is the candidate to automate them', section: SE, fs: 12, rowH: 0.7,
    notes: 'These tests are written but not yet run on the physical system. Each has a stimulus and a pass criterion, so a run produces evidence, and failures feed the residual risk register. Examples: unplug the CAN adapter and expect F-CAN-SILENT within three seconds, stop Tailscale for five minutes and expect the vehicle to show offline and reconnect on its own, kill an app and expect F-APP-DOWN within ten seconds, alter a byte of a bundle and expect the checksum to fail, build a release with the fault flag and expect the rollback, and cut the power during an install and expect the old system to boot.',
    head: ['Test', 'Stimulus', 'Pass criteria'], widths: [2.7, 4.2, 5.43],
    rows: [['T1 CAN silent', 'Unplug the adapter, or simulator can_silent', 'F-CAN-SILENT within 3 s; banner problem; clears within 5 s of return'], ['T3c Path loss', 'Stop Tailscale for 5 minutes', 'Vehicle offline in the hub; cockpit unaffected; reconnects on its own'], ['T4 Container crash', 'Stop or kill one app', 'F-APP-DOWN within 10 s; health report names it'], ['T5a/b Bad bundle', 'Alter a byte, or sign with another key', 'Checksum or signature rejected; nothing installed'], ['T5c Broken release', 'Build with the fault flag', 'Health check fails; automatic rollback; hawkBit shows failure'], ['T5e Power cut', 'Remove power while writing the spare slot', 'Old system boots; the update can be retried']] }),
`);
entry('content2.js', 'gaps', `
  gaps: (pres) => T.cols(pres, { kicker: 'Engineering', title: 'Known gaps, stated honestly', sub: 'What is not finished or not yet proven', section: SE, fs: 11.5, hs: 14,
    notes: 'We prefer to be clear about the gaps. On the real bus we measured a delay of several seconds between a shift on the skateboard and the value in KUKSA on 1 December; the rest of the chain is fast, and the likely cause is the CAN wiring, termination or the missing acknowledgement in listen-only mode, which is not proven and is to be re-checked on image 3.2.0. The hub is one Jetson on one hotspot with no backup and some services start by hand after a reboot. Some signals are unverified: the park brake, and the accelerator frame has not been identified. Three Eclipse projects and the physical failure tests are not done.',
    cards: [
      { h: 'Real CAN delay', items: ['1 Dec: a shift reached KUKSA after 3.9 to 6.8 s', 'Rest of the chain is fast', 'Likely wiring, termination or acknowledgement; not proven', 'To re-check on image 3.2.0'], foot: 'Next: measure the bus resistance' },
      { h: 'Platform', items: ['Hub is one Jetson on one hotspot', 'No backups yet', 'Assistant, Funnel and console start by hand', 'A crashed app is not restarted at runtime'] },
      { h: 'Data quality', items: ['Park brake unverified', 'Accelerator frame unidentified; throttle not available', 'Brake is on or off, not a pedal position', 'Hub latency figure unreliable'] },
      { h: 'Not done', items: ['S-CORE, Open Vehicle API, openDuT', 'Physical failure injection', 'More than one vehicle at once', 'Long-duration and load runs'] },
    ] }),
`);
rep('content2.js', [
  ["section: SF, j: 'To confirm with the team',", "section: SF,"],
  ["section: SF, fs: 11.5, j: 'To confirm: demo script',", "section: SF, fs: 11.5,"],
]);
entry('content2.js', 'results', `
  results: (pres) => T.stats(pres, { kicker: 'Our setup and results', title: 'Results in numbers', sub: 'What was built and verified, and what we measured', section: SF, j: 'To add: timings from a fresh run on 3.2.0', h: 2.3,
    notes: 'Seven use cases were verified by the team, three of them on 2 December. The Yocto build ran 5902 tasks with no errors. The gateway sends changed signals up to twenty times a second and a full summary every second. The assistant passed all 20 evaluation questions, and the OpenSOVD server has 23 automated checks. The latency figures are our own measurements; the delay on the real bus, 3.9 to 6.8 seconds, is the main open finding and sits before KUKSA. Install, rollback and phone latency timings are still to be measured on a fresh end-to-end run of image 3.2.0.',
    stats: [{ v: '7 of 7', l: 'use cases verified, plus the AI health assistant' }, { v: '0 errors', l: 'Yocto build of 5902 tasks and 2750 recipes' }, { v: '20 of 20', l: 'assistant evaluation questions pass; OpenSOVD has 23 automated checks' }, { v: '20 per s', l: 'gateway sends changed signals up to 20 times a second, a full summary every second', size: 30 }],
    body: 'Measured: KUKSA to the local MQTT broker 6 to 65 ms; MQTT to the cockpit 26 to 54 ms. The delay seen on the real CAN bus (3.9 to 6.8 s) appears before the data reaches KUKSA, so we are looking at the bus (wiring, termination, acknowledgement) rather than at the Eclipse software. The local model, qwen2.5:7b, answers at about 22 tokens per second.' }),
`);
addAfter('content2.js', 'videos', `
  challenges: (pres) => T.cols(pres, { kicker: 'What we learnt', title: 'Challenges that shaped the design', sub: 'Five problems, what caused them and what we changed', section: SG, fs: 10.5, hs: 13,
    notes: 'These are our five best stories. The architecture reset: we judged our first design obsolete and restarted with official Eclipse projects. U-Boot: the virtual machine crashed with a CPU triple fault, so we moved to systemd-boot and wrote a one-shot boot switch. The real rollback on 30 November: a leftover container snapshot stopped KUKSA, the health check noticed and the vehicle went back to the old version by itself, and we made the cleanup conservative. The wrong brake frame: notes about the frames were wrong, a physical test showed it, and the mapping was corrected and the bad version marked superseded. The AI safety net: the assistant once called an offline vehicle healthy and showed finished events as current, so fixed rules now guard the status.',
    cards: [
      { h: 'Architecture reset', items: ['First design treated the Jetson as the vehicle', 'Judged obsolete in September', 'Restarted with official Eclipse projects'] },
      { h: 'U-Boot crash', items: ['VM died with a CPU triple fault', 'Moved to systemd-boot', 'Wrote a one-shot boot switch for A/B'] },
      { h: 'A real rollback', items: ['30 Nov: a leftover snapshot stopped KUKSA', 'Health check failed, old slot returned', 'Cleanup made conservative'] },
      { h: 'Wrong brake frame', items: ['Brake was always 49 %', 'Frame notes were wrong', 'Physical test found it; mapping fixed'] },
      { h: 'AI too confident', items: ['Offline vehicle called healthy', 'Finished events shown as current', 'Fixed rules now guard the status'] },
    ] }),
`);
entry('content2.js', 'conclusion', `
  conclusion: (pres) => T.cols(pres, { kicker: 'What we learnt', title: 'Conclusion', sub: 'What we set out to show, and how far we got', section: SG, fs: 12, hs: 15,
    notes: 'We set out to show that an Eclipse SDV stack can provide a connected-vehicle service end to end on open source. All seven use cases were verified, with real vehicle signals from the skateboard, and we added an AI health assistant. Six of the nine shortlisted Eclipse projects are integrated; S-CORE, Open Vehicle API and openDuT are evaluation items. The remaining gaps are stated plainly: the real CAN delay and the physical failure tests.',
    cards: [
      { h: 'What we set out to do', items: ['Run a full vehicle service chain on open-source Eclipse SDV parts', 'Use the internet only, with no LAN dependency', 'Keep the owner in control of every update'] },
      { h: 'What we delivered', items: ['Seven use cases verified on a real skateboard signal chain', 'Six of nine shortlisted Eclipse projects integrated, plus Kanto, hawkBit, Mosquitto and RAUC', 'A real rollback and a consent-based OS update', 'Owner app and an AI health assistant'], accent: P.tealD, fill: P.tealL, line: P.teal, lineW: 2 },
      { h: 'What remains', items: ['Find the cause of the real CAN delay', 'Run the physical failure tests', 'S-CORE, Open Vehicle API and openDuT', 'Backups, autostart and a hardened hub'] },
    ] }),
`);
entry('content2.js', 'learnt', `
  learnt: (pres) => T.cols(pres, { kicker: 'What we learnt', title: 'What we learnt', sub: 'Technical lessons from the incidents, and project lessons', section: SG, fs: 12, hs: 15, j: 'To add: the team\\'s own lessons',
    notes: 'Each technical lesson comes from something that really went wrong: a wrong brake frame taught us to verify every signal against a physical action; duplicate containers taught us never to act on a failed listing; the 30 November rollback taught us that the rollback path works but cleanup must be conservative; and the AI taught us that a model needs data labelled for what it is. The team can add its own lessons here.',
    cards: [
      { h: 'Technical', items: ['Verify every signal against a physical action', 'Never act on a failed listing', 'Run an update end to end before a demo', 'Rollback works; cleanup must be conservative', 'An AI needs data labelled for what it is'] },
      { h: 'Project', items: ['Agree the interfaces before building the parts', 'Change one layer at a time', 'Write down what is proven and what is not', 'Let the owner decide, then make it easy to decide'] },
      { h: 'Team', items: ['To be added by the team', 'Personal lessons and what we would do differently'], accent: P.warnText, fill: P.amberL, line: P.amber },
    ] }),
`);
entry('content2.js', 'roadmap', `
  roadmap: (pres) => T.cols(pres, { kicker: 'What we learnt', title: 'Limits and roadmap', sub: 'From a demonstrator towards the physical-vehicle phase', section: SG, fs: 12, hs: 15,
    notes: 'Now: seven use cases verified on the demonstrator. Next: run the physical failure tests, fix the residual risks, add backups and autostart, and hide the registry listing. Later: move the hub to a cloud host with keys on a hardware token, roll out to more than one vehicle, evaluate Open Vehicle API, S-CORE and openDuT, and only then consider actuation, and only with a safety concept owned by the vehicle safety lead.',
    cards: [
      { h: 'Now', items: ['Seven use cases verified', 'Real skateboard signals in the vehicle', 'Owner and fleet apps, AI assistant', 'Known gaps documented'], accent: P.tealD, fill: P.tealL, line: P.teal, lineW: 2 },
      { h: 'Next', items: ['Physical failure tests', 'Fix the residual risks, find the CAN delay', 'Backups and autostart', 'Hide the registry listing'] },
      { h: 'Later', items: ['Hub on a cloud host, keys on a hardware token', 'Staged rollout to more than one vehicle', 'Evaluate Open Vehicle API, S-CORE, openDuT', 'Actuation only with a safety concept'] },
    ] }),
`);
entry('content2.js', 'handover', `
  handover: (pres) => T.cols(pres, { kicker: 'What we learnt', title: 'Handover: what our industry partner receives', sub: 'Everything needed to run, understand and extend the demonstrator', section: SG, fs: 12, hs: 15,
    notes: 'The handover contains the fifteen chapters and appendix that explain the system, the vehicle image and signed update bundles to run it, the hub, the apps and the test material. Nothing in the handover contains secrets: keys and passwords are handed over separately.',
    cards: [
      { h: 'Documents', items: ['15-chapter handover set and appendix', 'Architecture, contracts and CAN profiles', 'Failure cases and the physical test plan', 'Operations runbook and this presentation'] },
      { h: 'Software', items: ['Leda 3.2.0 image (VMware disk) and the minimal signed update bundle, with checksums and a setup guide', 'Hub services and configuration', 'Vehicle apps, agents and the OpenSOVD server', 'Fleet console and the owner app 1.1.0'] },
      { h: 'Handled separately', items: ['Keys and passwords', 'Hub and vehicle secrets', 'Account creation'], accent: P.warnText, fill: P.amberL, line: P.amber },
    ] }),
`);
// remove the remaining resolved tags in content2
let c2 = rd('content2.js');
c2 = c2.replace(", j: 'To confirm: proof for each step',", ",").replace(", j: 'To confirm: pipeline details',", ",");
wr('content2.js', c2);
console.log('facts applied');
