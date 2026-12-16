#!/usr/bin/env python3
"""sdv-cockpit: in-vehicle instrument cluster, read from the vehicle's local MQTT broker (no internet needed).

Two outputs from the same data:
  * vehicle screen: draws straight to the Linux framebuffer /dev/fb0 on virtual terminal tty1 (no desktop
    needed). Space or Esc opens a login console; pressing both Shift keys returns.
  * web view: http://<vehicle-ip>:8090
If there is no usable framebuffer the web view keeps working and the container stays up.
"""
import fcntl
import glob
import json
import logging
import math
import mmap
import os
import select
import signal
import struct
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from PIL import Image, ImageDraw, ImageFont

logging.basicConfig(level=logging.INFO, format="%(asctime)s cockpit %(levelname)s %(message)s")
log = logging.getLogger("cockpit")

SIG = {"Vehicle.Speed": "speed", "Vehicle.Powertrain.TractionBattery.StateOfCharge.Current": "soc",
       "Vehicle.Powertrain.Transmission.CurrentGear": "gear", "Vehicle.Chassis.SteeringWheel.Angle": "steer",
       "Vehicle.OBD.ThrottlePosition": "throttle", "Vehicle.Chassis.Brake.PedalPosition": "brake"}
state = {k: None for k in SIG.values()}
state.update(can=None, version=None, updated=0.0)

BG, PANEL, FG, DIM = (8, 11, 18), (20, 27, 40), (232, 240, 255), (120, 140, 170)
CYAN, GREEN, AMBER, RED = (0, 224, 255), (60, 220, 130), (255, 180, 40), (255, 70, 70)
W, H = 1280, 720


def ingest(topic, data):
    if topic.endswith("/meta"):
        state["version"] = data.get("sw_version")
        return
    if topic.endswith("/live"):
        for path, value in data.get("s", {}).items():
            if path in SIG:
                state[SIG[path]] = value
    elif topic.endswith("/summary"):
        for key in ("speed", "soc", "gear", "steer"):
            if data.get(key) is not None:
                state[key] = data[key]
        state["can"] = data.get("can_source")
    else:
        return
    state["updated"] = time.time()


def view():
    age = time.time() - state["updated"] if state["updated"] else None
    out = dict(state, gear={0: "P", 1: "D", -1: "R"}.get(state["gear"], "-"))
    out["age"] = None if age is None else round(age, 1)
    out["live"] = age is not None and age < 3
    return out


_fonts = {}


def font(size):
    if size not in _fonts:
        try:
            _fonts[size] = ImageFont.load_default(size=size)
        except TypeError:  # older Pillow
            _fonts[size] = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", size)
    return _fonts[size]


def text(d, x, y, s, size, colour=FG):
    f = font(size)
    box = d.textbbox((0, 0), s, font=f)
    d.text((x - (box[2] - box[0]) / 2 - box[0], y - (box[3] - box[1]) / 2 - box[1]), s, font=f, fill=colour)


def gauge(d, cx, cy, r, value, top, step, label, unit, colour):
    start, sweep = 135, 270
    frac = max(0.0, min(1.0, abs(value or 0) / top))
    box = (cx - r, cy - r, cx + r, cy + r)
    d.arc(box, start, start + sweep, fill=PANEL, width=26)
    if frac > 0:
        d.arc(box, start, start + sweep * frac, fill=colour, width=26)
    for v in range(0, top + 1, step):
        a = math.radians(start + sweep * v / top)
        d.line((cx + (r - 34) * math.cos(a), cy + (r - 34) * math.sin(a),
                cx + (r - 48) * math.cos(a), cy + (r - 48) * math.sin(a)), fill=DIM, width=3)
        text(d, cx + (r - 70) * math.cos(a), cy + (r - 70) * math.sin(a), str(v), 20, DIM)
    a = math.radians(start + sweep * frac)
    d.line((cx, cy, cx + (r - 52) * math.cos(a), cy + (r - 52) * math.sin(a)), fill=RED, width=7)
    d.ellipse((cx - 14, cy - 14, cx + 14, cy + 14), fill=FG)
    text(d, cx, cy + r * 0.45, "--" if value is None else f"{value:.0f}", 68)
    text(d, cx, cy + r * 0.45 + 52, unit, 22, DIM)
    text(d, cx, cy - r - 26, label, 24, DIM)


