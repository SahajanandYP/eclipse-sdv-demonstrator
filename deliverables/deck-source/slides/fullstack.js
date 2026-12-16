const { P, L, FONT, FONTB, slide, text, layerLabel } = require('../lib');

function chip(s, x, y, w, h, name, layer, short) {
  s.addText(name, { x, y, w, h, shape: 'roundRect', rectRadius: 0.05, fill: { color: 'E1E9EC' }, line: { color: 'E1E9EC', width: 0.5 }, fontFace: FONT, fontSize: 10.5, color: P.ink, align: 'center', valign: 'middle', margin: [1, 3, 1, 3], isTextBox: true });
}
const NAVY = { c: P.navy, f: 'F4F7F8' };

module.exports = (pres) => {
  const s = slide(pres, { kicker: 'Eclipse SDV ecosystem', title: 'The complete Eclipse SDV stack, layer by layer', sub: 'All 37 projects of the Eclipse SDV working group, placed by what they do', section: 'Eclipse SDV ecosystem',
    notes: 'This is the whole Eclipse SDV working group on one page, 37 projects, arranged from the microcontroller at the bottom to cloud, fleet and AI at the top. The placement is our own reading of each project\'s purpose; the Eclipse listing itself has no layers. Diagnostics and testing, and architecture, quality and community projects, cut across all layers, so they sit in the side columns.' });
  const rows = [ // top to bottom
    [L.cloud, 'Cloud, fleet and AI', ['Symphony*', 'LMOS*', 'SDV Developer Console']],
    [L.apps, 'Apps and app tooling', ['Velocitas*', 'Autowrx', 'Muto', 'Ambient Light Services']],
    [L.data, 'Vehicle data and APIs', ['KUKSA*', 'Open Vehicle API*', 'Chariott', 'Ibeji', 'Automotive API Framework']],
    [L.conn, 'Communication middleware', ['Zenoh', 'iceoryx', 'eCAL', 'uProtocol', 'p3com']],
    [L.os, 'Orchestration', ['Ankaios', 'BlueChi', 'Pullpiri', 'CANought']],
    [L.os, 'OS and runtime', ['Leda*', 'Leda Incubator', 'AutoSD Integration', 'S-CORE*']],
    [L.hw, 'Microcontroller', ['ThreadX', 'OpenBSW', 'Heimlig (HSM)']],
  ];
  const y0 = 1.65, H = 5.15, gap = 0.07, rh = (H - gap * 6) / 7;
  const sideW = 1.95, gx = 0.15;
  const cx = 0.5 + sideW + gx, cw = 12.33 - 2 * sideW - 2 * gx; // centre block
  const labW = 1.7;
  rows.forEach(([layer0, label, items], i) => {
    const layer = NAVY;
    const y = y0 + i * (rh + gap);
    s.addText('', { x: cx, y, w: cw, h: rh, shape: 'roundRect', rectRadius: 0.05, fill: { color: layer.f }, line: { color: layer.f, width: 0.5 } });
    layerLabel(s, cx + 0.06, y + 0.06, labW, rh - 0.12, layer, label);
    const n = items.length, ax = cx + labW + 0.16, aw = cw - labW - 0.16 - 0.08, cg = 0.07, cwid = (aw - cg * (n - 1)) / n;
    items.forEach((it, j) => {
      const short = it.endsWith('*');
      chip(s, ax + j * (cwid + cg), y + 0.07, cwid, rh - 0.14, it.replace('*', ''), layer, short);
    });
  });
  // Side columns
  const sides = [
    [0.5, L.tools, 'Diagnostics and testing', [['OpenSOVD', 1], ['openDuT', 1], ['OpenXilEnv', 0]]],
    [0.5 + sideW + gx + cw + gx, { c: '5F5E5A', f: 'F4F7F8', name: '' }, 'Architecture, quality and community', [['SDV-LVL', 0], ['ArchE', 0], ['Trustable Software Framework', 0], ['SDV Blueprints', 0], ['SDV Landscape', 0], ['Hephaestus', 0]]],
  ];
  sides.forEach(([x, layer0, title, items]) => {
    const layer = NAVY;
    s.addText('', { x, y: y0, w: sideW, h: H, shape: 'roundRect', rectRadius: 0.05, fill: { color: layer.f }, line: { color: layer.f, width: 0.5 } });
    layerLabel(s, x + 0.06, y0 + 0.06, sideW - 0.12, 0.5, layer, title);
    const n = items.length, top = y0 + 0.68, avail = H - 0.78, ih = Math.min(0.9, (avail - 0.08 * (n - 1)) / n);
    const totalH = n * ih + (n - 1) * 0.08, start = top + (avail - totalH) / 2;
    items.forEach(([nm, sh], k) => chip(s, x + 0.12, start + k * (ih + 0.08), sideW - 0.24, ih, nm, layer, !!sh));
  });
  text(s, 'Layer placement is our reading of each project\'s purpose. Project list from projects.eclipse.org, checked 2 Dec 2026. Kanto, hawkBit and Mosquitto, which we also use, are Eclipse projects outside this working-group list.', 0.5, 6.86, 12.3, 0.2, { size: 8, color: P.mute });
  return s;
};
