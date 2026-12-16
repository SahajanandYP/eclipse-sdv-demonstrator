#!/usr/bin/env python3
"""Localhost-only SDV v3 Web Cockpit Dashboard proxying http://127.0.0.1:8080."""
import json
import os
import threading
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer



def _hub_base():
    """Hub accounts sign in on the local API port; older hubs only have the public entry point."""
    try:
        urllib.request.urlopen("http://127.0.0.1:8003/api/v1/healthz", timeout=2)
        return "http://127.0.0.1:8003"
    except OSError:
        return "http://127.0.0.1:8080"


HUB_BASE = _hub_base()
ENV_PATH = "/home/user/sdv-platform/hub/.env"
PORT = 8888

_token_lock = threading.Lock()
_cached_token = None


def load_env():
    env = {}
    with open(ENV_PATH, encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                env[k.strip()] = v.strip()
    return env


def get_token(force=False):
    global _cached_token
    with _token_lock:
        if _cached_token and not force:
            return _cached_token
        env = load_env()
        req = urllib.request.Request(
            f"{HUB_BASE}/api/v1/auth/login",
            data=json.dumps({"email": env["ADMIN_EMAIL"], "password": env["ADMIN_PASSWORD"]}).encode(),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=5) as r:
            _cached_token = json.loads(r.read())["token"]
        return _cached_token


HTML = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Eclipse SDV v3 — Live Fleet Cockpit</title>
<style>
  :root { --bg:#0b111a; --card:#131c2b; --border:#1f2d42; --text:#e6edf6; --muted:#8aa0b8; --accent:#38bdf8; --ok:#22c55e; --warn:#f59e0b; --bad:#ef4444; }
  * { box-sizing:border-box; font-family: system-ui, -apple-system, Segoe UI, Roboto, sans-serif; }
  body { margin:0; background:var(--bg); color:var(--text); padding:18px; }
  header { display:flex; flex-wrap:wrap; align-items:center; justify-content:space-between; gap:12px; margin-bottom:16px; padding-bottom:12px; border-bottom:1px solid var(--border); }
  h1 { margin:0; font-size:20px; letter-spacing:.3px; }
  .pill { display:inline-flex; align-items:center; gap:6px; padding:4px 10px; border-radius:999px; font-size:12px; font-weight:600; background:#1a2538; border:1px solid var(--border); }
  .dot { width:8px; height:8px; border-radius:50%; background:var(--muted); }
  .dot.online { background:var(--ok); box-shadow:0 0 8px var(--ok); }
  .dot.offline { background:var(--bad); }
  .grid { display:grid; grid-template-columns: repeat(auto-fit, minmax(300px, 1fr)); gap:14px; }
  .card { background:var(--card); border:1px solid var(--border); border-radius:12px; padding:16px; }
  .card h2 { margin:0 0 12px; font-size:14px; text-transform:uppercase; letter-spacing:.8px; color:var(--muted); }
  .metrics { display:grid; grid-template-columns: repeat(2, 1fr); gap:10px; }
  .metric { background:#0e1622; border:1px solid var(--border); border-radius:10px; padding:12px; }
  .metric .label { font-size:11px; color:var(--muted); text-transform:uppercase; }
  .metric .val { font-size:28px; font-weight:700; margin-top:4px; color:var(--accent); }
  .metric .sub { font-size:11px; color:var(--muted); margin-top:2px; }
  .bar-bg { height:8px; background:#0b111a; border-radius:4px; overflow:hidden; margin-top:6px; }
  .bar-fill { height:100%; background:var(--ok); transition:width .2s; }
  .btns { display:flex; flex-wrap:wrap; gap:8px; }
  button { background:#1c293d; color:var(--text); border:1px solid #2b3f5c; padding:8px 12px; border-radius:8px; cursor:pointer; font-size:13px; font-weight:600; }
  button:hover { background:#253752; border-color:var(--accent); }
  button.primary { background:#0284c7; border-color:#38bdf8; }
  button.primary:hover { background:#0369a1; }
  button.danger { background:#7f1d1d; border-color:#ef4444; }
  .fault { padding:8px 10px; border-radius:8px; margin-bottom:6px; font-size:13px; border-left:4px solid var(--bad); background:#231318; }
  .fault.warning { border-left-color:var(--warn); background:#241c11; }
  .ok-box { padding:10px; border-radius:8px; background:#0f2219; border:1px solid #1e4d35; color:#86efac; font-size:13px; }
  pre { background:#0a0f17; border:1px solid var(--border); border-radius:8px; padding:10px; font-size:12px; overflow:auto; max-height:260px; margin:8px 0 0; color:#cbd5e1; }
  .kv { display:flex; justify-content:space-between; font-size:13px; padding:4px 0; border-bottom:1px solid #192436; }
  .kv:last-child { border-bottom:none; }
</style>
</head>
<body>
<header>
  <div>
    <h1>Eclipse SDV v3 — Live Fleet Cockpit (<span id="vid">APM-DBW-01</span>)</h1>
    <div style="font-size:12px;color:var(--muted);margin-top:3px">Hub: https://hub.example.com &bull; Leda + Kanto + KUKSA + Velocitas + hawkBit + Symphony + OpenSOVD</div>
  </div>
  <div style="display:flex;gap:8px;flex-wrap:wrap">
    <span class="pill"><span id="dot" class="dot"></span><span id="presence">connecting...</span></span>
    <span class="pill">CAN: <strong id="can_src">-</strong></span>
    <span class="pill">Age: <strong id="age">-</strong></span>
    <span class="pill">OS: <strong id="os_ver">-</strong></span>
  </div>
</header>

<div class="grid">
  <div class="card">
    <h2>UC1 — Live Telemetry (COVESA VSS)</h2>
    <div class="metrics">
      <div class="metric"><div class="label">Vehicle Speed</div><div class="val"><span id="speed">0.0</span> <span style="font-size:14px">km/h</span></div></div>
      <div class="metric"><div class="label">Battery SoC</div><div class="val"><span id="soc">-</span>%</div><div class="bar-bg"><div id="soc_bar" class="bar-fill" style="width:0%"></div></div></div>
      <div class="metric"><div class="label">Gear</div><div class="val" id="gear">-</div></div>
      <div class="metric"><div class="label">Steering Angle</div><div class="val"><span id="steer">0</span>&deg;</div></div>
      <div class="metric"><div class="label">Throttle</div><div class="val"><span id="throttle">0</span>%</div></div>
      <div class="metric"><div class="label">Brake</div><div class="val"><span id="brake">0</span>%</div></div>
    </div>
  </div>

  <div class="card">
    <h2>UC3 — Active Faults &amp; Simulator</h2>
    <div id="faults"><div class="ok-box">Checking faults...</div></div>
    <h2 style="margin-top:16px">Simulator Scenarios</h2>
    <div class="btns">
      <button onclick="setSim('drive')">Drive (60s loop)</button>
      <button onclick="setSim('idle')">Idle (Park)</button>
      <button onclick="setSim('hard_brake')">Hard Brake</button>
      <button onclick="setSim('low_battery')">Low Battery (&lt;15%)</button>
      <button class="danger" onclick="setSim('can_silent')">CAN Silent</button>
    </div>
    <div id="sim_msg" style="font-size:12px;color:var(--muted);margin-top:8px"></div>
  </div>

  <div class="card">
    <h2>UC4 / UC5 / UC6 — OTA Updates (hawkBit + RAUC)</h2>
    <div class="kv"><span>OTA State</span><strong id="ota_state">-</strong></div>
    <div class="kv"><span>Current OS</span><strong id="ota_os">-</strong></div>
    <div class="kv"><span>Apps</span><strong id="ota_apps">-</strong></div>
    <div class="kv"><span>Offer</span><strong id="ota_offer">None</strong></div>
    <div class="kv"><span>Message</span><span id="ota_msg" style="text-align:right;max-width:65%">-</span></div>
    <div class="bar-bg" style="margin:10px 0"><div id="ota_bar" class="bar-fill" style="width:0%;background:var(--accent)"></div></div>
    <div class="btns">
      <button class="primary" onclick="sendOta('install_now')">Install Now</button>
      <button onclick="sendOta('install_when_parked')">When Parked</button>
      <button onclick="sendOta('skip')">Skip</button>
      <button class="primary" onclick="sendOta('restart_now')">Restart Now</button>
      <button onclick="sendOta('restart_later')">Restart Later</button>
    </div>
    <div id="ota_resp" style="font-size:12px;color:var(--muted);margin-top:8px"></div>
  </div>

  <div class="card" style="grid-column: 1 / -1;">
    <h2>UC3 — Remote Diagnostics (On-Demand MQTT)</h2>
    <div class="btns">
      <button onclick="loadDiag('components')">Components</button>
      <button onclick="loadDiag('faults')">Fault History</button>
      <button onclick="loadDiag('can')">CAN Interfaces</button>
      <button onclick="loadDiag('system')">System Health</button>
      <button onclick="loadDiag('ota')">RAUC Slots</button>
      <button onclick="loadDiag('sovd?path=sovd/v1/components')">OpenSOVD</button>
    </div>
    <pre id="diag_out">Click a diagnostic resource above to query APM-DBW-01 live...</pre>
  </div>
</div>

<script>
const VID = 'APM-DBW-01';
const GEARS = {0: 'P (Park)', 1: 'D (Drive)', '-1': 'R (Reverse)'};

async function poll() {
  try {
    const r = await fetch(`/api/v1/vehicles/${VID}`);
    if (!r.ok) return;
    const v = await r.json();
    const p = v.presence || 'unknown';
    document.getElementById('presence').textContent = p;
    document.getElementById('dot').className = 'dot ' + (p === 'online' ? 'online' : 'offline');
    const s = v.summary || {}, l = v.live || {}, ota = v.ota || {}, cur = ota.current || {};
    document.getElementById('can_src').textContent = s.can_source || (v.meta && v.meta.can_source) || '-';
    document.getElementById('age').textContent = v.age_ms != null ? `${v.age_ms} ms` : '-';
    document.getElementById('os_ver').textContent = cur.os || '-';

    const spd = l['Vehicle.Speed'] ?? s.speed;
    const soc = l['Vehicle.Powertrain.TractionBattery.StateOfCharge.Current'] ?? s.soc;
    const gear = l['Vehicle.Powertrain.Transmission.CurrentGear'] ?? s.gear;
    const steer = l['Vehicle.Chassis.SteeringWheel.Angle'] ?? s.steer;
    const thr = l['Vehicle.OBD.ThrottlePosition'] ?? 0;
    const brk = l['Vehicle.Chassis.Brake.PedalPosition'] ?? 0;

    document.getElementById('speed').textContent = spd != null ? Number(spd).toFixed(1) : '-';
    document.getElementById('soc').textContent = soc != null ? Math.round(soc) : '-';
    document.getElementById('soc_bar').style.width = (soc != null ? Math.min(100, Math.max(0, soc)) : 0) + '%';
    document.getElementById('gear').textContent = gear != null ? (GEARS[gear] ?? gear) : '-';
    document.getElementById('steer').textContent = steer != null ? steer : '-';
    document.getElementById('throttle').textContent = Math.round(thr);
    document.getElementById('brake').textContent = Math.round(brk);

    const faults = v.faults || [];
    document.getElementById('faults').innerHTML = faults.length
      ? faults.map(f => `<div class="fault ${f.severity}"><strong>${f.code}</strong>: ${f.text}</div>`).join('')
      : '<div class="ok-box">No active faults</div>';

    document.getElementById('ota_state').textContent = ota.state || '-';
    document.getElementById('ota_os').textContent = cur.os || '-';
    document.getElementById('ota_apps').textContent = cur.apps ? Object.entries(cur.apps).map(([k,val])=>`${k}:${val}`).join(', ') : '-';
    document.getElementById('ota_offer').textContent = ota.offer ? `${ota.offer.name} (#${ota.offer.action_id})` : 'None';
    document.getElementById('ota_msg').textContent = ota.blocked_reason || ota.message || '-';
    document.getElementById('ota_bar').style.width = ((ota.progress || 0) * 100) + '%';
  } catch (e) {}
}

async function setSim(scenario) {
  const r = await fetch(`/api/v1/vehicles/${VID}/sim`, {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({scenario})});
  document.getElementById('sim_msg').textContent = r.ok ? `Scenario set to: ${scenario}` : `Error: ${r.status}`;
}

async function sendOta(action) {
  const r = await fetch(`/api/v1/vehicles/${VID}/ota`, {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({action})});
  document.getElementById('ota_resp').textContent = r.ok ? `Sent OTA command: ${action}` : `Error: ${r.status}`;
}

async function loadDiag(res) {
  document.getElementById('diag_out').textContent = `Querying ${res}...`;
  const r = await fetch(`/api/v1/vehicles/${VID}/diag/${res}`);
  const txt = await r.text();
  try { document.getElementById('diag_out').textContent = JSON.stringify(JSON.parse(txt), null, 2); }
  catch { document.getElementById('diag_out').textContent = txt; }
}

poll();
setInterval(poll, 300);
</script>
</body>
</html>
"""


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/" or self.path == "/index.html":
            body = HTML.encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if self.path.startswith("/api/"):
            self._proxy("GET")
            return
        self.send_error(404)

    def do_POST(self):
        if self.path.startswith("/api/"):
            self._proxy("POST")
            return
        self.send_error(404)

    def _proxy(self, method):
        length = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(length) if length else None
        for attempt in range(2):
            tok = get_token(force=(attempt == 1))
            headers = {"Authorization": f"Bearer {tok}"}
            if body is not None:
                headers["Content-Type"] = "application/json"
            req = urllib.request.Request(HUB_BASE + self.path, data=body, headers=headers, method=method)
            try:
                with urllib.request.urlopen(req, timeout=15) as r:
                    data = r.read()
                    self.send_response(r.status)
                    self.send_header("Content-Type", r.headers.get("Content-Type", "application/json"))
                    self.send_header("Content-Length", str(len(data)))
                    self.end_headers()
                    self.wfile.write(data)
                    return
            except urllib.error.HTTPError as e:
                if e.code == 401 and attempt == 0:
                    continue
                data = e.read()
                self.send_response(e.code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)
                return

    def log_message(self, *_):
        pass


if __name__ == "__main__":
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
