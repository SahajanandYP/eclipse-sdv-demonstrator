const { P, L, FONT, FONTB, slide, text, box, arrow, pill, layerLabel, jTag } = require('../lib');

const ORIGIN = { e: { fill: 'E1F5EE', line: '0F6E56' }, o: { fill: 'FFFFFF', line: '8A94A0' }, b: { fill: 'FAEEDA', line: 'B8740A' } };
function node(s, x, y, w, h, name, role, o) {
  const k = ORIGIN[o];
  box(s, x, y, w, h, name, role, { fill: k.fill, line: k.line, lineW: 1.1, size: 10.5, bodySize: 8.5 });
}
function row(s, x, y, w, h, layer, label, items) {
  s.addText('', { x, y, w, h, shape: 'roundRect', rectRadius: 0.05, fill: { color: layer.f }, line: { color: layer.f, width: 0.5 } });
  layerLabel(s, x + 0.05, y + 0.05, 0.95, h - 0.1, layer, label);
  const ax = x + 1.08, aw = w - 1.08 - 0.06, g = 0.06, n = items.length, iw = (aw - g * (n - 1)) / n;
  items.forEach(([nm, role, o], i) => node(s, ax + i * (iw + g), y + 0.06, iw, h - 0.12, nm, role, o));
}

module.exports = (pres) => {
  const s = slide(pres, { kicker: 'Our architecture', title: 'Our stack: from the skateboard to the owner\'s phone', sub: 'Every component we run, in its layer. Colour shows where it comes from.', section: 'Scope and our stack',
    notes: 'Read the picture left to right. On the left is the vehicle: the skateboard and the PEAK adapter at the bottom, then the Leda operating system with RAUC A/B updates and the Kanto container runtime, then the data layer: our can-feeder decodes the CAN frame, KUKSA serves the signals using COVESA VSS names. The vehicle apps run in containers and the agents talk to the hub. In the middle is the internet link: one public HTTPS address through Tailscale Funnel, with MQTT over TLS for data and signed bundles and container images for updates. On the right is the Jetson hub: API, MQTT broker, database, hawkBit for update campaigns, the registry, Symphony with its bridge to hawkBit, and the AI health and assistant service. At the top are the clients: fleet console, fleet app and owner app. Component versions are on a later slide and wait for the final handover facts.' });
  // legend
  const lx = 7.1, ly = 1.17;
  [['Eclipse project', 'e'], ['Other open source', 'o'], ['Built by our team', 'b']].forEach(([t, k], i) => {
    s.addText('', { x: lx + i * 1.95, y: ly + 0.04, w: 0.28, h: 0.2, shape: 'roundRect', rectRadius: 0.04, fill: { color: ORIGIN[k].fill }, line: { color: ORIGIN[k].line, width: 1.1 } });
    text(s, t, lx + i * 1.95 + 0.36, ly, 1.5, 0.28, { size: 10, valign: 'middle', color: P.sub });
  });
  // clients
  const cy = 1.62, ch = 0.7;
  row(s, 0.5, cy, 12.33, ch, { c: '5F5E5A', f: 'F1EFE8', name: '' }, 'Clients', [
    ['Fleet console', 'web, for the fleet team', 'b'], ['Fleet app', 'Flutter, Android', 'b'], ['Owner app', 'Flutter, Android and web', 'b'], ['Phone and browser', 'any network', 'o'],
  ]);
  // vehicle zone
  const zy = 2.42, zh = 4.55;
  const vx = 0.5, vw = 5.75, hx = 8.35, hw = 4.48;
  s.addText('', { x: vx, y: zy, w: vw, h: zh, shape: 'roundRect', rectRadius: 0.06, fill: { color: 'FFFFFF' }, line: { color: P.teal, width: 1.5 } });
  text(s, 'VEHICLE   Leda image in a VMware VM, fed by the skateboard', vx + 0.12, zy + 0.05, vw - 0.24, 0.26, { bold: true, size: 10, color: P.tealD });
  const rh = 0.78, rg = 0.08, ry0 = zy + 0.36;
  const vrows = [
    [L.apps, 'Agents', [['sdv-uplink', 'MQTT to hub', 'b'], ['OTA agent', 'consent, RAUC', 'b'], ['Diag agent', 'faults, checks', 'b'], ['Mosquitto', 'local broker', 'e']]],
    [L.apps, 'Apps', [['Gateway', 'Velocitas', 'e'], ['Cockpit', 'local dashboard', 'b'], ['OpenSOVD', 'diagnostics', 'e'], ['can-sim', 'simulator', 'b']]],
    [L.data, 'Data', [['can-feeder', 'CAN + Modbus to VSS', 'b'], ['KUKSA', 'Databroker', 'e'], ['COVESA VSS', 'signal names', 'o']]],
    [L.os, 'OS', [['Leda', 'Yocto Linux', 'e'], ['RAUC', 'A/B slots', 'o'], ['Kanto', 'containers', 'e']]],
    [L.hw, 'Hardware', [['Skateboard', 'APM-DBW-01', 'o'], ['PEAK PCAN-USB', 'CAN, listen-only', 'o'], ['Steering', 'Modbus TCP', 'o']]],
  ];
  vrows.forEach(([layer, label, items], i) => row(s, vx + 0.1, ry0 + i * (rh + rg), vw - 0.2, rh, layer, label, items));
  // hub zone
  s.addText('', { x: hx, y: zy, w: hw, h: zh, shape: 'roundRect', rectRadius: 0.06, fill: { color: 'FFFFFF' }, line: { color: P.teal, width: 1.5 } });
  text(s, 'HUB   NVIDIA Jetson AGX Orin, Docker Compose', hx + 0.12, zy + 0.05, hw - 0.24, 0.26, { bold: true, size: 10, color: P.tealD });
  const hrows = [
    [L.ai, 'AI', [['Health report', 'plain-language', 'b'], ['Assistant', 'read-only Q and A', 'b'], ['Ollama', 'local model', 'o']]],
    [L.cloud, 'Updates', [['hawkBit', 'campaigns', 'e'], ['Symphony', '+ bridge', 'e'], ['Registry', 'app images', 'o']]],
    [L.cloud, 'Services', [['SDV API', 'FastAPI', 'b'], ['Mosquitto', 'MQTT', 'e'], ['PostgreSQL', 'history', 'o']]],
    [L.conn, 'Edge', [['Caddy', 'HTTPS', 'o'], ['Tailscale Funnel', 'public address', 'o']]],
  ];
  const hrh = 0.9, hrg = 0.1;
  hrows.forEach(([layer, label, items], i) => row(s, hx + 0.1, ry0 + i * (hrh + hrg), hw - 0.2, hrh, layer, label, items));
  // internet link between the zones
  const mx = vx + vw, mw = hx - mx;
  text(s, 'INTERNET', mx, zy + 0.05, mw, 0.26, { bold: true, size: 10, color: L.conn.c, align: 'center' });
  const labels = [['Live data', 'MQTT over TLS', ry0 + 0.3], ['Updates', 'signed bundles, images', ry0 + 1.55], ['Health and Q and A', 'HTTPS', ry0 + 2.8]];
  labels.forEach(([a, b, y]) => {
    text(s, a, mx + 0.05, y - 0.38, mw - 0.1, 0.22, { bold: true, size: 9, align: 'center', color: P.ink });
    text(s, b, mx + 0.05, y - 0.18, mw - 0.1, 0.2, { size: 8.5, align: 'center', color: P.sub });
    arrow(s, mx + 0.05, y + 0.12, mx + mw - 0.05, y + 0.12, { color: L.conn.c, both: true, width: 1.75 });
  });
  s.addText('Vehicle connects out by itself; no inbound port', { x: mx + 0.05, y: ry0 + 3.5, w: mw - 0.1, h: 0.7, fontFace: FONT, fontSize: 8.5, color: P.sub, align: 'center', valign: 'middle', margin: 0, isTextBox: true });
  return s;
};
