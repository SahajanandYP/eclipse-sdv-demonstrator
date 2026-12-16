const { P, L, FONT, FONTB, slide, text, pill } = require('../lib');

// One project card. layer = colour layer; short = on the industry shortlist; state = verified lifecycle state or ''
function card(s, x, y, w, h, c, layer) {
  const sh = !!c.short;
  s.addText('', { x, y, w, h, shape: 'roundRect', rectRadius: 0.07, fill: { color: sh ? P.tealL : P.soft }, line: { color: sh ? P.teal : P.line, width: sh ? 2.25 : 1 } });
  s.addText(c.name, { x: x + 0.14, y: y + 0.1, w: w - 0.28, h: 0.3, fontFace: FONTB, fontSize: 14, color: P.navy, margin: 0, valign: 'middle', isTextBox: true });
  s.addText(c.desc, { x: x + 0.14, y: y + 0.42, w: w - 0.28, h: h - 0.78, fontFace: FONT, fontSize: 12, color: P.ink, margin: 0, valign: 'top', isTextBox: true });
  let px = x + 0.14;
  if (sh) { pill(s, px, y + h - 0.3, 1.05, 'industry shortlist', P.teal, P.white); px += 1.15; }
  if (c.state) pill(s, px, y + h - 0.3, 0.8, c.state, 'E1E9EC', P.sub);
}

function grid(s, cards, layer, cols, y0, rows, extra) {
  const gx = 0.18, gy = 0.18, W = 12.33, H = 6.76 - y0;
  const w = (W - gx * (cols - 1)) / cols, h = (H - gy * (rows - 1)) / rows;
  cards.forEach((c, i) => {
    const col = i % cols, row = Math.floor(i / cols);
    card(s, 0.5 + col * (w + gx), y0 + row * (h + gy), w, h, c, c.layer || layer);
  });
  return { w, h, gx, gy };
}

const NOTE = 'States as shown on projects.eclipse.org on 2 Dec 2026; where no state is shown the listing carries none.';

module.exports = {
  card, grid, NOTE,
  osRuntime: (pres) => {
    const s = slide(pres, { kicker: 'Eclipse SDV ecosystem  |  catalogue 2 of 4', title: 'OS, runtime and orchestration', sub: 'What runs on the vehicle computer and keeps its workloads alive', section: 'Eclipse SDV ecosystem',
      notes: 'These projects form the foundation on the vehicle computer. Leda is the pre-integrated Linux image we build on. Kanto, the container runtime we use, is listed separately from the SDV group; the group lists CANought, its automotive extension. S-CORE is the open core stack for high-performance ECUs, evaluated by us. Ankaios, BlueChi and Pullpiri are alternative orchestrators that we compared but did not need. States are copied from the Eclipse project listing on 2 Dec 2026.' });
    const cards = [
      { name: 'Eclipse Leda', desc: 'Integration ecosystem that combines SDV components into one ready-to-run Linux system.', short: true },
      { name: 'Leda Incubator', desc: 'Home for experimental components from the SDV ecosystem.', state: 'Incubating' },
      { name: 'AutoSD Integration', desc: 'AutoSD-based image for running and testing SDV projects and blueprints.', state: 'Incubating' },
      { name: 'Eclipse S-CORE', desc: 'Safe Open Vehicle Core: open-source core stack for high-performance SDV ECUs.', short: true },
      { name: 'Eclipse Ankaios', desc: 'One API to start, stop and update containers and workloads across nodes and VMs.' },
      { name: 'Eclipse BlueChi', desc: 'Deterministic multi-node service controller that works with systemd over D-Bus.' },
      { name: 'Eclipse Pullpiri', desc: 'Kubernetes-style orchestration platform redesigned for in-vehicle use.' },
      { name: 'Eclipse CANought', desc: 'Automotive-specific extension of Eclipse Kanto, the container runtime we use.', state: 'Incubating' },
      { name: 'Eclipse Muto', desc: 'Runtime and framework for model-driven composition and inspection of ROS graphs.' },
      { name: 'Eclipse ThreadX', desc: 'Safety-certified open-source real-time operating system for microcontrollers.', state: 'Incubating' },
      { name: 'Eclipse OpenBSW', desc: 'C++ embedded basic-software stack for microcontrollers.', state: 'Incubating' },
    ];
    const g = grid(s, cards, L.os, 4, 1.65, 3);
    // 12th cell: key
    const x = 0.5 + 3 * (g.w + g.gx), y = 1.65 + 2 * (g.h + g.gy);
    text(s, 'How to read the cards', x, y + 0.05, g.w, 0.25, { bold: true, size: 11, color: P.sub });
    s.addText('', { x, y: y + 0.38, w: 0.3, h: 0.22, shape: 'roundRect', rectRadius: 0.04, fill: { color: P.tealL }, line: { color: P.teal, width: 2.25 } });
    text(s, 'Thick border: on the industry shortlist', x + 0.4, y + 0.38, g.w - 0.4, 0.22, { size: 9.5, valign: 'middle' });
    text(s, NOTE, x, y + 0.75, g.w, 0.6, { size: 8.5, color: P.mute });
    return s;
  },
};
