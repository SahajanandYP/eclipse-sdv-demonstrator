// Looping data-flow animation for a use case, drawn as SVG frames and joined into an animated GIF with sharp.
// flow = { nodes: [{t, d, layer}], rows: [n1, n2] (nodes per row), packets: n, label }
const sharp = require('sharp');
const fs = require('fs');
const { ORG } = require('./lib');

const W = 1600, H = 560, FONT = 'Segoe UI, Arial, sans-serif';
function wrap(t, n, max) { const w = t.split(' '), out = []; let cur = ''; for (const x of w) { if ((cur + ' ' + x).trim().length > n) { out.push(cur); cur = x; } else cur = (cur + ' ' + x).trim(); } out.push(cur); if (out.length > max) { out.length = max; out[max - 1] = out[max - 1].replace(/[ ,;:.]+$/, '') + '...'; } return out; }
const esc = (t) => String(t).replace(/&/g, '&amp;').replace(/</g, '&lt;');

function layout(flow) {
  // two rows left to right, same grid as the block diagram
  const cols = Math.max(...flow.rows), gap = 48, nw = (W - 80 - gap * (cols - 1)) / cols, nh = 130;
  const ys = [90, 340];
  const pos = [];
  let k = 0;
  flow.rows.forEach((n, r) => { for (let i = 0; i < n; i++) pos.push({ x: 40 + i * (nw + gap), y: ys[r], w: nw, h: nh, row: r, col: i }); });
  return { pos, nw, nh, gap, ys };
}

// Path of the packet: centre points of each node, with the wrap between rows
function pathPoints(flow, lay) {
  const pts = [];
  lay.pos.forEach((p, i) => {
    if (i > 0 && p.row !== lay.pos[i - 1].row) {
      const prev = lay.pos[i - 1];
      pts.push({ x: prev.x + prev.w / 2, y: prev.y + prev.h + 40 });
      pts.push({ x: p.x + p.w / 2, y: prev.y + prev.h + 40 });
    }
    pts.push({ x: p.x + p.w / 2, y: p.y + p.h / 2, node: i });
  });
  return pts;
}

function along(pts, t) { // t in 0..1 over the whole path
  const seg = [];
  let total = 0;
  for (let i = 1; i < pts.length; i++) { const d = Math.hypot(pts[i].x - pts[i - 1].x, pts[i].y - pts[i - 1].y); seg.push(d); total += d; }
  let d = t * total;
  for (let i = 0; i < seg.length; i++) {
    if (d <= seg[i]) { const f = d / seg[i]; return { x: pts[i].x + (pts[i + 1].x - pts[i].x) * f, y: pts[i].y + (pts[i + 1].y - pts[i].y) * f }; }
    d -= seg[i];
  }
  return pts[pts.length - 1];
}

function frameSvg(flow, lay, pts, t) {
  let s = `<svg xmlns="http://www.w3.org/2000/svg" width="${W}" height="${H}" viewBox="0 0 ${W} ${H}"><rect width="${W}" height="${H}" fill="#ffffff"/>`;
  // connectors
  s += `<polyline points="${pts.map((p) => `${p.x},${p.y}`).join(' ')}" fill="none" stroke="#C9D2D8" stroke-width="5" stroke-linejoin="round"/>`;
  // which nodes are lit: the packet has passed or is inside them
  const lit = new Set();
  const n = flow.packets || 3;
  const heads = [];
  for (let i = 0; i < n; i++) heads.push(((t + i / n) % 1));
  lay.pos.forEach((p, i) => {
    const l0 = ORG[flow.nodes[i].o || 'x'];
    const l = { c: '#' + l0.c, f: '#' + l0.f };
    const c = pts.findIndex((q) => q.node === i);
    const nodeT = (() => { // fraction of path where node centre sits
      let total = 0, at = 0;
      for (let j = 1; j < pts.length; j++) { const d = Math.hypot(pts[j].x - pts[j - 1].x, pts[j].y - pts[j - 1].y); total += d; if (j <= c) at += d; }
      return at / total;
    })();
    const near = heads.some((h) => Math.abs(h - nodeT) < 0.045);
    s += `<rect x="${p.x}" y="${p.y}" width="${p.w}" height="${p.h}" rx="14" fill="${near ? l.c : l.f}" stroke="${l.c}" stroke-width="3"/>`;
    s += `<text x="${p.x + p.w / 2}" y="${p.y + 52}" text-anchor="middle" font-family="${FONT}" font-weight="600" font-size="25" fill="${near ? '#ffffff' : l.c}">${esc(`${i + 1}  ${flow.nodes[i].t}`)}</text>`;
    const dl = wrap(flow.nodes[i].d, 23, 2);
    dl.forEach((ln, k) => { s += `<text x="${p.x + p.w / 2}" y="${p.y + 84 + k * 24}" text-anchor="middle" font-family="${FONT}" font-size="18" fill="${near ? '#ffffff' : '#52616B'}">${esc(ln)}</text>`; });
  });
  // packets
  heads.forEach((h) => {
    for (let k = 0; k < 6; k++) { // short trail
      const q = along(pts, Math.max(0, h - k * 0.006));
      s += `<circle cx="${q.x}" cy="${q.y}" r="${15 - k * 2}" fill="#0F8B7A" fill-opacity="${1 - k * 0.16}"/>`;
    }
  });
  s += `<text x="40" y="520" font-family="${FONT}" font-size="22" fill="#52616B">${esc(flow.label || '')}</text>`;
  s += '</svg>';
  return s;
}

async function makeGif(flow, out, { frames = 60, delay = 100 } = {}) {
  const lay = layout(flow), pts = pathPoints(flow, lay);
  const bufs = [];
  for (let f = 0; f < frames; f++) {
    const svg = frameSvg(flow, lay, pts, f / frames);
    bufs.push(await sharp(Buffer.from(svg)).flatten({ background: '#ffffff' }).png().toBuffer());
  }
  await sharp(bufs, { join: { animated: true } }).gif({ loop: 0, delay: new Array(frames).fill(delay), colours: 64, effort: 3, dither: 0 }).toFile(out);
  return out;
}

module.exports = { makeGif };
