import json
from docx import Document
from docx.shared import Pt, RGBColor, Cm
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

notes = json.load(open('slide_notes.json', encoding='utf-8'))
CORE = [1, 4, 5, 13, 15, 17, 27, 28, 35, 37, 41, 48, 50, 52, 56, 59, 61, 67, 69]
OPTIONAL = [7, 16, 24, 25, 31, 36, 44, 62]
EXTRA = {57: 'Show the photos of the setup: the skateboard with the PCAN adapter, the laptop running the Leda VM, the Jetson hub and the whole bench. Say what each one does in a sentence.',
         58: 'Show the real screens: the fleet console, then the owner app Home, Health, Updates and Ask. Point out the plain-language health banner and the "AI-generated, can be wrong" label.',
         59: 'Play the clips: live telemetry, OS update with consent, automatic rollback and the AI health report. If a clip is not ready, use the animation slides instead.'}

doc = Document()
st = doc.styles['Normal']; st.font.name = 'Calibri'; st.font.size = Pt(11)
st.element.rPr.rFonts.set(qn('w:eastAsia'), 'Calibri')
for s in doc.sections:
    s.left_margin = s.right_margin = Cm(2); s.top_margin = s.bottom_margin = Cm(1.8)
TEAL = RGBColor(0x0F, 0x6E, 0x56)
for name, size in (('Heading 1', 20), ('Heading 2', 14), ('Heading 3', 12)):
    h = doc.styles[name]; h.font.name = 'Calibri'; h.font.size = Pt(size); h.font.color.rgb = TEAL; h.font.bold = True

def shade(cell, color):
    tcPr = cell._tc.get_or_add_tcPr(); sh = OxmlElement('w:shd')
    sh.set(qn('w:val'), 'clear'); sh.set(qn('w:color'), 'auto'); sh.set(qn('w:fill'), color); tcPr.append(sh)

def table(head, rows, widths=None):
    t = doc.add_table(rows=1, cols=len(head)); t.style = 'Table Grid'
    for i, h in enumerate(head):
        c = t.rows[0].cells[i]; c.text = ''; r = c.paragraphs[0].add_run(h); r.bold = True; r.font.size = Pt(10); r.font.color.rgb = RGBColor(255, 255, 255); shade(c, '0E2A33')
    for row in rows:
        cells = t.add_row().cells
        for i, v in enumerate(row):
            cells[i].text = ''; r = cells[i].paragraphs[0].add_run(str(v)); r.font.size = Pt(10)
    if widths:
        for row in t.rows:
            for i, w in enumerate(widths): row.cells[i].width = Cm(w)
    doc.add_paragraph()
    return t

def para(text, bold=False, italic=False, size=None, color=None):
    p = doc.add_paragraph(); r = p.add_run(text); r.bold = bold; r.italic = italic
    if size: r.font.size = Pt(size)
    if color: r.font.color.rgb = color
    return p

def bullets(items):
    for i in items: doc.add_paragraph(i, style='List Bullet')

# ---------------- cover ----------------
t = doc.add_paragraph(); r = t.add_run('Presenter guide'); r.bold = True; r.font.size = Pt(30); r.font.color.rgb = TEAL
para('KLE Tech University industry project: Eclipse Software-Defined Vehicle final review', size=14)
para('Read from this document while presenting. It follows the deck KLE_Industry_SDV_Final_Review_v2.pptx (69 slides). Prepared 9 December 2026 for the review on 10 December.', italic=True)
doc.add_heading('Contents', 1)
bullets(['1. The pitch in one minute and the five messages', '2. Plan for the day: what to say, in what order, who says it', '3. Tonight and tomorrow morning: checklist and demo plan', '4. Numbers to remember', '5. Questions you may be asked, with answers', '6. How to talk about the gaps', '7. Slide-by-slide script (all 69 slides)'])

