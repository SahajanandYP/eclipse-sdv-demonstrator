#!/usr/bin/env python3
"""In-vehicle cockpit: live telemetry read from the vehicle's own MQTT broker (works without internet).
Terminal view always; web view on http://<vehicle-ip>:8090 for a browser on the same network."""
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

SIG = {"Vehicle.Speed": "speed", "Vehicle.Powertrain.TractionBattery.StateOfCharge.Current": "soc",
       "Vehicle.Powertrain.Transmission.CurrentGear": "gear", "Vehicle.Chassis.SteeringWheel.Angle": "steer",
       "Vehicle.OBD.ThrottlePosition": "throttle", "Vehicle.Chassis.Brake.PedalPosition": "brake"}
state = {k: None for k in SIG.values()}
state.update(can=None, version=None, updated=0.0)


def ingest(topic, data):
    if topic.endswith("/live"):
        for path, value in data.get("s", {}).items():
            if path in SIG:
                state[SIG[path]] = value
    elif topic.endswith("/summary"):
        for key in ("speed", "soc", "gear", "steer"):
            if data.get(key) is not None:
                state[key] = data[key]
        state["can"] = data.get("can_source")
    elif topic.endswith("/meta"):
        state["version"] = data.get("sw_version")
        return
    state["updated"] = time.time()


def view():
    age = time.time() - state["updated"] if state["updated"] else None
    out = dict(state, gear={0: "P", 1: "D", -1: "R"}.get(state["gear"], "-"))
    out["age"] = None if age is None else round(age, 1)
    return out


def bar(value, top, width=40):
    n = int(max(0.0, min(1.0, abs(value or 0) / top)) * width)
    return "#" * n + "." * (width - n)


def screen():
    v = view()
    show = lambda x, unit="": "--" if x is None else f"{x:.0f}{unit}"
    live = "LIVE" if v["age"] is not None and v["age"] < 3 else "NO DATA"
    return "\n".join([
        "\033[H\033[2J  ECLIPSE SDV  |  IN-VEHICLE COCKPIT  |  " + live,
        "  " + "-" * 58,
        f"  SPEED    {show(v['speed'], ' km/h'):>9}  [{bar(v['speed'], 120)}]",
        f"  BATTERY  {show(v['soc'], ' %'):>9}  [{bar(v['soc'], 100)}]",
        f"  THROTTLE {show(v['throttle'], ' %'):>9}  [{bar(v['throttle'], 100)}]",
        f"  BRAKE    {show(v['brake'], ' %'):>9}  [{bar(v['brake'], 100)}]",
        f"  STEERING {show(v['steer'], ' deg'):>9}",
        f"  GEAR     {v['gear']:>9}",
        "  " + "-" * 58,
        f"  CAN source: {v['can']}   OS: {v['version']}   data age: {v['age']} s",
        "  Ctrl+C to exit    Web view: port 8090",
    ])


PAGE = b"""<!doctype html><meta charset=utf-8><title>Vehicle cockpit</title><style>
body{background:#0b0e14;color:#e8f0ff;font-family:sans-serif;margin:24px}h1{font-size:18px;color:#00f0ff}
#g{display:grid;grid-template-columns:repeat(3,1fr);gap:14px;max-width:760px}
.c{background:#151b27;border-radius:10px;padding:16px}.c span{font-size:12px;color:#8fa3c0}
.c b{display:block;font-size:44px;color:#00f0ff}</style><h1>Eclipse SDV - In-vehicle cockpit <small id=s></small></h1>
<div id=g></div><script>
const F=[["speed","SPEED km/h"],["soc","BATTERY %"],["gear","GEAR"],["throttle","THROTTLE %"],["brake","BRAKE %"],["steer","STEERING deg"]];
async function t(){try{const d=await(await fetch('/data')).json();
g.innerHTML=F.map(([k,n])=>`<div class=c><span>${n}</span><b>${d[k]==null?'--':typeof d[k]=='number'?Math.round(d[k]):d[k]}</b></div>`).join('');
s.textContent=(d.age!=null&&d.age<3?'LIVE':'NO DATA')+' | CAN '+d.can+' | OS '+d.version}catch(e){s.textContent='disconnected'}
setTimeout(t,200)}t()</script>"""


class Web(BaseHTTPRequestHandler):
    def do_GET(self):
        body, kind = (json.dumps(view()).encode(), "application/json") if self.path == "/data" else (PAGE, "text/html")
        self.send_response(200)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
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
    client.connect_async("127.0.0.1", 1883)
    client.loop_start()
    threading.Thread(target=ThreadingHTTPServer(("0.0.0.0", 8090), Web).serve_forever, daemon=True).start()
    try:
        while True:
            print(screen(), flush=True)
            time.sleep(0.25)
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
