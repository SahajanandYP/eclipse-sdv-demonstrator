"""Adds two slides (top-level architecture, software stack) to the user's edited deck and saves a new file."""
import copy
from pptx import Presentation
from pptx.util import Inches, Pt, Emu
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE, MSO_CONNECTOR
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.oxml.ns import qn
from lxml import etree

SRC = r'C:\Users\user\Downloads\KLE_Industry_SDV_Final_Review.pptx'
OUT = 'KLE_Industry_SDV_Final_Review_v3.pptx'
FONT, FONTB = 'Segoe UI', 'Segoe UI Semibold'
INK, SUB, MUTE, LINE, SOFT, NAVY, TEAL = '14232B', '52616B', '8A94A0', 'D7DEE3', 'F4F7F8', '0E2A33', '0F8B7A'
ORG = {'e': ('D5EFE9', '0F6E56'), 'b': ('FAEEDA', '9A5E0A'), 'x': ('EEF3F5', '52616B')}
rgb = lambda h: RGBColor.from_string(h)

prs = Presentation(SRC)
layout = [s.slide_layout for s in prs.slides if s.slide_layout.name == 'CONTENT'][0]


def text(slide, x, y, w, h, s, size=12, color=INK, bold=False, align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP, spacing=None):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h)); tf = tb.text_frame; tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0; tf.vertical_anchor = anchor
    p = tf.paragraphs[0]; p.alignment = align; r = p.add_run(); r.text = s
    r.font.size = Pt(size); r.font.name = FONTB if bold else FONT; r.font.color.rgb = rgb(color)
    if spacing:
        r._r.get_or_add_rPr().set('spc', str(spacing))
    return tb


def box(slide, x, y, w, h, title='', body='', fill='FFFFFF', line=LINE, lw=1.0, tcolor=INK, tsize=11, bsize=9, shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.06, dash=False):
    sp = slide.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    if shape == MSO_SHAPE.ROUNDED_RECTANGLE: sp.adjustments[0] = radius
    sp.fill.solid(); sp.fill.fore_color.rgb = rgb(fill); sp.line.color.rgb = rgb(line); sp.line.width = Pt(lw)
    if dash: sp.line.dash_style = 4
    sp.shadow.inherit = False
    tf = sp.text_frame; tf.word_wrap = True; tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    tf.margin_left = tf.margin_right = Inches(0.06); tf.margin_top = tf.margin_bottom = Inches(0.03)
    p = tf.paragraphs[0]; p.alignment = PP_ALIGN.CENTER
    r = p.add_run(); r.text = title; r.font.size = Pt(tsize); r.font.name = FONTB; r.font.color.rgb = rgb(tcolor)
    if body:
        p2 = tf.add_paragraph(); p2.alignment = PP_ALIGN.CENTER
        r2 = p2.add_run(); r2.text = body; r2.font.size = Pt(bsize); r2.font.name = FONT; r2.font.color.rgb = rgb(SUB)
    return sp


def arrow(slide, x1, y1, x2, y2, color=SUB, w=1.75, both=False):
    c = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2))
    c.line.color.rgb = rgb(color); c.line.width = Pt(w)
    ln = c.line._get_or_add_ln()
    for tag in (['a:headEnd', 'a:tailEnd'] if both else ['a:tailEnd']):
        e = etree.SubElement(ln, qn(tag)); e.set('type', 'triangle')
    return c


def set_notes(slide, notes):
    ns = slide.notes_slide
    if ns.notes_text_frame is None:  # the notes master from pptxgenjs has no body placeholder: copy one from an existing notes page
        ref = next(x for x in prs.slides if x.has_notes_slide and x.notes_slide.notes_text_frame is not None)
        body = [sh for sh in ref.notes_slide.placeholders if sh.placeholder_format.type == 2 or 'Notes' in sh.name][0]
        ns.shapes._spTree.append(copy.deepcopy(body._element))
    ns.notes_text_frame.text = notes


def frame(kicker, title, sub, notes):
    s = prs.slides.add_slide(layout)
    for ph in list(s.placeholders): ph._element.getparent().remove(ph._element)
    text(s, 0.5, 0.32, 9, 0.25, kicker.upper(), 10, TEAL, True, spacing=200)
    text(s, 0.5, 0.58, 12.3, 0.6, title, 26, INK, True, anchor=MSO_ANCHOR.MIDDLE)
    text(s, 0.5, 1.18, 12.3, 0.3, sub, 13, SUB)
    set_notes(s, notes)
    return s