# ---------------- 1 pitch ----------------
doc.add_heading('1. The pitch in one minute', 1)
para('We built a working software-defined vehicle platform out of open-source Eclipse projects. A real drive-by-wire skateboard sends its signals into an Eclipse Leda vehicle image. From there the data goes over the internet only, with no LAN and no open port on the vehicle, to a hub on an NVIDIA Jetson, and from the hub to an owner app on any phone. The same link carries diagnostics and updates. Updates are never forced: the owner agrees first, the new system is written to a spare slot, and if it fails its health check the vehicle goes back to the old version by itself. We saw that for real on 30 November. On top we added an AI assistant that explains the vehicle in plain words, but it can only read and never control anything. Seven use cases are verified; we are honest about what is not done.')
doc.add_heading('Five messages to land', 2)
bullets(['1. It works end to end on real vehicle signals, over the internet only.',
         '2. Eclipse projects do the heavy lifting: Leda, KUKSA, Velocitas, Kanto, hawkBit, Symphony, OpenSOVD, LMOS. We built the glue.',
         '3. The owner stays in control, and a bad update undoes itself (real rollback on 30 Nov).',
         '4. Safety by design: listen-only bus, read-only AI, no remote actuation.',
         '5. We state the gaps ourselves: the real-bus delay, no physical failure tests yet, three Eclipse projects not integrated.'])

# ---------------- 2 plan ----------------
doc.add_heading('2. Plan for the day', 1)
para('The deck has 69 slides because it is also a reference. You do not present all of them. Use three tiers:', bold=True)
bullets(['CORE (19 slides, about 15 to 18 minutes with the videos): say these in order.',
         'OPTIONAL (8 slides): add them if you have more time, or if the guide or industry partner asks.',
         'BACKUP (the rest): do not present; click to them when a question needs them.'])
rows = []
for n in notes:
    i = n['n']
    tier = 'CORE' if i in CORE else ('OPTIONAL' if i in OPTIONAL else 'backup')
    texts = n['texts']
    title = texts[1] if len(texts) > 1 and texts[0].upper() == texts[0] else texts[0]
    title = title.replace('\n', ' ')[:70]
    if tier != 'backup': rows.append((i, title, tier))
table(['Slide', 'Title', 'Tier'], rows, [1.5, 12, 3])
para('Suggested split between you (fill in the names): the introduction and the ecosystem (slides 1 to 13); our stack and the use cases (15 to 41); engineering, results and the close (44 to 69). Whoever runs the live demo should not also present that section.', italic=True)
table(['Part', 'Slides', 'Presenter', 'Minutes'], [('Introduction and ecosystem', '1, 4, 5, 13', '', '3'), ('Scope and our stack', '15, 17', '', '3'), ('Use cases (with demo or videos)', '27, 28, 35, 37, 41', '', '6'), ('Engineering and honesty', '48, 50, 52', '', '3'), ('Results and close', '56, 59, 61, 67, 69', '', '3')], [6, 4.5, 4, 2])

# ---------------- 3 checklist ----------------
doc.add_heading('3. Tonight and tomorrow morning', 1)
doc.add_heading('Tonight', 2)
bullets(['Do one full dry run of the demo on the final image 3.2.0 (the Jetson recommends this the day before). Note the timings for slides 27, 35 and 56: phone latency, update install time and rollback time.',
         'Take the screenshots for slide 58 on your phone: Home, Health, Updates, Ask. Use the owner app 1.1.0, which now installs.',
         'Record or collect the clips for slide 59 and the photos for slide 57. Add team names and photos on slide 2, and your own lessons on slide 63.',
         'Charge the phone, the laptop and the Jetson power supply; pack the PCAN adapter, a USB stick with the deck and the videos, and a copy of this guide on paper.',
         'Copy the deck to a USB stick and to the cloud as backup.'])
