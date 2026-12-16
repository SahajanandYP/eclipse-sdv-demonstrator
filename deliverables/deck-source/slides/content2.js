// Sections E (engineering), F (setup and results), G (close)
const { P, FONT, FONTB, slide, text, box, arrow, jTag } = require('../lib');
const T = require('./tpl');

const SE = 'Engineering', SF = 'Our setup and results', SG = 'What we learnt';

module.exports = {
  hardware: (pres) => T.cols(pres, { kicker: 'Engineering', title: 'Hardware platform', sub: 'What we used, and what is only our own validation setup', section: SE, fs: 11.5, hs: 14,
    notes: 'The vehicle side is a Leda 3.2.0 image in a VMware virtual machine on a Windows laptop. The PEAK PCAN-USB adapter is passed into the VM and listens to the CAN bus of the drive-by-wire skateboard; the steering angle comes from a separate controller over Modbus TCP, which we only read. The hub is an NVIDIA Jetson AGX Orin running Docker Compose and, as host processes, the local model and the agents. Leda documents QEMU and Raspberry Pi targets; the Jetson is our hub and build machine, not a documented Leda target. Clients are ordinary phones and browsers.',
    cards: [
      { h: 'Vehicle side', items: ['Laptop with VMware (Windows host)', 'Eclipse Leda 3.2.0: x86-64 VM, kernel 5.15, about 4 GB memory', 'PEAK PCAN-USB, listen-only, passed into the VM', 'Skateboard APM-DBW-01: CAN at 500 kbit/s', 'Steering controller read over Modbus TCP (read only)'], foot: 'Vehicle id: APM-DBW-01' },
      { h: 'Hub', items: ['NVIDIA Jetson AGX Orin (ARM64, Ubuntu)', 'Docker Compose: API, Mosquitto, PostgreSQL, hawkBit, Symphony, registry, Caddy', 'Ollama with qwen2.5:7b and the LMOS agents (host processes)', 'Public HTTPS address through Tailscale Funnel', 'Also the Yocto build machine'], foot: 'Not a documented Leda target' },
      { h: 'People and networks', items: ['Phone and browser on any network', 'Vehicle, hub and phone can each be on a different network', 'The college Wi-Fi blocks Tailscale: a phone hotspot is used', 'No LAN dependency'], foot: 'Internet only' },
    ] }),
  dependencies: (pres) => T.table(pres, { kicker: 'Engineering', title: 'Dependencies across components', sub: 'What each part needs, and what happens when it stops', section: SE, fs: 12, rowH: 0.7,
    notes: 'The data chain is linear: skateboard, CAN adapter and steering controller, can-feeder, KUKSA, gateway, uplink, hub. Each stage has a failure that is detected and shown. The real bus wins while it delivers frames; with no source at all the vehicle raises F-CAN-SILENT after three seconds and the owner app hides the readings. If the steering controller stops answering only the steering stops updating. KUKSA or an app going down raises a fault; a crashed app is not yet restarted while the system runs, which is a known gap. Updates depend on the hub; the vehicle keeps running without it and queues up to 2000 messages.',
    head: ['Component', 'Needs', 'If it stops'], widths: [2.6, 4.0, 5.73],
    rows: [['can-feeder', 'PCAN adapter, vehicle profile, KUKSA', 'No source: F-CAN-SILENT after 3 s; readings hidden in the app'], ['Modbus steering', 'Steering controller on the network', 'Only steering stops updating; stale value not yet flagged (known gap)'], ['KUKSA Databroker', 'Leda, Kanto', 'Fault F-KUKSA-DOWN; the update health check would fail'], ['Vehicle apps', 'Kanto, KUKSA', 'Fault F-APP-DOWN within 10 s; not restarted at runtime (known gap)'], ['sdv-uplink', 'Local Mosquitto, the internet', 'Hub shows offline; the vehicle queues 2000 messages and reconnects'], ['hub API and hawkBit', 'Docker, PostgreSQL, Caddy', 'No data or offers; the vehicle keeps its current software'], ['RAUC and systemd-boot', 'Two system slots', 'Failed update: automatic return to the previous slot']] }),
  integration: (pres) => T.steps(pres, { kicker: 'Engineering', title: 'Integration flow: how the pieces came together', sub: 'Each step was proven before the next one started', section: SE, fs: 11,
    notes: 'We built the system in layers. First the operating system image, then the container runtime and services, then the data spine from CAN to KUKSA, then the uplink, then the hub, then updates, then the apps and the AI. Each step ended with something that could be shown working, so a problem was always in the newest layer.',
    steps: [
      { h: 'Image', b: 'Leda built with Yocto from the cache; custom boot entries and a data partition', proof: 'VM boots, A/B slots visible', org: 'e' },
      { h: 'Runtime', b: 'Kanto containers and system services start', proof: 'Containers running', org: 'e' },
      { h: 'Data spine', b: 'CAN to can-feeder to KUKSA with VSS names', proof: 'Speed and steering in KUKSA', org: 'b' },
      { h: 'Uplink', b: 'Gateway, local MQTT and uplink call out to the hub', proof: 'Vehicle online in the hub', org: 'b' },
      { h: 'Hub', b: 'API, Mosquitto, PostgreSQL, hawkBit behind one public address', proof: 'Phone on another network sees data', org: 'b' },
      { h: 'Updates', b: 'hawkBit, RAUC, consent rules, rollback', proof: 'OS update and rollback shown', org: 'e' },
      { h: 'Apps and AI', b: 'Owner app, fleet apps, health report, assistant', proof: 'Owner signs in and sees own vehicle', org: 'b' },
    ] }),
  devflow: (pres) => T.steps(pres, { kicker: 'Engineering', title: 'Development and validation flow', sub: 'How a change gets from code to the vehicle, and how we checked it', section: SE, fs: 11,
    notes: 'Operating system changes go through a Yocto build to a disk image and signed RAUC bundles, which hawkBit offers to the vehicle. App changes are built as container images, pushed to our registry and rolled out by Symphony and hawkBit. Validation happens at several levels: tests of the apps against a mock hub, health checks on the vehicle after every update, and the failure scenarios.',
    steps: [
      { h: 'Change', b: 'Code or image recipe changes in the project folder', org: 'b' },
      { h: 'Build', b: 'Yocto cache build for the OS; container build for apps', proof: 'Image and signed bundles', org: 'x' },
      { h: 'Publish', b: 'Bundles to hawkBit, images to the registry', proof: 'Visible in hawkBit', org: 'e' },
      { h: 'Offer', b: 'Symphony and hawkBit offer it to the vehicle', org: 'e' },
      { h: 'Consent', b: 'The owner agrees in the app', org: 'b' },
      { h: 'Install', b: 'Container swap, or A/B install and restart', proof: 'Rollback if checks fail', org: 'x' },
      { h: 'Verify', b: 'Health check and status in hawkBit and app', proof: 'Version shown', org: 'b' },
    ], foot: 'Also validated: app tests against a mock hub, plus the five failure scenarios on the next slides.' }),
  security: (pres) => T.cols(pres, { kicker: 'Engineering', title: 'Security and update-safety controls', sub: 'What protects the vehicle, the owner and the update path', section: SE, fs: 11.5, hs: 14,
    notes: 'Four groups of controls, all in place today. Updates are signed by our own authority, because the public example key of Leda is public, and verified before anything is written. The network exposes only four path groups and the vehicle connects out. Accounts are scoped on the server for every request, and staff accounts are refused from the internet. The bus is listen-only, there is no Modbus write code, the AI is read-only, and no remote actuation exists. This is a demonstrator, not a production-grade system; the next slide lists the open gaps.',
    cards: [
      { h: 'Update integrity', items: ['Bundles signed by our own CA (RSA 4096)', 'The public Leda example CA was replaced', 'RAUC verifies before anything is written', 'Install only after consent, in a safe state'] },
      { h: 'Network', items: ['Vehicle connects out only; TLS on the public path', 'Per-vehicle MQTT user, restricted to its own topics', 'Caddy exposes four path groups; all else is 404', 'Admin interfaces stay on the Jetson'] },
      { h: 'Accounts', items: ['bcrypt passwords, tokens tied to the password', 'Owner data scoped on the server, per request', 'Staff accounts refused from the internet', 'One-time codes with expiry and attempt limit'] },
      { h: 'Read-only by design', items: ['CAN is listen-only; no Modbus write code', 'AI tools are read-only and ticket-bound', 'Rules decide status, not the AI', 'No remote actuation exists'] },
    ] }),
  secGaps: (pres) => T.table(pres, { kicker: 'Engineering', title: 'Security gaps we know, and the fix for each', sub: 'A demonstrator is not production-grade; these are the first things to harden', section: SE, fs: 12, rowH: 0.7,
    notes: 'We list the gaps ourselves. The registry image list is public, app images are not signed, and the signing keys live on the Jetson, so whoever controls the Jetson can sign updates; the fix is an offline authority or a hardware token. The Jetson accepts SSH with a password on the hotspot. The vehicle allows root password login and the cockpit web view has no login. There is no audit log and no secure boot. None of these is hidden from our industry partner.',
    head: ['Gap', 'Risk', 'Fix'], widths: [4.1, 4.0, 4.23],
    rows: [['Registry image list is public', 'App names and code can be read (no secrets in images)', 'Pull credential per vehicle, hide the listing'], ['App images and manifests are not signed', 'A compromised hub could ship code the vehicle runs', 'Sign images, pin digests'], ['Signing keys live on the Jetson', 'Whoever controls the Jetson can sign updates', 'Offline CA, hardware token'], ['Jetson accepts SSH with a password', 'Takeover of the hub', 'Key-only SSH, strong password, firewall'], ['Vehicle root password login; cockpit web view without login', 'Local-network takeover of the VM', 'Per-vehicle keys, fewer privileges, loopback only'], ['No audit log, no secure boot or disk encryption', 'Slow detection; physical access', 'Central logs, enable on the vehicle computer']] }),
  failures: (pres) => T.cols(pres, { kicker: 'Engineering', title: 'Failure cases and how the system reacts', sub: 'Five cases from the scope: designed and partly seen for real, physical tests are the next phase', section: SE, fs: 10.5, hs: 13,
    notes: 'Five scenarios. CAN silent: no summary for three seconds raises F-CAN-SILENT, the source becomes none and the owner app hides the readings. Low battery: below fifteen percent raises F-BATT-LOW, and an OS update waits below thirty percent. Hub restart: the vehicle keeps a persistent session, queues up to 2000 messages and reconnects by itself, and the hub restores active faults from its database. Container crash: F-APP-DOWN is raised within ten seconds and the health report names the app; restarting a crashed app at runtime is a known gap. Bad update: the health check fails and the old slot starts again, which happened for real on 30 November. Physical failure injection has not been run yet.',
    cards: [
      { h: 'CAN silent', items: ['No summary for over 3 s', 'F-CAN-SILENT, source none', 'Readings hidden, banner "problem"', 'Updates blocked; clears when data returns'] },
      { h: 'Low battery', items: ['Below 15 % with a live source', 'F-BATT-LOW (warning)', 'OS update waits below 30 %', 'Owner is told why it waits'] },
      { h: 'Hub restart', items: ['Persistent session, Last Will', 'Queues up to 2000 messages', 'Reconnects by itself', 'Active faults restored from the database'] },
      { h: 'Container crash', items: ['F-APP-DOWN within 10 s', 'Health report names the app', 'Not restarted at runtime: known gap', 'Cleared when it runs again'] },
      { h: 'Bad update', items: ['Health check: broker, MQTT, apps, data', 'Failure: old slot starts again', 'Reported as rolled back', 'Seen for real on 30 Nov'] },
    ] }),
  failTests: (pres) => T.table(pres, { kicker: 'Engineering', title: 'Test plan for the physical phase', sub: 'Each case becomes a repeatable experiment; openDuT is the candidate to automate them', section: SE, fs: 12, rowH: 0.7,
    notes: 'These tests are written but not yet run on the physical system. Each has a stimulus and a pass criterion, so a run produces evidence, and failures feed the residual risk register. Examples: unplug the CAN adapter and expect F-CAN-SILENT within three seconds, stop Tailscale for five minutes and expect the vehicle to show offline and reconnect on its own, kill an app and expect F-APP-DOWN within ten seconds, alter a byte of a bundle and expect the checksum to fail, build a release with the fault flag and expect the rollback, and cut the power during an install and expect the old system to boot.',
    head: ['Test', 'Stimulus', 'Pass criteria'], widths: [2.7, 4.2, 5.43],
    rows: [['T1 CAN silent', 'Unplug the adapter, or simulator can_silent', 'F-CAN-SILENT within 3 s; banner problem; clears within 5 s of return'], ['T3c Path loss', 'Stop Tailscale for 5 minutes', 'Vehicle offline in the hub; cockpit unaffected; reconnects on its own'], ['T4 Container crash', 'Stop or kill one app', 'F-APP-DOWN within 10 s; health report names it'], ['T5a/b Bad bundle', 'Alter a byte, or sign with another key', 'Checksum or signature rejected; nothing installed'], ['T5c Broken release', 'Build with the fault flag', 'Health check fails; automatic rollback; hawkBit shows failure'], ['T5e Power cut', 'Remove power while writing the spare slot', 'Old system boots; the update can be retried']] }),
  gaps: (pres) => T.cols(pres, { kicker: 'Engineering', title: 'Known gaps, stated honestly', sub: 'What is not finished or not yet proven', section: SE, fs: 11.5, hs: 14,
    notes: 'We prefer to be clear about the gaps. On the real bus we measured a delay of several seconds between a shift on the skateboard and the value in KUKSA on 1 December; the rest of the chain is fast, and the likely cause is the CAN wiring, termination or the missing acknowledgement in listen-only mode, which is not proven and is to be re-checked on image 3.2.0. The hub is one Jetson on one hotspot with no backup and some services start by hand after a reboot. Some signals are unverified: the park brake, and the accelerator frame has not been identified. Three Eclipse projects and the physical failure tests are not done.',
    cards: [
      { h: 'Real CAN delay', items: ['1 Dec: a shift reached KUKSA after 3.9 to 6.8 s', 'Rest of the chain is fast', 'Likely wiring, termination or acknowledgement; not proven', 'To re-check on image 3.2.0'], foot: 'Next: measure the bus resistance' },
      { h: 'Platform', items: ['Hub is one Jetson on one hotspot', 'No backups yet', 'Assistant, Funnel and console start by hand', 'A crashed app is not restarted at runtime'] },
      { h: 'Data quality', items: ['Park brake unverified', 'Accelerator frame unidentified; throttle not available', 'Brake is on or off, not a pedal position', 'Hub latency figure unreliable'] },
      { h: 'Not done', items: ['S-CORE, Open Vehicle API, openDuT', 'Physical failure injection', 'More than one vehicle at once', 'Long-duration and load runs'] },
    ] }),
  // ---------------- Section F ----------------
  whySetup: (pres) => T.qa(pres, { kicker: 'Our setup and results', title: 'Why we built it this way', sub: 'The choices behind the setup', section: SF,
    notes: 'Each choice answers a constraint we had. A VM instead of vehicle hardware keeps the demonstration reproducible and safe. The Jetson is a strong, always-on machine we already had. Internet only because the college network blocks direct access and real vehicles are on mobile data. MQTT because it is lightweight and keeps a connection open. hawkBit with RAUC because together they give consent-based, safe updates. Owner consent because nobody wants a vehicle that updates itself while parked on a hill.',
    pairs: [
      { q: 'Why a VM and a Jetson hub?', a: 'The Leda VM is reproducible on any laptop and safe to break; the real skateboard still feeds it through CAN. The Jetson is an always-on, powerful machine for the hub, the registry and the AI service.' },
      { q: 'Why internet only?', a: 'Real vehicles are on mobile networks and the college Wi-Fi blocks direct access. One outbound connection from the vehicle works everywhere and needs no open port.' },
      { q: 'Why MQTT, hawkBit and RAUC?', a: 'MQTT is light and keeps one connection open. hawkBit manages campaigns and consent. RAUC writes the new system to a second slot, so a failed update never leaves the vehicle unusable.' },
    ] }),
  endToEnd: (pres) => T.steps(pres, { kicker: 'Our setup and results', title: 'One drive, end to end', sub: 'How the whole system behaves during a normal session', section: SF, fs: 11.5,
    notes: 'This is the story of the live demo. The vehicle powers on and appears in the fleet by itself. The skateboard moves and the owner sees the readings on a phone on another network. A fault appears and the owner reads it in plain words. An update is offered, the owner agrees when parked, it installs and the owner restarts. The vehicle checks itself and reports the new version. If something fails, it goes back by itself.',
    steps: [
      { h: 'Power on', b: 'The vehicle boots and appears in the fleet by itself', org: 'e' },
      { h: 'Drive', b: 'Speed, steering, battery and gear appear on a phone on another network', org: 'b' },
      { h: 'A warning', b: 'A fault is raised and shown as a plain sentence with advice', org: 'b' },
      { h: 'Ask', b: 'The owner asks the assistant what it means; the answer is read-only', org: 'b' },
      { h: 'Update', b: 'An update is offered; the owner picks "install when parked"', org: 'e' },
      { h: 'Restart', b: 'The owner restarts; the new system starts on trial', org: 'x' },
      { h: 'Verify', b: 'Checks pass and the new version is shown, or the vehicle goes back by itself', org: 'b' },
    ] }),
  results: (pres) => T.stats(pres, { kicker: 'Our setup and results', title: 'Results in numbers', sub: 'What was built and verified, and what we measured', section: SF, j: 'To add: timings from a fresh run on 3.2.0', h: 2.6, bodySize: 19,
    notes: 'Seven use cases were verified by the team, three of them on 2 December. The Yocto build ran 5902 tasks with no errors. The gateway sends changed signals up to twenty times a second and a full summary every second. The assistant passed all 20 evaluation questions, and the OpenSOVD server has 23 automated checks. The latency figures are our own measurements; the delay on the real bus, 3.9 to 6.8 seconds, is the main open finding and sits before KUKSA. Install, rollback and phone latency timings are still to be measured on a fresh end-to-end run of image 3.2.0.',
    stats: [{ v: '7 of 7', l: 'use cases verified, plus the AI health assistant' }, { v: '0 errors', l: 'Yocto build of 5902 tasks and 2750 recipes' }, { v: '20 of 20', l: 'assistant evaluation questions pass; OpenSOVD has 23 automated checks' }, { v: '20 per s', l: 'gateway sends changed signals up to 20 times a second, a full summary every second', size: 30 }],
    body: 'Measured: KUKSA to the local MQTT broker 6 to 65 ms; MQTT to the cockpit 26 to 54 ms. The delay seen on the real CAN bus (3.9 to 6.8 s) appears before the data reaches KUKSA, so we are looking at the bus (wiring, termination, acknowledgement) rather than at the Eclipse software. The local model, qwen2.5:7b, answers at about 22 tokens per second.' }),
  photos1: (pres) => T.media(pres, { kicker: 'Our setup and results', title: 'Results: the setup', sub: 'Skateboard, adapter, laptop and hub', section: SF, what: 'Photo', cols: 2, slots: ['The skateboard APM-DBW-01 with the PCAN-USB adapter', 'The laptop running the Leda VM', 'The Jetson hub', 'The whole setup on the bench'] }),
  photos2: (pres) => T.media(pres, { kicker: 'Our setup and results', title: 'Results: what the owner and the fleet team see', sub: 'Screens from the real system', section: SF, what: 'Screenshot', cols: 3, slots: ['Fleet console', 'Owner app: Home', 'Owner app: Health', 'Owner app: Updates', 'Owner app: Ask', 'Local cockpit'] }),
  videos: (pres) => T.media(pres, { kicker: 'Our setup and results', title: 'Results: demonstration videos', sub: 'Short clips of the working system', section: SF, what: 'Video', cols: 2, slots: ['Live telemetry from the skateboard to the phone', 'OS update with owner consent', 'Automatic rollback', 'AI health report and assistant'] }),

  challenges: (pres) => T.cols(pres, { kicker: 'What we learnt', title: 'Challenges that shaped the design', sub: 'Five problems, what caused them and what we changed', section: SG, fs: 10.5, hs: 13,
    notes: 'These are our five best stories. The architecture reset: we judged our first design obsolete and restarted with official Eclipse projects. U-Boot: the virtual machine crashed with a CPU triple fault, so we moved to systemd-boot and wrote a one-shot boot switch. The real rollback on 30 November: a leftover container snapshot stopped KUKSA, the health check noticed and the vehicle went back to the old version by itself, and we made the cleanup conservative. The wrong brake frame: notes about the frames were wrong, a physical test showed it, and the mapping was corrected and the bad version marked superseded. The AI safety net: the assistant once called an offline vehicle healthy and showed finished events as current, so fixed rules now guard the status.',
    cards: [
      { h: 'Architecture reset', items: ['First design treated the Jetson as the vehicle', 'Judged obsolete in September', 'Restarted with official Eclipse projects'] },
      { h: 'U-Boot crash', items: ['VM died with a CPU triple fault', 'Moved to systemd-boot', 'Wrote a one-shot boot switch for A/B'] },
      { h: 'A real rollback', items: ['30 Nov: a leftover snapshot stopped KUKSA', 'Health check failed, old slot returned', 'Cleanup made conservative'] },
      { h: 'Wrong brake frame', items: ['Brake was always 49 %', 'Frame notes were wrong', 'Physical test found it; mapping fixed'] },
      { h: 'AI too confident', items: ['Offline vehicle called healthy', 'Finished events shown as current', 'Fixed rules now guard the status'] },
    ] }),
  // ---------------- Section G ----------------
  conclusion: (pres) => T.cols(pres, { kicker: 'What we learnt', title: 'Conclusion', sub: 'What we set out to show, and how far we got', section: SG, fs: 12, hs: 15,
    notes: 'We set out to show that an Eclipse SDV stack can provide a connected-vehicle service end to end on open source. All seven use cases were verified, with real vehicle signals from the skateboard, and we added an AI health assistant. Six of the nine shortlisted Eclipse projects are integrated; S-CORE, Open Vehicle API and openDuT are evaluation items. The remaining gaps are stated plainly: the real CAN delay and the physical failure tests.',
    cards: [
      { h: 'What we set out to do', items: ['Run a full vehicle service chain on open-source Eclipse SDV parts', 'Use the internet only, with no LAN dependency', 'Keep the owner in control of every update'] },
      { h: 'What we delivered', items: ['Seven use cases verified on a real skateboard signal chain', 'Six of nine shortlisted Eclipse projects integrated, plus Kanto, hawkBit, Mosquitto and RAUC', 'A real rollback and a consent-based OS update', 'Owner app and an AI health assistant'], accent: P.tealD, fill: P.tealL, line: P.teal, lineW: 2 },
      { h: 'What remains', items: ['Find the cause of the real CAN delay', 'Run the physical failure tests', 'S-CORE, Open Vehicle API and openDuT', 'Backups, autostart and a hardened hub'] },
    ] }),
  learnt: (pres) => T.cols(pres, { kicker: 'What we learnt', title: 'What we learnt', sub: 'Technical lessons from the incidents, and project lessons', section: SG, fs: 12, hs: 15, j: 'To add: the team\'s own lessons',
    notes: 'Each technical lesson comes from something that really went wrong: a wrong brake frame taught us to verify every signal against a physical action; duplicate containers taught us never to act on a failed listing; the 30 November rollback taught us that the rollback path works but cleanup must be conservative; and the AI taught us that a model needs data labelled for what it is. The team can add its own lessons here.',
    cards: [
      { h: 'Technical', items: ['Verify every signal against a physical action', 'Never act on a failed listing', 'Run an update end to end before a demo', 'Rollback works; cleanup must be conservative', 'An AI needs data labelled for what it is'] },
      { h: 'Project', items: ['Agree the interfaces before building the parts', 'Change one layer at a time', 'Write down what is proven and what is not', 'Let the owner decide, then make it easy to decide'] },
      { h: 'Team', items: ['To be added by the team', 'Personal lessons and what we would do differently'], accent: P.warnText, fill: P.amberL, line: P.amber },
    ] }),
  why1: (pres) => T.qa(pres, { kicker: 'What we learnt', title: 'Why SDV and not just Python scripts? (1 of 3)', sub: 'Questions we asked ourselves, and our answers', section: SG,
    notes: 'A Python script can read CAN and show a number. The question is what happens next: who else can use the data, what if the script crashes, how do you update it, how do you know it is safe. The answers below are what the SDV approach adds.',
    pairs: [
      { q: 'We can read CAN with a Python script. Why is that not enough?', a: 'A script works for one reader on one bench. It has no standard signal names, no access control, no safe update path, no restart supervision and no way to run many apps against the same data.' },
      { q: 'Why a data broker (KUKSA) instead of every app reading CAN?', a: 'Only one component talks to the bus. Apps subscribe to named signals, so a change in the CAN layout is fixed in one place, and apps cannot interfere with the bus.' },
      { q: 'Why the VSS signal model?', a: 'Standard names mean an app written for one vehicle works on another, and tools, cloud services and people all use the same words.' },
    ] }),
  why2: (pres) => T.qa(pres, { kicker: 'What we learnt', title: 'Why SDV and not just Python scripts? (2 of 3)', sub: 'Updates, containers and safety', section: SG,
    notes: 'These answers are about change. Software has to be updated, and a vehicle has to survive a bad update. Containers and A/B slots exist for exactly that.',
    pairs: [
      { q: 'Why containers for vehicle apps?', a: 'Each app is isolated, has its own version, can be updated or rolled back alone and restarts without touching the others.' },
      { q: 'Why A/B system updates and not copying files?', a: 'The new system is written to a second slot while the vehicle runs. If it fails to start, the old slot boots again. A half-copied file system never reaches the road.' },
      { q: 'Why ask the owner before updating?', a: 'A vehicle that restarts by itself at the wrong moment is a safety problem. Consent, plus rules like neutral and standstill, keeps the owner in control.' },
    ] }),
  why3: (pres) => T.qa(pres, { kicker: 'What we learnt', title: 'Why SDV and not just Python scripts? (3 of 3)', sub: 'Connectivity, openness and fleets', section: SG,
    notes: 'The last group of answers is about scale and independence: reaching vehicles anywhere, avoiding a single supplier and managing many vehicles the same way.',
    pairs: [
      { q: 'Why does the vehicle call the hub, and not the other way round?', a: 'Vehicles sit behind mobile networks with no public address. An outbound connection works everywhere and needs no open port, which is also safer.' },
      { q: 'Why open-source Eclipse projects?', a: 'No supplier owns the stack, parts can be replaced, the code can be inspected and the projects are designed to fit together.' },
      { q: 'What changes with a fleet?', a: 'The same image, data model and update flow apply to every vehicle, so a second vehicle appears in the fleet without new work.' },
    ] }),
  roadmap: (pres) => T.cols(pres, { kicker: 'What we learnt', title: 'Limits and roadmap', sub: 'From a demonstrator towards the physical-vehicle phase', section: SG, fs: 12, hs: 15,
    notes: 'Now: seven use cases verified on the demonstrator. Next: run the physical failure tests, fix the residual risks, add backups and autostart, and hide the registry listing. Later: move the hub to a cloud host with keys on a hardware token, roll out to more than one vehicle, evaluate Open Vehicle API, S-CORE and openDuT, and only then consider actuation, and only with a safety concept owned by the vehicle safety lead.',
    cards: [
      { h: 'Now', items: ['Seven use cases verified', 'Real skateboard signals in the vehicle', 'Owner and fleet apps, AI assistant', 'Known gaps documented'], accent: P.tealD, fill: P.tealL, line: P.teal, lineW: 2 },
      { h: 'Next', items: ['Physical failure tests', 'Fix the residual risks, find the CAN delay', 'Backups and autostart', 'Hide the registry listing'] },
      { h: 'Later', items: ['Hub on a cloud host, keys on a hardware token', 'Staged rollout to more than one vehicle', 'Evaluate Open Vehicle API, S-CORE, openDuT', 'Actuation only with a safety concept'] },
    ] }),
  handover: (pres) => T.cols(pres, { kicker: 'What we learnt', title: 'Handover: what our industry partner receives', sub: 'Everything needed to run, understand and extend the demonstrator', section: SG, fs: 12, hs: 15,
    notes: 'The handover contains the fifteen chapters and appendix that explain the system, the vehicle image and signed update bundles to run it, the hub, the apps and the test material. Nothing in the handover contains secrets: keys and passwords are handed over separately.',
    cards: [
      { h: 'Documents', items: ['15-chapter handover set and appendix', 'Architecture, contracts and CAN profiles', 'Failure cases and the physical test plan', 'Operations runbook and this presentation'] },
      { h: 'Software', items: ['Leda 3.2.0 image (VMware disk) and the minimal signed update bundle, with checksums and a setup guide', 'Hub services and configuration', 'Vehicle apps, agents and the OpenSOVD server', 'Fleet console and the owner app 1.1.0'] },
      { h: 'Handled separately', items: ['Keys and passwords', 'Hub and vehicle secrets', 'Account creation'], accent: P.warnText, fill: P.amberL, line: P.amber },
    ] }),
  thanks: (pres) => {
    const s = pres.addSlide({ masterName: 'DARK' });
    s.addText('Thank you', { x: 0.8, y: 2.5, w: 11, h: 1.2, fontFace: FONTB, fontSize: 54, color: P.white, margin: 0, isTextBox: true });
    s.addText('Questions are welcome', { x: 0.8, y: 3.8, w: 11, h: 0.6, fontFace: FONT, fontSize: 22, color: '5DCAA5', margin: 0, isTextBox: true });
    s.addText('KLE Tech University industry project', { x: 0.8, y: 6.3, w: 8, h: 0.4, fontFace: FONT, fontSize: 14, color: '8FA6AE', margin: 0, isTextBox: true });
    s.addNotes('Close and take questions.');
    return s;
  },
};