def wheel(d, cx, cy, r, angle):
    d.ellipse((cx - r, cy - r, cx + r, cy + r), outline=FG, width=9)
    for base in (0, 180, 90):
        a = math.radians(base + (angle or 0))
        d.line((cx, cy, cx + r * math.cos(a), cy + r * math.sin(a)), fill=FG, width=7)
    text(d, cx, cy + r + 28, "--" if angle is None else f"{angle:.0f} deg", 24, DIM)


def render():
    v = view()
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    text(d, W / 2, 34, "ECLIPSE SDV  -  VEHICLE COCKPIT  v1.0.5", 30, CYAN)
    d.ellipse((1100, 24, 1118, 42), fill=GREEN if v["live"] else RED)
    text(d, 1180, 33, "LIVE" if v["live"] else "NO DATA", 24, GREEN if v["live"] else RED)
    mph = None if v["speed"] is None else v["speed"] * 0.621371   # 1.0.5: speed shown in miles per hour
    gauge(d, 300, 350, 230, mph, 75, 15, "SPEED", "mph", CYAN)
    soc = v["soc"]
    colour = GREEN if (soc or 0) > 50 else AMBER if (soc or 0) > 20 else RED
    gauge(d, 980, 350, 230, soc, 100, 20, "BATTERY", "%", colour)
    d.rounded_rectangle((570, 110, 710, 260), radius=24, fill=PANEL)
    text(d, 640, 185, v["gear"], 110, CYAN)
    text(d, 640, 285, "GEAR", 22, DIM)
    wheel(d, 640, 420, 80, v["steer"])
    for x, key, label, c in ((360, "throttle", "THROTTLE", GREEN), (760, "brake", "BRAKE", RED)):
        value = v[key]
        text(d, x + 80, 615, f"{label}  {'--' if value is None else f'{value:.0f} %'}", 22, DIM)
        d.rounded_rectangle((x - 60, 636, x + 220, 662), radius=12, fill=PANEL)
        if value:
            d.rounded_rectangle((x - 60, 636, x - 60 + max(24, 280 * min(value, 100) / 100), 662), radius=12, fill=c)
    text(d, W / 2, 696, f"CAN: {v['can'] or '-'}    OS: {v['version'] or '-'}    Space: console    both Shift keys: back", 20, DIM)
    return img