doc.add_heading('Tomorrow, one hour before', 2)
table(['Step', 'Action', 'Check'], [
    ('1', 'Put the Jetson, the laptop and the phone on a network that allows Tailscale. The college Wi-Fi blocks it: use the phone hotspot.', '"tailscale status" on the Jetson shows connected'),
    ('2', 'Hub containers come back by themselves after the Jetson boots.', '"docker compose ps" in hub/ shows every service Up'),
    ('3', 'If the public path is off, run publish-funnel.sh.', 'The public address answers /api'),
    ('4', 'Start the assistant: hub/assistant/run.sh. Ask it one question to warm the model.', 'Health report shows ai_state ready (about a minute after start)'),
    ('5', 'Start the fleet console if you need it (it only opens on the Jetson).', 'Console opens'),
    ('6', 'Start the vehicle VM.', 'Vehicle shows online in the console within a minute'),
    ('7', 'Open the owner app on the phone and sign in with the owner account.', 'Home shows live values, Health shows a banner'),
    ('8', 'If Symphony was restarted, press "Send again" in the console.', 'Symphony page lists the target'),
], [1.2, 9.3, 6.5])
doc.add_heading('If something goes wrong in the room', 2)
table(['Symptom', 'What to do'], [
    ('Vehicle offline although the VM has internet', 'The hub path is down. On the Jetson: restart tailscaled, then run publish-funnel.sh. The vehicle reconnects by itself.'),
    ('Nothing reachable from the phone', 'The network blocks Tailscale. Switch everything to the hotspot.'),
    ('Health report is plain text only', 'The assistant or Ollama is still loading. Run hub/assistant/run.sh and wait about a minute. Say "this is the basic summary; the AI one arrives in a moment".'),
    ('Update stays "waiting"', 'Read the blocked reason on the Updates screen: needs Neutral, speed near zero, battery 30 % or more, and data present. Shift to Neutral.'),
    ('Live demo fails completely', 'Switch to the videos (slide 59) and the animation slides. Say plainly that you are showing the recording of the same flow.'),
], [6, 11])
para('Never: type passwords or secrets into any tool in front of the audience, copy secrets into slides or chat, or write to the Seagate drive.', bold=True)
doc.add_heading('Suggested live demo (about 5 minutes, keep a video as backup)', 2)
bullets(['1. Show the vehicle online in the console and the same live values on the phone (slides 27 and 28 explain what you are seeing).',
         '2. On the phone: Health tab. Read the banner out loud. Open Technical details to show the codes sit behind a second screen.',
         '3. Ask tab: type "Hi" and then "Is my vehicle okay?". Point at the "AI-generated, can be wrong" label.',
         '4. Updates tab: show an offered update. Say that nothing installs until the owner agrees. Do not start the OS update live unless the dry run was clean; use the video of the rollback instead.'])

# ---------------- 4 numbers ----------------
doc.add_heading('4. Numbers to remember', 1)
table(['Number', 'What it is'], [
    ('37', 'projects in the Eclipse SDV working group (checked on projects.eclipse.org, 2 Dec 2026)'),
    ('9 shortlisted, 6 integrated', 'Leda, KUKSA, Velocitas, Symphony, OpenSOVD and LMOS are in; S-CORE, Open Vehicle API and openDuT are evaluation items'),
    ('7 of 7 (+1)', 'use cases verified, plus the AI health assistant'),
    ('30 Nov / 2 Dec', 'the real rollback / the deliberate rollback and the OS update, UC5 to UC7 verified'),
    ('1536 MiB x 2, 6144 MiB', 'the two OS slots, and the data partition'),
    ('about 172 MB', 'the minimal update bundle'),
    ('5902 tasks, 0 errors', 'the Yocto build; 2750 recipes parsed'),
    ('13 files patched, 25 new', 'our changes to Eclipse Leda'),
    ('about 6,000 lines', 'of platform code, plus the Yocto layer'),
    ('20 per second / 1 per second', 'gateway: changed signals up to 20 per second, full summary once a second'),
    ('6 to 65 ms, 26 to 54 ms', 'KUKSA to local MQTT; local MQTT to the cockpit (our measurements)'),
    ('3.9 to 6.8 s (median 4.5 s)', 'the delay from a shift on the real bus to KUKSA, measured 1 Dec: our open finding'),
    ('2000', 'messages the vehicle queues while the hub is unreachable'),
    ('speed <= 0.2, battery >= 30 %', 'the safe state for installing; commands expire after 10 minutes'),
    ('15 %', 'battery level below which F-BATT-LOW is raised'),
    ('3 s / 10 s', 'F-CAN-SILENT after 3 s without data; F-APP-DOWN checked every 10 s'),
    ('qwen2.5:7b, about 22 tokens/s', 'the local AI model on the Jetson; 20 of 20 evaluation questions pass'),
    ('23', 'automated checks for the OpenSOVD server'),
    ('Versions', 'Leda image 3.2.0, KUKSA 0.4.1, hawkBit 1.2.1, Symphony 0.49.4, OpenSOVD 0.2.0, LMOS ARC 0.235.0, can-feeder 1.0.3, gateway 1.1.1, cockpit 1.0.4, owner app 1.1.0'),
], [5, 12])

