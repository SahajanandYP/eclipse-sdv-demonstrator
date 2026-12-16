from docx import Document
from docx.shared import Pt, RGBColor, Cm
from docx.oxml.ns import qn
from docx.oxml import OxmlElement
from shots import SCENES, PANELS, fmt, TOTAL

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


def para(text, bold=False, italic=False, size=None):
    p = doc.add_paragraph(); r = p.add_run(text); r.bold = bold; r.italic = italic
    if size: r.font.size = Pt(size)
    return p


def bullets(items):
    for i in items: doc.add_paragraph(i, style='List Bullet')


t = doc.add_paragraph(); r = t.add_run('Video script and shot list'); r.bold = True; r.font.size = Pt(28); r.font.color.rgb = TEAL
para('KLE Tech University industry project: Eclipse Software-Defined Vehicle demonstration video', size=14)
para(f'Target length about {fmt(TOTAL)}. Four views are recorded at the same time for every use case: the dashboard, the Jetson, the phone and the driver\'s point of view. The animated shoot guide (KLE_SDV_Video_Shoot_Guide.mp4) shows the same plan in about three minutes.', italic=True)

doc.add_heading('1. The plan on one page', 1)
table(['Scene', 'Length', 'What it shows', 'How it is shot'], [
    (s['id'] if s['id'] not in ('0', '10', '11') else {'0': 'Intro', '10': 'End 1', '11': 'End 2'}[s['id']],
     fmt(s['secs']), s['title'],
     {'slides': 'Slides screen-recorded plus voice', 'camera': 'Camera, close-ups of each part', 'usecase': '4 views at once, split screen in the edit'}[s['kind']]) for s in SCENES], [2, 2, 7, 6])
para('Option for a shorter video: keep the hardware tour at 1 minute, cut use cases 2 and 7 to 30 seconds each, and cut the waiting in use cases 5 and 6. That gives about 12 minutes.', italic=True)

doc.add_heading('2. What you need', 1)
bullets(['Microphone (use it for all voice-over; record the voice on its own, in a quiet room).',
         'Camera for the driver\'s point of view and the hardware close-ups. A phone on a stand or a chest mount works. 1080p, 30 frames per second, landscape.',
         'Screen recording on the laptop (OBS Studio is free): one recording of the cockpit and the fleet console, side by side or one after the other.',
         'Screen recording on the Jetson (its own recorder, or OBS on the Jetson, or record its monitor with a camera if needed).',
         'Phone screen recording (the built-in recorder on the phone). Turn on Do Not Disturb so no notifications appear.',
         'A hotspot for the Jetson, the laptop and the phone (the college Wi-Fi blocks Tailscale).',
         'A free video editor with split screen: DaVinci Resolve, Clipchamp or CapCut.'])

doc.add_heading('3. How to record the four views together', 1)
bullets(['Start all four recordings first. Then do one loud clap in front of the camera and say "three, two, one, go". The clap gives the editor one moment to line up all four.',
         'Run a stopwatch on the laptop screen at the start, so every screen shows the same time once.',
         'Record each scene as one take from "go" to the last action. Stop all four, save, and name the files like this: S02_dashboard.mp4, S02_jetson.mp4, S02_phone.mp4, S02_driver.mp4.',
         'Record the voice-over after you have the pictures, or speak while you record and keep it. If you speak live, speak slowly and leave a pause after each action.',
         'Do each scene twice if you can. The second take is usually calmer.',
         'Safety: the vehicle only moves slowly, wheels and people clear, one person with a hand near the stop.'])
doc.add_heading('Where each view comes from', 2)
table(['View', 'Source', 'What it shows'], [(label, src, '') for _, label, src in PANELS], [4, 5, 8])

doc.add_heading('4. The scenes', 1)
for s in SCENES:
    title = f'Scene {s["id"]}: {s["title"]}   ({fmt(s["secs"])})' if s['id'] not in ('0', '10', '11') else f'{s["title"]}   ({fmt(s["secs"])})'
    doc.add_heading(title, 2)
    if s['panels']:
        table(['View', 'Shows'], [(label, s['panels'][k]) for k, label, _ in PANELS], [4, 13])
    doc.add_heading('Shots and timing', 3)
    table(['From', 'To', 'Shot'], [(fmt(a), fmt(b), t) for a, b, t in s['beats']], [2, 2, 13])
    doc.add_heading('What to do', 3)
    bullets(s['actions'])
    doc.add_heading('Voice-over (read this)', 3)
    p = para(s['voice']); p.paragraph_format.left_indent = Cm(0.6)
    if s['comm']:
        doc.add_heading('Explain the communication (say this while it happens)', 3)
        para(s['comm'])

doc.add_heading('5. Editing', 1)
bullets(['Import all files. Line up the four views of each scene by the clap.',
         'Use a 2 x 2 split screen: dashboard top left, Jetson top right, phone bottom left, driver bottom right. Keep every view the same size.',
         'At the start of each use case, show the block-diagram slide full screen for 5 to 10 seconds while the voice explains the path, then switch to the four views.',
         'Cut all waiting (boots, downloads) and say "a minute later" instead. Put a small text label such as "time cut" on the screen when you cut.',
         'Add a small title at the start of each scene: "Use case 3: remote diagnostics".',
         'Keep the music off, or very quiet. The voice must be clear.',
         'Export as MP4, 1080p, 30 frames per second.'])

doc.add_heading('6. Final checklist before you start recording', 1)
bullets(['Hotspot on and tested; the vehicle shows online in the fleet console.',
         'Assistant started and warmed up (ask it one question).',
         'Phone: app 1.2.0 signed in, Do Not Disturb on, screen recording ready.',
         'New cockpit version and the OS bundle published and tested; the release that fails is ready (or you will use the recording).',
         'Battery at 30 percent or more; vehicle in Neutral, standing still, wheels clear.',
         'Second computer and network ready for use case 7.',
         'Cameras charged and on stands; storage free on every device.',
         'Slides open at the right pages: architecture at a glance, the use-case block diagrams, results, gaps, thank you.'])
doc.add_heading('Optional extra: companion lock and unlock', 2)
para('Only include it if the Jetson has turned the hub feature on and you have done the wheels-off test first. It works only while the vehicle\'s physical Auto Mode button is on: Lock applies the brake, Unlock releases it, and the vehicle never drives by itself. The deck and this script say actuation is not part of the demonstration unless you decide otherwise.', italic=True)

doc.save('KLE_SDV_Video_Script_and_Shot_List.docx')
print('saved')