class Framebuffer:
    KDSETMODE, KD_TEXT, KD_GRAPHICS = 0x4B3A, 0, 1

    def __init__(self):
        sys_dir = "/sys/class/graphics/fb0/"
        read = lambda n: open(sys_dir + n).read().strip()
        self.w, self.h = (int(x) for x in read("virtual_size").split(","))
        self.bpp, self.stride = int(read("bits_per_pixel")), int(read("stride"))
        self.previous = None
        if self.bpp not in (16, 32):
            raise ValueError(f"unsupported {self.bpp} bpp")
        self.fd = os.open("/dev/fb0", os.O_RDWR)
        self.mem = mmap.mmap(self.fd, self.stride * self.h)
        self.tty = None
        try:
            self.tty = os.open("/dev/tty1", os.O_RDWR | os.O_NOCTTY)
        except OSError as exc:
            log.warning("tty1 not available: %s", exc)
        log.info("framebuffer %dx%d %d bpp", self.w, self.h, self.bpp)

    def mode(self, graphics):
        if self.tty is not None:
            try:
                fcntl.ioctl(self.tty, self.KDSETMODE, self.KD_GRAPHICS if graphics else self.KD_TEXT)
            except OSError as exc:
                log.warning("console mode change failed: %s", exc)

    @staticmethod
    def visible():
        try:
            return open("/sys/class/tty/tty0/active").read().strip() == "tty1"
        except OSError:
            return True

    def show(self, img):
        scale = min(self.w / img.width, self.h / img.height)
        size = (int(img.width * scale), int(img.height * scale))
        canvas = Image.new("RGB", (self.w, self.h), BG)
        canvas.paste(img if size == img.size else img.resize(size), ((self.w - size[0]) // 2, (self.h - size[1]) // 2))
        data = canvas.tobytes("raw", "BGRX") if self.bpp == 32 else canvas.convert("BGR;16").tobytes()
        row = self.w * self.bpp // 8
        old = self.previous
        for y in range(self.h):  # writing video memory is the slow part: only rows that changed
            line = data[y * row:(y + 1) * row]
            if old is None or old[y * row:(y + 1) * row] != line:
                self.mem[y * self.stride:y * self.stride + row] = line
        self.previous = data


# Keyboard control without function keys (laptops and VMware often swallow Alt+Fn):
#   on the cockpit : Space or Esc        -> login console (tty2)
#   on the console : both Shift keys     -> back to the cockpit (tty1)
EVENT = struct.Struct("llHHi")  # struct input_event
EV_KEY, KEY_ESC, KEY_SPACE, SHIFTS = 1, 1, 57, {42, 54}
VT_ACTIVATE, VT_WAITACTIVE = 0x5606, 0x5607


def active_tty():
    try:
        with open("/sys/class/tty/tty0/active") as fh:
            return fh.read().strip()
    except OSError:
        return "tty1"


CONSOLE = threading.Lock()  # drawing and console switching must not overlap
KDSETMODE, KD_TEXT, KD_GRAPHICS = 0x4B3A, 0, 1


def leave_graphics_mode():
    """The kernel silently ignores console switches while the visible console is in graphics mode."""
    fd = os.open("/dev/tty1", os.O_RDWR | os.O_NOCTTY)
    try:
        fcntl.ioctl(fd, KDSETMODE, KD_TEXT)
    finally:
        os.close(fd)


def switch_vt(number):
    with CONSOLE:
        _switch_vt(number)


def _switch_vt(number):
    try:
        leave_graphics_mode()
        fd = os.open("/dev/tty0", os.O_RDWR | os.O_NOCTTY)
        try:
            fcntl.ioctl(fd, VT_ACTIVATE, number)
            fcntl.ioctl(fd, VT_WAITACTIVE, number)
        finally:
            os.close(fd)
    except OSError as exc:
        log.warning("console switch failed: %s", exc)


def key_action(code, value, held, tty):
    """Returns the VT to switch to for one key event, or None. 'held' tracks which keys are down."""
    if value == 0:
        held.discard(code)
        return None
    if value != 1:  # auto-repeat
        return None
    held.add(code)
    if tty == "tty1" and code in (KEY_ESC, KEY_SPACE):
        return 2
    if tty != "tty1" and code in SHIFTS and SHIFTS <= held:
        return 1
    return None


def device_name(path):
    try:
        with open(f"/sys/class/input/{os.path.basename(path)}/device/name") as fh:
            return fh.read().strip()
    except OSError:
        return "?"


def key_loop(stop):
    devices, held, scanned = {}, set(), 0.0
    while not stop.is_set():
        if time.monotonic() - scanned > 5:  # pick up keyboards that appear later
            scanned = time.monotonic()
            for path in glob.glob("/dev/input/event*"):
                if path not in devices:
                    try:
                        devices[path] = os.open(path, os.O_RDONLY | os.O_NONBLOCK)
                        log.info("listening for keys on %s (%s); active console: %s", path, device_name(path),
                                 active_tty())
                    except OSError as exc:
                        log.warning("cannot read %s: %s", path, exc)
        if not devices:
            log.warning("no keyboard devices under /dev/input")
            stop.wait(10)
            continue
        ready = select.select(list(devices.values()), [], [], 0.5)[0]
        for fd in ready:
            try:
                data = os.read(fd, EVENT.size * 64)
            except OSError:
                for path in [p for p, f in devices.items() if f == fd]:
                    os.close(devices.pop(path))
                continue
            for offset in range(0, len(data) - EVENT.size + 1, EVENT.size):
                _, _, kind, code, value = EVENT.unpack_from(data, offset)
                if kind == EV_KEY:
                    tty = active_tty()
                    target = key_action(code, value, held, tty)
                    # Only the control keys are ever logged: typed text and passwords must not reach the log.
                    if value == 1 and code in SHIFTS | {KEY_ESC, KEY_SPACE}:
                        log.info("control key %d on %s -> %s", code, tty, f"tty{target}" if target else "no switch")
                    if target:
                        switch_vt(target)
                        log.info("active console now: %s", active_tty())


def screen_loop(stop):
    try:
        fb = Framebuffer()
    except Exception as exc:
        log.warning("no usable vehicle screen (%s); web view on port 8090 only", exc)
        return
    try:
        drawn = None
        while not stop.is_set():
            if not fb.visible():
                drawn, fb.previous = None, None  # the console overwrote the screen: repaint fully on return
                stop.wait(0.2)
                continue
            v = view()
            key = tuple(round(v[k]) if isinstance(v[k], float) else v[k]
                        for k in ("speed", "soc", "gear", "steer", "throttle", "brake", "can", "version", "live"))
            if key != drawn:
                img = render()
                with CONSOLE:
                    if fb.visible():
                        fb.mode(True)
                        fb.show(img)
                        drawn = key
            stop.wait(0.03)
    except Exception:
        log.exception("screen output stopped; web view continues")
    finally:
        fb.mode(False)


PAGE = b"""<!doctype html><meta charset=utf-8><title>Vehicle cockpit</title>
<style>body{margin:0;background:#080b12;display:flex;justify-content:center;align-items:center;height:100vh}
img{width:100vw;max-height:100vh;object-fit:contain}</style><img id=i>
<script>function n(){const t=new Image();t.onload=()=>{i.src=t.src;setTimeout(n,200)};t.onerror=()=>setTimeout(n,1000);
t.src='/frame.png?'+Date.now()}n()</script>"""


class Web(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path.startswith("/frame.png"):
            import io
            buf = io.BytesIO()
            render().save(buf, "PNG", compress_level=1)
            body, kind = buf.getvalue(), "image/png"
        elif self.path == "/data":
            body, kind = json.dumps(view()).encode(), "application/json"
        else:
            body, kind = PAGE, "text/html"
        self.send_response(200)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *_):
        pass


def main():
    import paho.mqtt.client as mqtt
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION1) if hasattr(mqtt, "CallbackAPIVersion") else mqtt.Client()

    def on_message(_c, _u, msg):
        try:
            ingest(msg.topic, json.loads(msg.payload))
        except (ValueError, AttributeError):
            pass

    client.on_connect = lambda c, *_: [c.subscribe(f"sdv/fleet/+/{t}") for t in ("live", "summary", "meta")]
    client.on_message = on_message
    client.connect_async(os.environ.get("LOCAL_MQTT_HOST", "127.0.0.1"), int(os.environ.get("LOCAL_MQTT_PORT", "1883")))
    client.loop_start()
    try:
        web = ThreadingHTTPServer(("0.0.0.0", 8090), Web)
        threading.Thread(target=web.serve_forever, daemon=True).start()
    except OSError as exc:
        log.warning("web view unavailable: %s", exc)
    stop = threading.Event()
    signal.signal(signal.SIGTERM, lambda *_: stop.set())
    signal.signal(signal.SIGINT, lambda *_: stop.set())
    screen = threading.Thread(target=screen_loop, args=(stop,))
    screen.start()
    threading.Thread(target=key_loop, args=(stop,), daemon=True).start()
    stop.wait()
    screen.join(timeout=5)
    sys.exit(0)


if __name__ == "__main__":
    main()