def legend(s, x, y):
    for i, (t, k) in enumerate([('Eclipse project', 'e'), ('Built by our team', 'b'), ('Other', 'x')]):
        f, c = ORG[k]
        box(s, x + i * 1.75, y + 0.04, 0.26, 0.18, fill=f, line=c, lw=1.25, radius=0.2)
        text(s, x + i * 1.75 + 0.34, y, 1.4, 0.26, t, 9.5, SUB, anchor=MSO_ANCHOR.MIDDLE)


# ---------------------------------------------------------------- slide A: top-level architecture
A = frame('Our architecture', 'The architecture at a glance', 'Four parts, one rule: the vehicle always calls out, so nothing is opened on it',
          'This is the whole system in one picture. On the left is the vehicle: the skateboard feeds our Eclipse Leda image, where the data is named in a standard way and sent on by small services. In the middle is the internet link: one public HTTPS address on the Jetson, with MQTT over TLS for data. The vehicle connects out, so no port is opened on it. On the right is the hub, a Jetson that keeps the fleet state, handles updates and runs the AI assistant. At the far right are the people: the owner on a phone or browser, and the fleet team on the console. Three things travel on this link: live data and diagnostics going up, updates and the owner decisions going down, and health reports and questions in between. Read the three bars at the bottom as three short stories.')
cols = [  # x, w, label, items, fill, line
    (0.5, 3.3, 'VEHICLE', 'Eclipse Leda 3.2.0 in a VMware VM', ['Skateboard APM-DBW-01: CAN and Modbus', 'PEAK PCAN-USB, listen-only', 'can-feeder, then KUKSA with VSS names', 'Gateway, cockpit, OpenSOVD', 'Uplink, OTA agent, diagnostics, health check', 'RAUC A/B slots']),
    (4.9, 2.3, 'INTERNET', 'One outbound link', ['Tailscale Funnel: public HTTPS address', 'MQTT over TLS', 'No open port on the vehicle']),
    (8.3, 3.0, 'HUB', 'NVIDIA Jetson AGX Orin', ['Caddy: the only entry point', 'SDV API, Mosquitto, PostgreSQL', 'hawkBit, Symphony, registry', 'AI health report and assistant (LMOS, local model)']),
    (12.4, 0.0, '', '', []),
]
for x, w, label, sub, items in cols[:3]:
    s_fill, s_line = ('F4F7F8', LINE) if label == 'INTERNET' else ('FFFFFF', TEAL)
    box(A, x, 1.7, w, 3.65, fill=s_fill, line=s_line, lw=1.5, radius=0.04)
    text(A, x + 0.15, 1.78, w - 0.3, 0.25, label, 11, TEAL, True, spacing=100)
    text(A, x + 0.15, 2.05, w - 0.3, 0.3, sub, 11.5, INK, True)
    y = 2.5
    for it in items:
        box(A, x + 0.15, y, w - 0.3, 0.38, it, fill='EEF3F5', line='EEF3F5', tsize=9.5, radius=0.1)
        y += 0.45
# people column
box(A, 11.5, 1.7, 1.33, 3.65, fill='FFFFFF', line=TEAL, lw=1.5, radius=0.04)
text(A, 11.6, 1.78, 1.15, 0.25, 'PEOPLE', 11, TEAL, True, spacing=100)
y = 2.15
for t, d in [('Owner app', 'Android, web'), ('Fleet console', 'operator'), ('Fleet app', 'phone')]:
    box(A, 11.6, y, 1.13, 0.9, t, d, fill=ORG['b'][0], line=ORG['b'][1], lw=1.25, tsize=10, bsize=8.5)
    y += 1.0
arrow(A, 3.85, 3.5, 4.85, 3.5, w=2.25, both=True)
arrow(A, 7.25, 3.5, 8.25, 3.5, w=2.25, both=True)
# three stories
stories = [('Data and diagnostics (up)', 'CAN and Modbus, then KUKSA, gateway, MQTT, uplink, hub, WebSocket, phone'),
           ('Updates and decisions (down)', 'hawkBit offer, owner consent, container swap or A/B slot install'),
           ('Health and questions', 'Owner asks, the hub checks the account, a read-only AI answers')]