# ---------------- 5 Q&A ----------------
doc.add_heading('5. Questions you may be asked', 1)
QA = [
 ('Is the data from the skateboard real?', 'Yes. The PEAK PCAN-USB adapter listens to the real CAN bus (listen-only) and the steering angle is read from a controller over Modbus TCP. A simulator exists, but it is not installed on the real vehicle; the app shows the data source (real or simulated).'),
 ('Why a virtual machine and not a real vehicle computer?', 'The VM is reproducible on any laptop and safe to break, while the real skateboard still feeds it through CAN. Leda officially documents QEMU and Raspberry Pi targets, not our Jetson, so we did not claim that.'),
 ('We could do this with a Python script. Why SDV?', 'A script works for one reader on one bench. It has no standard signal names, no access control, no safe update path, no restart supervision, and no way to run many apps on the same data. See slides 64 to 66.'),
 ('Why is there a delay on the real bus?', 'We measured 3.9 to 6.8 s from a shift to the value in KUKSA on 1 December. The rest of the chain is fast (6 to 65 ms), so the delay is before KUKSA. The likely cause is the CAN wiring, termination or the missing acknowledgement in listen-only mode. It is not proven. Next step: measure the bus resistance and re-check on image 3.2.0.'),
 ('Did you actually test a rollback?', 'Yes, twice. It happened for real on 30 November (a leftover snapshot stopped the data broker, the health check failed and the vehicle returned to the old version by itself) and we showed it again on 2 December with a release built to fail.'),
 ('How is an update kept safe?', 'It is signed by our own authority, verified before writing, installed only after owner consent and only in a safe state (Neutral, speed 0.2 or less, battery 30 % or more). The new system boots once on trial and is kept only after a health check of the data broker, local MQTT, the apps and the data path.'),
 ('What if the power is cut during an update?', 'By design the old system keeps running because the update goes to the spare slot, and the update can be retried. We have not yet run that as a physical test; it is test T5e in our plan (slide 51). Say so.'),
 ('What if the hub or the internet is down?', 'The vehicle keeps running. The local cockpit needs no internet. The vehicle queues up to 2000 messages and reconnects by itself. The hub is one Jetson on one hotspot today, which we list as a single point of failure.'),
 ('Which shortlisted projects did you not do, and why?', 'S-CORE, Open Vehicle API and openDuT. They are evaluation items: we put the effort into a complete working chain first. openDuT is our candidate to automate the physical failure tests.'),
 ('Why Kanto and not Ankaios or another orchestrator?', 'Leda already ships Kanto and it did what we needed. Ankaios was in an early plan and was not used.'),
 ('What did you build yourselves and what is stock?', 'Stock: Leda, KUKSA, Kanto, hawkBit, Mosquitto, Symphony, RAUC. Adapted: the Leda image. Ours: the can-feeder with its CAN and Modbus profile, the gateway, the uplink, OTA and diagnostics agents, the hub API, the Symphony to hawkBit bridge, the consoles and apps, the health report and the assistant. See slides 24 and 25.'),
 ('Is OpenSOVD real or a mock?', 'Real data. The upstream image only serves mock data, so we wrote a small Rust server on the OpenSOVD library (0.2.0). Live signals match the cockpit. Its fault and version items are still slow on the VM; that is a known gap.'),
 ('How safe is the AI? Can it make mistakes?', 'It can be wrong, and every answer says so. It is read-only, cannot choose the vehicle (the hub fixes it with a ticket) and cannot control anything. The health report has a safety net: fixed rules decide the status, and a fault that is only in the history is shown as "Earlier". We found and fixed a case where the AI showed finished events as current.'),
 ('Why a local model on the Jetson?', 'Vehicle data stays on the hub and there is no per-question cost. The model, qwen2.5:7b, answers at about 22 tokens per second; the first answer after idle takes about a minute. A larger or hosted model could sit behind the same service for production.'),
 ('Can the app lock, unlock or brake the vehicle?', 'No, by decision. Remote actuation adds commands that move the vehicle and needs a safety concept owned by the vehicle safety lead. Our design is read-only toward the vehicle: listen-only CAN, no Modbus write code.'),
 ('Is this production-ready?', 'No, it is a demonstrator, and a careful one. The gaps are on slide 49: public registry list, unsigned app images, signing keys on the Jetson, password SSH, no audit log. Each has a fix listed.'),
 ('Does it scale to many vehicles?', 'The design does: one vehicle id, one MQTT user and one hawkBit token per vehicle, added with a provisioning script, and UC7 showed the same image on another machine and network. We have not run many vehicles at once.'),
 ('Why MQTT, and why through Tailscale Funnel?', 'MQTT is light and keeps one connection open, and the vehicle calls out, so it works behind any NAT or hotspot. Funnel gives a fixed public HTTPS address without a domain. Only four path groups reach the hub, and the rest is 404.'),
 ('How do owners get accounts?', 'The operator creates the account in the console and gets a one-time code, which the owner enters in the app and then chooses a password. Email delivery was built but dropped as not needed. An owner sees only their own vehicles, enforced on the server.'),
 ('What is the hardest problem you solved?', 'Pick one story from slide 62: the U-Boot triple fault in the VM (moved to systemd-boot and wrote a one-shot boot switch), or the wrong brake frame that only a physical test revealed.'),
 ('Is the park brake and brake data accurate?', 'The brake is verified but binary (released or applied), not a pedal position. The park brake is reported by the vehicle but not yet compared with the physical brake, and the accelerator frame has not been identified. We say so in the app and on slide 52.'),
 ('What happens next?', 'Slide 67: run the physical failure tests, fix the residual risks and the CAN delay, add backups and autostart, then move the hub to a cloud host with keys on a hardware token, roll out to more vehicles and evaluate the three open Eclipse projects. Actuation only with a safety concept.'),
 ('What is VSS and why use it?', 'The COVESA Vehicle Signal Specification gives standard names to vehicle signals, for example Vehicle.Speed. An app written for one vehicle then works on another. It is a COVESA standard, not an Eclipse project.'),
 ('Why internet only?', 'Real vehicles sit on mobile networks without a public address and our college network blocks direct access. One outbound connection works everywhere and is also safer.'),
]
for q, a in QA:
    p = doc.add_paragraph(); r = p.add_run('Q: ' + q); r.bold = True; r.font.color.rgb = TEAL
    doc.add_paragraph('A: ' + a)

