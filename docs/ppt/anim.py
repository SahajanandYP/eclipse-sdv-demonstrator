"""Looping motion graphics (animated GIFs) for the KLE industry project Eclipse SDV deck.

Every value shown is taken from the running system (CAN frame layout, VSS paths, MQTT topics, ports,
versions, measured timings, the 30 Nov 2026 update log). Frames are drawn at 2x and downsampled for
anti-aliasing. Frame 0 of each GIF shows the complete diagram, so static exports still read well.
"""
import math
import os
import sys

from PIL import Image, ImageDraw, ImageFont

OUT = sys.argv[1] if len(sys.argv) > 1 else "gifs"
os.makedirs(OUT, exist_ok=True)

W, H, S = 1280, 720, 2          # output size, supersampling factor
FPS = 24
STAGE_S = 2.6   # seconds per step: about 1.5 s of motion, then a pause to read
HOLD_S = 2.5    # final state stays on screen before the video loops

# palette (matches the deck theme)
BG = (255, 255, 255)
PANEL = (244, 247, 251)
NAVY = (15, 42, 74)
TEAL = (14, 165, 164)
TEAL_L = (204, 240, 239)
AMBER = (245, 158, 11)
AMBER_L = (254, 239, 205)
RED = (229, 72, 77)
RED_L = (253, 226, 227)
GREEN = (34, 160, 107)
GREEN_L = (214, 242, 228)
INK = (27, 36, 48)
MUTED = (91, 107, 127)
LINE = (203, 213, 225)
WHITE = (255, 255, 255)


def _font(names, size):
    for n in names:
        for d in ("/usr/share/fonts/truetype/liberation/", "/usr/share/fonts/truetype/dejavu/"):
            p = d + n
            if os.path.exists(p):
                return ImageFont.truetype(p, size * S)
    return ImageFont.load_default()


_cache = {}


def F(size, bold=False, mono=False):
    key = (size, bold, mono)
    if key not in _cache:
        if mono:
            names = ["LiberationMono-Bold.ttf" if bold else "LiberationMono-Regular.ttf",
                     "DejaVuSansMono-Bold.ttf" if bold else "DejaVuSansMono.ttf"]
        else:
            names = ["LiberationSans-Bold.ttf" if bold else "LiberationSans-Regular.ttf",
                     "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"]
        _cache[key] = _font(names, size)
    return _cache[key]


class Canvas:
    def __init__(self):
        self.im = Image.new("RGB", (W * S, H * S), BG)
        self.d = ImageDraw.Draw(self.im)

    # all coordinates in output pixels
    def box(self, x, y, w, h, fill=WHITE, outline=LINE, r=12, width=2):
        self.d.rounded_rectangle([x * S, y * S, (x + w) * S, (y + h) * S], radius=r * S, fill=fill,
                                 outline=outline, width=width * S if outline else 0)

    def text(self, x, y, s, size=16, color=INK, bold=False, mono=False, anchor="la"):
        self.d.text((x * S, y * S), s, font=F(size, bold, mono), fill=color, anchor=anchor)

    def tw(self, s, size=16, bold=False, mono=False):
        b = self.d.textbbox((0, 0), s, font=F(size, bold, mono))
        return (b[2] - b[0]) / S

    def line(self, pts, color=LINE, width=3):
        self.d.line([(px * S, py * S) for px, py in pts], fill=color, width=width * S, joint="curve")

    def arrow(self, x1, y1, x2, y2, color=LINE, width=3, head=9):
        self.line([(x1, y1), (x2, y2)], color, width)
        a = math.atan2(y2 - y1, x2 - x1)
        p = [(x2, y2), (x2 - head * math.cos(a - 0.45), y2 - head * math.sin(a - 0.45)),
             (x2 - head * math.cos(a + 0.45), y2 - head * math.sin(a + 0.45))]
        self.d.polygon([(px * S, py * S) for px, py in p], fill=color)

    def dot(self, x, y, r, fill, outline=None):
        self.d.ellipse([(x - r) * S, (y - r) * S, (x + r) * S, (y + r) * S], fill=fill,
                       outline=outline, width=2 * S if outline else 0)

    def pill(self, x, y, s, fill=NAVY, color=WHITE, size=13, bold=True, mono=False, pad=10, anchor="mm"):
        w = self.tw(s, size, bold, mono) + pad * 2
        h = size + 12
        if anchor == "mm":
            x0, y0 = x - w / 2, y - h / 2
        else:
            x0, y0 = x, y
        self.box(x0, y0, w, h, fill=fill, outline=None, r=h / 2)
        self.text(x0 + w / 2, y0 + h / 2, s, size, color, bold, mono, anchor="mm")
        return w

    def check(self, x, y, ok=True, r=11):
        self.dot(x, y, r, GREEN if ok else RED)
        if ok:
            self.line([(x - 5, y), (x - 1, y + 4), (x + 6, y - 5)], WHITE, 3)
        else:
            self.line([(x - 5, y - 5), (x + 5, y + 5)], WHITE, 3)
            self.line([(x - 5, y + 5), (x + 5, y - 5)], WHITE, 3)

    def frame(self):
        return self.im.resize((W, H), Image.LANCZOS)