for i, (h, d) in enumerate(stories):
    x = 0.5 + i * 4.15
    box(A, x, 5.55, 4.0, 1.1, h, d, fill=SOFT, line=LINE, tsize=11.5, bsize=10)
legend(A, 8.6, 1.17)

# ---------------------------------------------------------------- slide B: software stack
B = frame('Our architecture', 'Our software stack, layer by layer', 'Every component we run, from the skateboard up to the owner\'s phone',
          'Read this from the bottom up. At the bottom is the hardware: the skateboard, the PEAK adapter, the laptop that hosts the vehicle VM, and the Jetson that hosts the hub. Above it is the operating system: Eclipse Leda, with Kanto for containers and RAUC for A/B updates. The vehicle data layer is where a CAN frame becomes a named signal: our can-feeder, KUKSA and the COVESA VSS names. The vehicle apps and agents sit on top: the Velocitas gateway, the cockpit, OpenSOVD, and our three agents. The connectivity layer is the outbound link to the hub. The hub has its services, such as the API, hawkBit and Symphony, and the AI layer with LMOS and a local model. The clients are at the top. Teal marks Eclipse projects, amber marks what our team built.')
rows = [
    ('Clients', [('Owner app', 'b'), ('Fleet console', 'b'), ('Fleet app', 'b'), ('Web app', 'b')]),
    ('AI (hub)', [('Health report', 'b'), ('Assistant', 'b'), ('LMOS ARC 0.235.0', 'e'), ('Ollama, qwen2.5:7b', 'x')]),
    ('Hub services', [('SDV API', 'b'), ('hawkBit 1.2.1', 'e'), ('Symphony 0.49.4 + bridge', 'e'), ('Mosquitto', 'e'), ('PostgreSQL', 'x'), ('Registry', 'x')]),
    ('Connectivity', [('Tailscale Funnel', 'x'), ('Caddy', 'x'), ('MQTT over TLS', 'x'), ('HTTPS and WebSocket', 'x')]),
    ('Vehicle apps and agents', [('Gateway (Velocitas) 1.1.1', 'b'), ('Cockpit 1.0.4', 'b'), ('OpenSOVD 0.2.0', 'e'), ('Uplink', 'b'), ('OTA agent', 'b'), ('Diag agent', 'b'), ('Health check', 'b')]),
    ('Vehicle data', [('can-feeder 1.0.3', 'b'), ('KUKSA Databroker 0.4.1', 'e'), ('COVESA VSS', 'x')]),
    ('Runtime and OS', [('Eclipse Leda 3.2.0 (Yocto)', 'e'), ('Kanto', 'e'), ('RAUC A/B', 'x'), ('systemd-boot', 'x')]),
    ('Hardware', [('Skateboard: CAN + Modbus', 'x'), ('PEAK PCAN-USB', 'x'), ('Laptop + VMware', 'x'), ('Jetson AGX Orin', 'x')]),
]
y0, rh, gap = 1.62, 0.56, 0.08
for i, (label, chips) in enumerate(rows):
    y = y0 + i * (rh + gap)
    box(B, 0.5, y, 2.0, rh, label, fill=NAVY, line=NAVY, tcolor='FFFFFF', tsize=10.5)
    n = len(chips); x0 = 2.6; avail = 12.83 - x0; g = 0.08; w = (avail - g * (n - 1)) / n
    for j, (t, k) in enumerate(chips):
        f, c = ORG[k]
        box(B, x0 + j * (w + g), y, w, rh, t, fill=f, line=c, lw=1.25, tcolor=INK, tsize=10)
legend(B, 8.6, 1.17)

# ---------------------------------------------------------------- move the new slides after "How the architecture evolved"
lst = prs.slides._sldIdLst
ids = list(lst)
newA, newB = ids[-2], ids[-1]
target = None
for i, s in enumerate(prs.slides):
    t = [sh.text_frame.text for sh in s.shapes if sh.has_text_frame]
    if any('How the architecture evolved' in x for x in t): target = i
assert target is not None
for e in (newA, newB): lst.remove(e)
lst.insert(target + 1, newA); lst.insert(target + 2, newB)
prs.save(OUT)
print('saved', OUT, 'slides', len(prs.slides), 'new slides at', target + 2, 'and', target + 3)