# ---------------- 6 gaps ----------------
doc.add_heading('6. How to talk about the gaps', 1)
para('Say the gaps before you are asked. It builds trust and the review will find them anyway. Use plain sentences:')
bullets(['"On the real bus we measured a delay of about four to five seconds before the value reaches KUKSA. We know it is before KUKSA, we suspect the wiring or termination, and we have not proven it yet."',
         '"The failure cases are designed and partly seen for real, but we have not yet run physical failure tests. We have a written test plan with pass criteria."',
         '"Three shortlisted projects, S-CORE, Open Vehicle API and openDuT, are evaluation items. We chose to finish a complete working chain first."',
         '"A crashed app is not restarted while the system runs. It is raised as a fault within 10 seconds and shown in the health report. That is on our list."',
         '"The hub is one Jetson on one hotspot with no backup. For a demonstrator that is acceptable; for production it is the first thing to harden."',
         '"This is a demonstrator, not a production-grade system. Slide 49 lists what we would fix first."'])

# ---------------- 7 script ----------------
doc.add_page_break()
doc.add_heading('7. Slide-by-slide script', 1)
para('Each slide has a tier (CORE, OPTIONAL or backup) and the words to say. Read the CORE slides as written and shorten the rest.', italic=True)
for n in notes:
    i = n['n']
    tier = 'CORE' if i in CORE else ('OPTIONAL' if i in OPTIONAL else 'backup')
    texts = n['texts']
    title = texts[1] if len(texts) > 1 and texts[0].upper() == texts[0] else texts[0]
    title = title.replace('\n', ' ')
    doc.add_heading(f'Slide {i}: {title}', 3)
    p = doc.add_paragraph(); r = p.add_run(tier); r.bold = True; r.font.size = Pt(9); r.font.color.rgb = TEAL if tier == 'CORE' else RGBColor(0x8A, 0x94, 0xA0)
    body = n['notes'] or EXTRA.get(i, '')
    if i == 1: body = 'Good morning. We are the KLE Tech University team, and this is our final review of the Eclipse software-defined vehicle demonstrator we built with our industry partner. In the next minutes we show how a real skateboard signal becomes a phone screen over the internet, how the vehicle is updated safely, and what we learnt. ' + body
    if i == 69: body = 'Thank you. We are happy to take questions, and we can go straight to any slide or to the live system.'
    doc.add_paragraph(body or 'Divider: announce the next section in one sentence.')

doc.save('KLE_Industry_SDV_Presenter_Guide.docx')
print('saved')
