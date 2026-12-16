const { P, ORG, FONT, FONTB, slide, text, box, arrow, jTag } = require('../lib');
const UC = require('./ucdata');

// Block diagram for one use case: two rows of numbered hops on a 6-column grid, data samples, measured facts.
function ucDiagram(pres, u) {
  const s = slide(pres, { kicker: u.kicker, title: u.title, sub: u.sub, section: 'Use cases', notes: u.notes });
  const cols = 6, gap = 0.32, W = 12.33, nw = (W - gap * (cols - 1)) / cols, nh = 0.98;
  const rowsY = [1.85, 3.4];
  const rows = [u.nodes.slice(0, 6), u.nodes.slice(6)];
  // legend
  [['Eclipse project', 'e'], ['Built by our team', 'b'], ['Other', 'x']].forEach(([t, k], i) => {
    s.addText('', { x: 7.9 + i * 1.65, y: 1.22, w: 0.26, h: 0.18, shape: 'roundRect', rectRadius: 0.04, fill: { color: ORG[k].f }, line: { color: ORG[k].c, width: 1.25 } });
    text(s, t, 8.22 + i * 1.65, 1.17, 1.3, 0.28, { size: 9.5, color: P.sub, valign: 'middle' });
  });
  rows.forEach((r, ri) => {
    const cap = u.caption[ri];
    if (r.length < cols) text(s, cap, 0.5 + (cols - 1) * (nw + gap), rowsY[ri] + 0.15, nw, nh - 0.3, { bold: true, size: 10, color: P.tealD, spacing: 1, valign: 'middle', align: 'center' });
    else text(s, cap, 0.5, rowsY[ri] - 0.3, 6, 0.24, { bold: true, size: 10, color: P.tealD, spacing: 1 });
    r.forEach(([t, d, o], i) => {
      const n = ri * 6 + i + 1, x = 0.5 + i * (nw + gap), y = rowsY[ri], k = ORG[o];
      box(s, x, y, nw, nh, `${n}  ${t}`, d, { fill: k.f, line: k.c, lineW: 1.25, size: 10.5, color: k.c, bodySize: 8.5, bodyColor: P.ink, name: `hop ${n}` });
      if (i < r.length - 1) arrow(s, x + nw + 0.03, y + nh / 2, x + nw + gap - 0.03, y + nh / 2, { color: P.sub, width: 1.75 });
    });
  });
  const lastX = 0.5 + (cols - 1) * (nw + gap) + nw / 2, firstX = 0.5 + nw / 2, yb = rowsY[0] + nh, yt = rowsY[1], ym = (yb + yt) / 2;
  arrow(s, lastX, yb, lastX, ym, { noHead: true, width: 1.75 });
  arrow(s, lastX, ym, firstX, ym, { noHead: true, width: 1.75 });
  arrow(s, firstX, ym, firstX, yt - 0.02, { width: 1.75 });
  const sy = 4.82, sh = 1.3, k = u.samples.length, sg = 0.2, sw = (W - sg * (k - 1)) / k;
  u.samples.forEach(([t, code], i) => {
    const x = 0.5 + i * (sw + sg);
    text(s, t, x, sy - 0.27, sw, 0.24, { bold: true, size: 10, color: P.sub });
    s.addText(code, { x, y: sy, w: sw, h: sh, shape: 'roundRect', rectRadius: 0.05, fill: { color: '14232B' }, fontFace: 'Consolas', fontSize: 10.5, color: 'D7F3EA', align: 'left', valign: 'top', margin: [8, 10, 6, 10], isTextBox: true });
  });
  const fy = 6.42;
  text(s, 'Eclipse projects in this flow', 0.5, fy, 2.6, 0.22, { bold: true, size: 9.5, color: P.sub });
  text(s, u.projects, 0.5, fy + 0.22, 5.6, 0.3, { size: 10.5, color: P.ink });
  text(s, 'Result', 6.4, fy, 1.5, 0.22, { bold: true, size: 9.5, color: P.sub });
  text(s, u.facts, 6.4, fy + 0.22, 4.25, 0.45, { size: 10.5, color: P.ink });
  if (u.j) jTag(s, 10.75, fy + 0.2, 2.08, u.j);
  return s;
}

function ucVideo(pres, u, gifPath) {
  const s = slide(pres, { kicker: u.kicker, title: 'Watch it happen', sub: u.gifLabel, section: 'Use cases', notes: 'Looping animation of the same flow as the block diagram. It plays on its own in slide show mode. ' + u.notes });
  s.addImage({ path: gifPath, x: 0.5, y: 1.6, w: 12.33, h: 12.33 * 560 / 1600, altText: `Animation of the ${u.title}` });
  const y = 6.05, k = u.gifFacts.length, g = 0.2, w = (12.33 - g * (k - 1)) / k;
  u.gifFacts.forEach(([h, d], i) => box(s, 0.5 + i * (w + g), y, w, 0.85, h, d, { fill: P.soft, line: P.line, size: 12, bodySize: 10.5, align: 'left', margin: [4, 10, 4, 10] }));
  return s;
}

module.exports = { ucDiagram, ucVideo, UC };