def ease(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def lerp(a, b, t):
    return a + (b - a) * t


def along(points, t):
    """Position along a polyline, t in 0..1."""
    segs = [(points[i], points[i + 1]) for i in range(len(points) - 1)]
    lens = [math.dist(a, b) for a, b in segs]
    total = sum(lens) or 1
    d = ease(min(1.0, t / 0.6)) * total
    for (a, b), L in zip(segs, lens):
        if d <= L:
            f = d / L if L else 0
            return lerp(a[0], b[0], f), lerp(a[1], b[1], f)
        d -= L
    return points[-1]


def save(name, frames, ms=None):
    """frames[0] is the full-state poster; the video starts at frame 1 and loops cleanly."""
    import subprocess
    import imageio_ffmpeg
    base = os.path.join(OUT, name.replace(".gif", ""))
    frames[-1].save(base + "_poster.png")
    cmd = [imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
           "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "20",
           "-pix_fmt", "yuv420p", "-movflags", "+faststart", base + ".mp4"]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for fr in frames[1:]:
        proc.stdin.write(fr.tobytes())
    proc.stdin.close()
    proc.wait()
    print(f"{base}.mp4: {len(frames) - 1} frames, {(len(frames) - 1) / FPS:.1f} s, "
          f"{os.path.getsize(base + '.mp4') / 1e6:.1f} MB", flush=True)


def header(c, title, sub):
    c.text(40, 30, title, 26, NAVY, True)
    c.text(40, 66, sub, 15, MUTED)


def caption(c, step, total, text, color=TEAL):
    c.box(40, 640, 1200, 52, fill=PANEL, outline=None, r=12)
    c.pill(78, 666, f"{step}/{total}", fill=color, size=13)
    c.text(112, 666, text, 17, INK, anchor="lm")


# ----------------------------------------------------------------------------------------------------
# 1. Telemetry data flow (UC1)
# ----------------------------------------------------------------------------------------------------
def telemetry():
    edge = [  # (x, y, title, subtitle, accent)
        (60, 150, "CAN bus", "vcan0 sim / can0 PCAN", NAVY),
        (262, 150, "can-feeder", "decode DBC bytes", TEAL),
        (464, 150, "KUKSA Databroker", "COVESA VSS, gRPC :55555", TEAL),
        (666, 150, "vehicle-gateway", "Eclipse Velocitas 1.1.0", TEAL),
        (868, 150, "Mosquitto (local)", "MQTT :1883", NAVY),
        (1070, 150, "sdv-uplink", "MQTT over WSS", NAVY),
    ]
    hub = [
        (1070, 430, "Tailscale Funnel", "HTTPS :443 public", AMBER),
        (868, 430, "Caddy", "reverse proxy :8080", NAVY),
        (666, 430, "Mosquitto (hub)", "per-vehicle ACL", NAVY),
        (464, 430, "Fleet Hub API", "FastAPI + PostgreSQL 16", TEAL),
        (262, 430, "WebSocket /ws", "push to clients", TEAL),
        (60, 430, "Mobile app + web", "Flutter / dashboard", GREEN),
    ]
    bw, bh = 170, 78
    stages = [
        ("CAN frame 0x12910109 every 100 ms: 01 23 38 FF 00 56 8C 00", "01 23 38 FF 00 56 8C 00"),
        ("Feeder decodes bytes: gear D, throttle 35 %, steering -20.0 deg, SoC 86 %, 6.0 km/h", "gear=D thr=35 steer=-20.0 soc=86 v=6.0"),
        ("KUKSA serves standard VSS paths, e.g. Vehicle.Speed, ...TractionBattery.StateOfCharge.Current", "Vehicle.Speed = 6.0"),
        ("Velocitas gateway publishes only changes (deadbands), max 20 Hz, plus a 1 s keyframe", '{"s":{"Vehicle.Speed":6.0}}'),
        ("Local broker: topic sdv/fleet/APM-DBW-01/live (in-vehicle cockpit reads here too)", "sdv/fleet/APM-DBW-01/live"),
        ("sdv-uplink keeps ONE persistent MQTT session to the hub over secure WebSocket", "wss://hub.example.com/mqtt"),
        ("Tailscale Funnel: public HTTPS endpoint hub.example.com on the Jetson", "HTTPS :443 -> 127.0.0.1:8080"),
        ("Caddy routes /mqtt to the hub broker; other paths: /api, /ws, /v2, OTA downloads", "/mqtt"),
        ("Hub broker: the vehicle may only use its own topic tree sdv/fleet/APM-DBW-01/#", "user APM-DBW-01 -> own topics only"),
        ("Hub API keeps the latest state in memory and stores samples in PostgreSQL", "latest state + PostgreSQL sample"),
        ("WebSocket pushes the change to every subscribed client", "WebSocket -> clients"),
        ("Phone and dashboard update: measured median about 1.2 s vehicle -> hub over 5G hotspot", "6.0 km/h | D | SoC 86 %"),
    ]
    nodes = edge + hub
    centers = [(x + bw / 2, y + bh / 2) for x, y, *_ in nodes]
    per = int(STAGE_S * FPS)
    frames = []
    total = len(stages) * per
    for f in range(total + int(HOLD_S * FPS)):
        f_ = f
        f = min(f, total - 1) if f >= total else f
        c = Canvas()
        header(c, "Use case 1 - live telemetry, CAN to phone",
               "Every value is from the running demonstrator: DBW status frame, VSS paths, topics and ports")
        c.box(40, 118, 1200, 150, fill=PANEL, outline=None, r=16)
        c.text(56, 126, "VEHICLE EDGE  -  Eclipse Leda VM (APM-DBW-01)", 12, MUTED, True)
        c.box(40, 398, 1200, 150, fill=PANEL, outline=None, r=16)
        c.text(56, 406, "FLEET HUB  -  NVIDIA Jetson AGX Orin, Docker Compose", 12, MUTED, True)
        stage = f // per
        t = (f % per) / per
        for i in range(len(nodes) - 1):
            (ax, ay), (bx, by) = centers[i], centers[i + 1]
            col = TEAL if i < stage else LINE
            if i == 5:
                c.arrow(ax, ay + bh / 2, bx, by - bh / 2 - 2, col, 3)
            elif i < 5:
                c.arrow(ax + bw / 2, ay, bx - bw / 2 - 2, by, col, 3)
            else:
                c.arrow(ax - bw / 2, ay, bx + bw / 2 + 2, by, col, 3)
        # local cockpit branch
        c.arrow(centers[4][0], 150 + bh, centers[4][0], 300, LINE, 2)
        c.box(868, 300, 170, 40, fill=GREEN_L, outline=None, r=10)
        c.text(953, 320, "in-vehicle cockpit (local)", 12, GREEN, True, anchor="mm")
        for i, (x, y, title, sub, acc) in enumerate(nodes):
            active = i == stage
            done = i < stage
            c.box(x, y, bw, bh, fill=WHITE, outline=acc if (active or done) else LINE, r=12,
                  width=4 if active else 2)
            c.dot(x + 18, y + 22, 7, acc if (active or done or f == 0) else LINE)
            c.text(x + 32, y + 22, title, 14, INK, True, anchor="lm")
            c.text(x + 14, y + 52, sub, 11, MUTED, anchor="lm")
        # travelling packet
        if stage < len(nodes) - 1:
            a, b = centers[stage], centers[stage + 1]
            if stage == 5:
                pts = [(a[0], a[1] + bh / 2), (b[0], b[1] - bh / 2)]
            elif stage < 5:
                pts = [(a[0] + bw / 2, a[1]), (b[0] - bw / 2, b[1])]
            else:
                pts = [(a[0] - bw / 2, a[1]), (b[0] + bw / 2, b[1])]
            px, py = along(pts, t)
        else:
            px, py = centers[-1][0], centers[-1][1] - bh / 2 - 4
        label = stages[stage][1]
        c.dot(px, py, 10, AMBER, WHITE)
        c.box(420, 566, 820, 56, fill=WHITE, outline=AMBER, r=12, width=2)
        c.text(440, 594, "PAYLOAD NOW", 12, AMBER, True, anchor="lm")
        c.text(560, 594, label, 18, NAVY, True, mono=True, anchor="lm")
        c.box(40, 566, 360, 56, fill=WHITE, outline=LINE, r=12, width=2)
        c.text(58, 594, "vehicle -> hub: median ~1.2 s (5G hotspot)", 13, MUTED, True, anchor="lm")
        caption(c, stage + 1, len(stages), stages[stage][0])
        frames.append(c.frame())
    save("01_telemetry_flow.gif", frames)


# ----------------------------------------------------------------------------------------------------
# 2. CAN frame decode (byte layout -> VSS)
# ----------------------------------------------------------------------------------------------------
def can_decode():
    bytes_ = ["01", "23", "38", "FF", "00", "56", "8C", "00"]
    groups = [  # (byte indexes, meaning, decoded, VSS path)
        ([0], "gear", "0x01 -> Drive (1)", "Vehicle.Powertrain.Transmission.CurrentGear = 1"),
        ([1], "throttle %", "0x23 -> 35 %", "Vehicle.OBD.ThrottlePosition = 35"),
        ([2, 3], "steering int16 LE x0.1", "0xFF38 = -200 -> -20.0 deg", "Vehicle.Chassis.SteeringWheel.Angle = -20"),
        ([4], "brake %", "0x00 -> 0 %", "Vehicle.Chassis.Brake.PedalPosition = 0"),
        ([5], "battery SoC %", "0x56 -> 86 %", "Vehicle.Powertrain.TractionBattery.StateOfCharge.Current = 86"),
        ([6, 7], "speed uint16 LE x6/140", "0x008C = 140 -> 6.0 km/h", "Vehicle.Speed = 6.0"),
    ]
    cols = [NAVY, TEAL, AMBER, RED, GREEN, (124, 58, 237)]
    per = int(2.4 * FPS)
    frames = []
    for f in range(len(groups) * per + int(HOLD_S * FPS)):
        c = Canvas()
        header(c, "Decoding the drive-by-wire status frame",
               "Extended CAN id 0x12910109, 8 bytes, 10 Hz - the same layout on the simulator and the real PCAN bus")
        g = min(f // per, len(groups) - 1)
        showall = f >= len(groups) * per or f == 0
        x0, y0, bw = 150, 140, 118
        c.text(40, y0 + 40, "bytes", 15, MUTED, True)
        for i, b in enumerate(bytes_):
            owner = next(k for k, gr in enumerate(groups) if i in gr[0])
            lit = showall or owner <= g
            c.box(x0 + i * (bw + 10), y0, bw, 80, fill=cols[owner] if lit else PANEL,
                  outline=None, r=10)
            c.text(x0 + i * (bw + 10) + bw / 2, y0 + 34, b, 30, WHITE if lit else MUTED, True, True, "mm")
            c.text(x0 + i * (bw + 10) + bw / 2, y0 + 66, f"byte {i}", 11, WHITE if lit else MUTED, anchor="mm")
        for k, (idx, meaning, dec, vss) in enumerate(groups):
            y = 268 + k * 58
            vis = showall or k <= g
            if not vis:
                continue
            col = cols[k]
            cur = (k == g) and not showall
            c.box(40, y, 1200, 48, fill=WHITE, outline=col if cur else LINE, r=10, width=3 if cur else 2)
            c.dot(62, y + 24, 8, col)
            c.text(80, y + 24, meaning, 15, INK, True, anchor="lm")
            c.text(330, y + 24, dec, 15, INK, mono=True, anchor="lm")
            c.arrow(640, y + 24, 680, y + 24, col, 3)
            c.text(690, y + 24, vss, 14, NAVY, True, anchor="lm")
            if cur:
                xs = [x0 + i * (bw + 10) + bw / 2 for i in idx]
                c.line([(sum(xs) / len(xs), y0 + 80), (sum(xs) / len(xs), y - 4)], col, 2)
        frames.append(c.frame())
    save("02_can_decode.gif", frames)


# ----------------------------------------------------------------------------------------------------
# A/B partition widget shared by the OTA animations
# ----------------------------------------------------------------------------------------------------
def slots(c, x, y, a_ver, b_ver, booted, b_state, a_state="good", fill_b=1.0, note=""):
    c.text(x, y - 26, "Disk (VMware SATA)", 13, MUTED, True)
    parts = [("ESP", "boot entries", 110, PANEL, MUTED, None),
             ("rescue", "", 80, PANEL, MUTED, None),
             ("Slot A  /dev/sda4", a_ver, 230, None, None, "A"),
             ("Slot B  /dev/sda5", b_ver, 230, None, None, "B"),
             ("/data  6 GB", "apps, config, OTA state", 180, PANEL, MUTED, None)]
    cx = x
    for name, sub, w, fill, col, sl in parts:
        if sl:
            st = a_state if sl == "A" else b_state
            fill = {"good": GREEN_L, "bad": RED_L, "trial": AMBER_L, "writing": TEAL_L, "idle": PANEL}[st]
            outline = {"good": GREEN, "bad": RED, "trial": AMBER, "writing": TEAL, "idle": LINE}[st]
            c.box(cx, y, w, 96, fill=fill, outline=outline, r=10, width=4 if booted == sl else 2)
            if sl == "B" and st == "writing":
                c.box(cx + 8, y + 70, (w - 16) * fill_b, 14, fill=TEAL, outline=None, r=7)
            c.text(cx + 12, y + 20, name, 13, INK, True, anchor="lm")
            c.text(cx + 12, y + 48, sub, 18, INK, True, anchor="lm")
            tag = {"good": "good", "bad": "bad", "trial": "trial boot", "writing": "writing", "idle": "inactive"}[st]
            c.pill(cx + w - 50, y + 20, tag, fill=outline if st != "idle" else MUTED, size=11)
            if booted == sl:
                c.pill(cx + w / 2, y + 116, "BOOTED", fill=NAVY, size=12)
        else:
            c.box(cx, y, w, 96, fill=fill, outline=LINE, r=10)
            c.text(cx + 10, y + 20, name, 13, INK, True, anchor="lm")
            c.text(cx + 10, y + 46, sub, 10, MUTED, anchor="lm")
        cx += w + 8
    if note:
        c.text(x, y + 150, note, 14, MUTED)


def phone(c, x, y, title, body, button=None, pressed=False):
    c.box(x, y, 190, 300, fill=NAVY, outline=None, r=26)
    c.box(x + 10, y + 26, 170, 250, fill=WHITE, outline=None, r=14)
    c.text(x + 95, y + 14, "APM-DBW-01", 10, WHITE, True, anchor="mm")
    c.text(x + 95, y + 56, title, 14, NAVY, True, anchor="mm")
    for i, line in enumerate(body):
        c.text(x + 95, y + 92 + i * 22, line, 12, INK, anchor="mm")
    if button:
        c.box(x + 28, y + 210, 134, 42, fill=TEAL if not pressed else GREEN, outline=None, r=21)
        c.text(x + 95, y + 231, button, 14, WHITE, True, anchor="mm")
        if pressed:
            c.dot(x + 120, y + 236, 16, None, WHITE)


# ----------------------------------------------------------------------------------------------------
# 3. OS update with consent (UC5) - trial boot and confirmation
# ----------------------------------------------------------------------------------------------------
def ota_consent():
    states = ["release", "downloading", "offered", "installing", "restart_required", "verifying", "success"]
    labels = ["Release in hawkBit", "Background download", "Driver consent", "Install into slot B",
              "Restart", "Trial boot + health check", "Confirmed"]
    capt = [
        "Engineer publishes signed RAUC bundle 'leda-os 3.1.x' (minimal image, 180 MB) to APM-DBW-01 in hawkBit",
        "OTA agent polls every 30 s, downloads over HTTPS - resumes after dropped connections, checks SHA-256",
        "Nothing is installed without consent: app shows Install now / when parked / later",
        "RAUC verifies the KLE SDV signature + compatible string, writes the INACTIVE slot B - car keeps running on A",
        "Restart now: slot script sets a ONE-SHOT boot entry (EFI LoaderEntryOneShot) - slot A stays the default",
        "Health check within 180 s: KUKSA reachable, local MQTT, all apps running, vehicle data flowing",
        "All checks pass: RAUC marks B good and makes it the permanent default - update complete",
    ]
    per = int(3.0 * FPS)
    frames = []
    for f in range(len(states) * per + int(HOLD_S * FPS)):
        c = Canvas()
        s = min(f // per, len(states) - 1)
        t = (f % per) / per if f < len(states) * per else 1.0
        if f == 0:
            s, t = 6, 1.0
        header(c, "Use case 5 - OS update over the internet, with driver consent",
               "hawkBit (Jetson) -> OTA agent -> RAUC A/B with trial boot. Unhealthy updates roll back on their own.")
        # stepper
        for i, lab in enumerate(labels):
            x = 60 + i * 172
            col = TEAL if i < s else (AMBER if i == s else LINE)
            c.dot(x + 12, 128, 13, col)
            c.text(x + 12, 128, str(i + 1), 13, WHITE, True, anchor="mm")
            if i < len(labels) - 1:
                c.line([(x + 28, 128), (x + 168, 128)], TEAL if i < s else LINE, 3)
            c.text(x - 2, 156, lab, 12, INK if i <= s else MUTED, i == s, anchor="la")
        # partitions
        b_state, booted, b_ver, a_ver, fb = "idle", "A", "3.0.0 (old)", "3.0.0", 1.0
        if s >= 3:
            b_state, b_ver = "writing", "3.1.x"
            fb = t if s == 3 else 1.0
        if s >= 4:
            b_state = "trial" if s < 6 else "good"
        if s >= 5:
            booted = "B"
        slots(c, 60, 260, a_ver, b_ver, booted, b_state, "good", fb,
              note="Slot sizes: A 3.0.0 full image | B 763,421,696 bytes -> minimal bundles (709 MB image) fit both slots")
        # right side context
        if s == 1:
            c.text(980, 230, "download", 13, MUTED, True)
            c.box(980, 252, 240, 22, fill=PANEL, outline=None, r=11)
            c.box(980, 252, 240 * t, 22, fill=TEAL, outline=None, r=11)
            c.text(1100, 290, f"{int(t * 180)} / 180 MB", 14, INK, True, anchor="mm")
            if 0.45 < t < 0.6:
                c.pill(1100, 330, "connection dropped - resuming", fill=AMBER, size=12)
        if s == 2:
            phone(c, 1010, 200, "Update ready", ["leda-os 3.1.x", "180 MB, restart needed"], "Install now",
                  pressed=t > 0.6)
        if s == 4:
            phone(c, 1010, 200, "Installed", ["Restart to finish"], "Restart now", pressed=t > 0.5)
        if s == 5:
            checks = ["KUKSA :55555", "local MQTT :1883", "all apps running", "vehicle data flowing"]
            for i, ch in enumerate(checks):
                ok = t > (i + 1) * 0.2
                c.box(990, 230 + i * 50, 230, 40, fill=WHITE, outline=LINE, r=10)
                if ok:
                    c.check(1010, 250 + i * 50, True)
                else:
                    c.dot(1010, 250 + i * 50, 11, LINE)
                c.text(1030, 250 + i * 50, ch, 13, INK, anchor="lm")
        if s == 6:
            c.box(990, 230, 230, 120, fill=GREEN_L, outline=GREEN, r=14, width=3)
            c.check(1020, 262, True, 15)
            c.text(1044, 262, "rauc mark-good", 15, GREEN, True, anchor="lm")
            c.text(1004, 300, "B is the new default", 13, INK, anchor="lm")
            c.text(1004, 326, "state: success", 13, INK, mono=True, anchor="lm")
        caption(c, s + 1, len(states), capt[s])
        frames.append(c.frame())
    save("03_ota_consent.gif", frames)


# ----------------------------------------------------------------------------------------------------
# 4. Automatic rollback (UC6) - the real 30 Nov 2026 event
# ----------------------------------------------------------------------------------------------------
def rollback():
    steps = [
        ("17:44", "Download of leda-os 3.1.4 (180 MB) resumed after the VM reconnected", "downloading"),
        ("17:53", "Driver consent -> RAUC writes slot B, signature verified", "installing"),
        ("17:56", "Restart now: one-shot boot into slot B (the boot-switch fix works)", "restart"),
        ("17:58", "3.1.4 runs on B - but databroker cannot start: old snapshot on shared /data", "trial"),
        ("18:01", "Health check FAILS (kuksa) -> mark B bad, re-activate A, reboot", "fail"),
        ("18:03", "Back on 3.0.0 - 12/12 containers running, health OK, state rolled_back", "back"),
    ]
    per = int(3.4 * FPS)
    frames = []
    for f in range(len(steps) * per + int(HOLD_S * FPS)):
        c = Canvas()
        s = min(f // per, len(steps) - 1)
        t = (f % per) / per if f < len(steps) * per else 1.0
        if f == 0:
            s, t = 5, 1.0
        header(c, "Use case 6 - automatic rollback, recorded on 30 Nov 2026",
               "Real update log of vehicle APM-DBW-01: an unhealthy OS update was detected and undone with no human action")
        # timeline
        for i, (tm, txt, _) in enumerate(steps):
            y = 120 + i * 40
            col = RED if (i == 4 and s >= 4) else (TEAL if i < s else (AMBER if i == s else LINE))
            if i == 5 and s == 5:
                col = GREEN
            c.dot(60, y + 12, 9, col)
            if i < len(steps) - 1:
                c.line([(60, y + 22), (60, y + 42)], LINE, 2)
            c.text(80, y + 12, tm, 14, INK if i <= s else MUTED, True, anchor="lm")
            c.text(140, y + 12, txt, 14, INK if i <= s else MUTED, i == s, anchor="lm")
        a_state, b_state, booted, b_ver, fb = "good", "idle", "A", "3.0.0", 1.0
        key = steps[s][2]
        if key in ("installing",):
            b_state, b_ver, fb = "writing", "3.1.4", t
        if key in ("restart", "trial"):
            b_state, b_ver, booted = "trial", "3.1.4", "B"
        if key == "fail":
            b_state, b_ver, booted = "bad", "3.1.4", ("B" if t < 0.5 else "A")
        if key == "back":
            b_state, b_ver, booted = "bad", "3.1.4", "A"
        slots(c, 60, 400, "3.0.0", b_ver, booted, b_state, a_state, fb)
        if key in ("trial", "fail"):
            checks = [("KUKSA :55555", False), ("local MQTT", True), ("apps running", True), ("vehicle data", False)]
            for i, (ch, ok) in enumerate(checks):
                c.box(1000, 380 + i * 46, 220, 38, fill=WHITE, outline=LINE, r=10)
                c.check(1020, 399 + i * 46, ok)
                c.text(1040, 399 + i * 46, ch, 13, INK, anchor="lm")
        if key == "back":
            c.box(1000, 390, 220, 150, fill=GREEN_L, outline=GREEN, r=14, width=3)
            c.text(1110, 420, "12 / 12", 34, GREEN, True, anchor="mm")
            c.text(1110, 458, "containers running", 13, INK, anchor="mm")
            c.text(1110, 490, "health OK on 3.0.0", 13, INK, anchor="mm")
            c.text(1110, 516, "slot B marked bad", 13, RED, True, anchor="mm")
        caption(c, s + 1, len(steps), steps[s][1], color=RED if key == "fail" else TEAL)
        frames.append(c.frame())
    save("04_rollback.gif", frames)


# ----------------------------------------------------------------------------------------------------
# 5. App update without reboot (UC4) via Symphony + hawkBit + Kanto
# ----------------------------------------------------------------------------------------------------
def app_update():
    nodes = [
        (60, 170, "Eclipse Symphony 0.49.4", "Instance: cockpit 1.0.3 -> apm-dbw-01", NAVY),
        (360, 170, "symphony-bridge", "HTTP target provider, idempotent", NAVY),
        (660, 170, "Eclipse hawkBit 1.2.1", "distribution set type 'app'", TEAL),
        (960, 170, "OTA agent (vehicle)", "polls DDI every 30 s", TEAL),
        (960, 400, "Driver consent", "app / dashboard", GREEN),
        (660, 400, "Hub registry", "sdv/sdv-cockpit:1.0.3", NAVY),
        (360, 400, "Eclipse Kanto", "stop old -> create -> start new", TEAL),
        (60, 400, "Vehicle keeps running", "no reboot, OS unchanged", GREEN),
    ]
    capt = [
        "Desired state in Symphony: 'vehicle APM-DBW-01 should run cockpit 1.0.3'",
        "Symphony's HTTP provider calls our bridge; re-applies are ignored (already offered)",
        "Bridge creates the software module + app distribution set and assigns it as a SOFT update",
        "Vehicle agent sees the offer on its next poll and downloads the small app manifest",
        "Driver approves - consent is required for app updates too",
        "Kanto pulls the image from the hub registry (read-only from the internet, cached layers reused)",
        "Kanto swaps the container; on failure the previous manifest is restored automatically",
        "Done in about a minute: 6 app updates delivered this way (gateway 1.1.0, OpenSOVD, cockpit 1.0.0-1.0.3)",
    ]
    bw, bh = 250, 82
    per = int(2.8 * FPS)
    frames = []
    for f in range(len(nodes) * per + int(HOLD_S * FPS)):
        c = Canvas()
        s = min(f // per, len(nodes) - 1)
        t = (f % per) / per if f < len(nodes) * per else 1.0
        if f == 0:
            s, t = 7, 1.0
        header(c, "Use case 4 - app update without restarting the vehicle",
               "Orchestration by Eclipse Symphony, delivery by Eclipse hawkBit, runtime by Eclipse Kanto")
        centers = [(x + bw / 2, y + bh / 2) for x, y, *_ in nodes]
        for i in range(len(nodes) - 1):
            (ax, ay), (bx, by) = centers[i], centers[i + 1]
            col = TEAL if i < s else LINE
            if i == 3:
                c.arrow(ax, ay + bh / 2, bx, by - bh / 2 - 2, col)
            elif i < 3:
                c.arrow(ax + bw / 2, ay, bx - bw / 2 - 2, by, col)
            else:
                c.arrow(ax - bw / 2, ay, bx + bw / 2 + 2, by, col)
        for i, (x, y, title, sub, acc) in enumerate(nodes):
            on = i <= s
            c.box(x, y, bw, bh, fill=WHITE, outline=acc if on else LINE, r=12, width=4 if i == s else 2)
            c.dot(x + 20, y + 26, 8, acc if on else LINE)
            c.text(x + 36, y + 26, title, 15, INK, True, anchor="lm")
            c.text(x + 16, y + 58, sub, 12, MUTED, anchor="lm")
        if s < len(nodes) - 1:
            a, b = centers[s], centers[s + 1]
            if s == 3:
                pts = [(a[0], a[1] + bh / 2), (b[0], b[1] - bh / 2)]
            elif s < 3:
                pts = [(a[0] + bw / 2, a[1]), (b[0] - bw / 2, b[1])]
            else:
                pts = [(a[0] - bw / 2, a[1]), (b[0] + bw / 2, b[1])]
            px, py = along(pts, t)
            c.dot(px, py, 9, AMBER, WHITE)
        # uptime ticker shows the OS never restarts
        up = 3 * 3600 + 12 * 60 + int(f / FPS * 7)
        c.box(60, 530, 400, 70, fill=GREEN_L, outline=None, r=14)
        c.text(80, 552, "Vehicle OS uptime", 13, GREEN, True)
        c.text(80, 576, f"{up // 3600:02d}:{up % 3600 // 60:02d}:{up % 60:02d}  - no restart", 18, INK, True, mono=True)
        ver = "1.0.3" if s >= 6 and (s > 6 or t > 0.5) else "1.0.2"
        c.box(500, 530, 330, 70, fill=PANEL, outline=None, r=14)
        c.text(520, 552, "cockpit container", 13, MUTED, True)
        c.text(520, 576, f"running {ver}", 18, NAVY, True)
        caption(c, s + 1, len(nodes), capt[s])
        frames.append(c.frame())
    save("05_app_update.gif", frames)


# ----------------------------------------------------------------------------------------------------
# 6. Remote diagnostics (UC3) round trip + fault push
# ----------------------------------------------------------------------------------------------------
def diagnostics():
    left, mid, right = 60, 470, 880
    capt = [
        "Engineer opens Fault History in the app -> GET /api/v1/vehicles/APM-DBW-01/diag/faults",
        "Hub API publishes diag/req {id, resource:'faults'} to the vehicle over the existing MQTT session",
        "sdv-diag-agent reads local sources: KUKSA, Kanto, journald, CAN state, RAUC, OpenSOVD :7690",
        "Answer returns on diag/res/{id}; the API replies to the app (timeout: HTTP 504)",
        "Independently, the agent RAISES faults as events, e.g. F-CAN-SILENT when CAN stops for 2 s",
        "Faults are pushed live to every client and cleared automatically when the condition ends",
    ]
    per = int(3.0 * FPS)
    frames = []
    for f in range(len(capt) * per + int(HOLD_S * FPS)):
        c = Canvas()
        s = min(f // per, len(capt) - 1)
        t = (f % per) / per if f < len(capt) * per else 1.0
        if f == 0:
            s, t = 5, 1.0
        header(c, "Use case 3 - remote diagnostics on demand",
               "Request/response over the vehicle's single MQTT session; no inbound port is opened on the vehicle")
        c.box(left, 130, 330, 420, fill=PANEL, outline=None, r=16)
        c.text(left + 16, 150, "CLIENT", 12, MUTED, True)
        c.box(mid, 130, 330, 420, fill=PANEL, outline=None, r=16)
        c.text(mid + 16, 150, "FLEET HUB (Jetson)", 12, MUTED, True)
        c.box(right, 130, 340, 420, fill=PANEL, outline=None, r=16)
        c.text(right + 16, 150, "VEHICLE  APM-DBW-01", 12, MUTED, True)
        phone(c, left + 70, 180, "Diagnostics",
              ["components  faults", "can  system  ota", "logs  sovd"] if s < 3 else
              (["0 active faults", "history: 5 events"] if s == 3 else ["F-CAN-SILENT", "No CAN data > 2 s",
                                                                       "severity: warning"]))
        c.box(mid + 30, 200, 270, 60, fill=WHITE, outline=TEAL if s in (0, 1, 3) else LINE, r=10,
              width=3 if s in (0, 1, 3) else 2)
        c.text(mid + 165, 230, "Hub API  /diag/{resource}", 14, INK, True, anchor="mm")
        c.box(mid + 30, 300, 270, 60, fill=WHITE, outline=TEAL if s in (1, 3, 4, 5) else LINE, r=10,
              width=3 if s in (1, 4) else 2)
        c.text(mid + 165, 330, "Mosquitto hub (MQTT)", 14, INK, True, anchor="mm")
        c.box(mid + 30, 400, 270, 60, fill=WHITE, outline=TEAL if s == 5 else LINE, r=10)
        c.text(mid + 165, 430, "WebSocket push", 14, INK, True, anchor="mm")
        c.box(right + 25, 200, 290, 60, fill=WHITE, outline=TEAL if s in (2, 4) else LINE, r=10,
              width=3 if s in (2, 4) else 2)
        c.text(right + 170, 230, "sdv-diag-agent", 15, INK, True, anchor="mm")
        srcs = ["KUKSA", "Kanto", "journald", "CAN", "RAUC", "OpenSOVD"]
        for i, sname in enumerate(srcs):
            x = right + 25 + (i % 3) * 98
            y = 290 + (i // 3) * 54
            lit = s == 2 and t > i / 6
            c.box(x, y, 92, 44, fill=TEAL_L if lit else WHITE, outline=TEAL if lit else LINE, r=8)
            c.text(x + 46, y + 22, sname, 12, INK, True, anchor="mm")
        # packets
        def pkt(pts, label, col=AMBER):
            px, py = along(pts, t)
            c.dot(px, py, 9, col, WHITE)
            c.pill(px, py - 24, label, fill=NAVY, size=11, mono=True)
        if s == 0:
            pkt([(left + 260, 330), (mid + 30, 230)], "GET /diag/faults")
        elif s == 1:
            pkt([(mid + 300, 330), (right + 25, 230)], "diag/req")
        elif s == 3:
            pkt([(right + 25, 230), (mid + 300, 330), (mid + 30, 230), (left + 260, 330)], "diag/res")
        elif s == 4:
            pkt([(right + 25, 230), (mid + 300, 330)], "event/F-CAN-SILENT", RED)
        elif s == 5:
            pkt([(mid + 30, 430), (left + 260, 330)], "raised", RED)
        caption(c, s + 1, len(capt), capt[s], color=RED if s >= 4 else TEAL)
        frames.append(c.frame())
    save("06_diagnostics.gif", frames)


if __name__ == "__main__":
    only = sys.argv[2:] or ["telemetry", "can_decode", "ota_consent", "rollback", "app_update", "diagnostics"]
    for fn in only:
        globals()[fn]()
