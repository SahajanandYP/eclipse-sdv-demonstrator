// Reusable slide templates: divider, columns of cards, numbered steps, Q and A, table, media placeholders, stats
const { P, FONT, FONTB, slide, text, box, arrow, jTag, pill } = require('../lib');

function divider(pres, num, title, sub) {
  const s = pres.addSlide({ masterName: 'DARK' });
  s.addText(String(num).padStart(2, '0'), { x: 0.8, y: 2.2, w: 3, h: 1.2, fontFace: FONTB, fontSize: 72, color: '3AA899', margin: 0, isTextBox: true });
  s.addText(title, { x: 0.8, y: 3.5, w: 11, h: 0.9, fontFace: FONTB, fontSize: 38, color: P.white, margin: 0, isTextBox: true });
  s.addText(sub, { x: 0.8, y: 4.45, w: 10, h: 0.8, fontFace: FONT, fontSize: 16, color: 'B9CBD1', margin: 0, valign: 'top', isTextBox: true });
  s.addNotes(`Section ${num}: ${title}. ${sub}`);
  return s;
}

// 2 to 4 cards side by side: heading, bullets, optional footer line. o.cards = [{h, items:[], foot}]
function cols(pres, o) {
  const s = slide(pres, o);
  const n = o.cards.length, g = 0.22, W = 12.33, w = (W - g * (n - 1)) / n, y = 1.65;
  const fs = Math.max(o.fs || 0, n <= 3 ? 14 : (n === 4 ? 13 : 12)), hs = Math.max(o.hs || 0, n <= 3 ? 17 : 15);
  const need = (c) => {
    const cpl = (w - 0.4) / (fs * 0.0072);
    const lines = c.items.reduce((a, t) => a + Math.ceil(t.length / cpl), 0);
    return 0.9 + lines * fs * 1.25 / 72 + c.items.length * 8 / 72 + (c.foot ? 0.7 : 0.25);
  };
  const h = o.h || Math.min(5.2, Math.max(...o.cards.map(need)) + 0.2);
  o.cards.forEach((c, i) => {
    const x = 0.5 + i * (w + g);
    s.addText('', { x, y, w, h, shape: 'roundRect', rectRadius: 0.06, fill: { color: c.fill || P.soft }, line: { color: c.line || P.line, width: c.lineW || 1 } });
    s.addText(c.h, { x: x + 0.2, y: y + 0.15, w: w - 0.4, h: 0.5, fontFace: FONTB, fontSize: hs, color: c.accent || P.navy, margin: 0, valign: 'middle', isTextBox: true });
    const runs = c.items.map((tx, k) => ({ text: tx, options: { bullet: { indent: 14 }, breakLine: k < c.items.length - 1, paraSpaceAfter: 8 } }));
    s.addText(runs, { x: x + 0.2, y: y + 0.78, w: w - 0.4, h: h - 0.95 - (c.foot ? 0.6 : 0), fontFace: FONT, fontSize: fs, color: P.ink, margin: 0, valign: 'top', isTextBox: true });
    if (c.foot) s.addText(c.foot, { x: x + 0.2, y: y + h - 0.65, w: w - 0.4, h: 0.55, fontFace: FONTB, fontSize: 11.5, color: P.tealD, margin: 0, valign: 'middle', isTextBox: true });
  });
  if (o.j) jTag(s, 12.83 - 3.3, 0.3, 3.3, o.j);
  return s;
}

// Numbered steps in one row, each with a heading and short text below. o.steps = [{h, b, proof}]
function steps(pres, o) {
  const s = slide(pres, o);
  const n = o.steps.length, g = 0.18, W = 12.33, w = (W - g * (n - 1)) / n, y = 1.75, noProof = !o.steps.some((x) => x.proof), fs = noProof ? 15 : Math.max(o.fs || 0, 12.5);
  o.steps.forEach((st, i) => {
    const x = 0.5 + i * (w + g), k = st.org === 'b' ? ['FAEEDA', '9A5E0A'] : st.org === 'e' ? ['D5EFE9', '0F6E56'] : ['E1E9EC', '9FB3BC'];
    s.addText(`${i + 1}  ${st.h}`, { x, y, w, h: 0.95, shape: 'roundRect', rectRadius: 0.06, fill: { color: k[0] }, line: { color: k[1], width: 1.5 }, fontFace: FONTB, fontSize: 14, color: P.ink, align: 'center', valign: 'middle', margin: 4, isTextBox: true });
    if (i < n - 1) arrow(s, x + w + 0.01, y + 0.47, x + w + g - 0.01, y + 0.47, { width: 1.75 });
    s.addText(st.b, { x, y: y + 1.1, w, h: 1.9, fontFace: FONT, fontSize: fs, color: P.ink, margin: 2, valign: 'top', isTextBox: true });
    if (st.proof) s.addText(st.proof, { x, y: y + 3.05, w, h: 1.0, shape: 'roundRect', rectRadius: 0.05, fill: { color: P.tealL }, fontFace: FONTB, fontSize: 11.5, color: P.tealD, margin: 6, valign: 'middle', align: 'center', isTextBox: true });
  });
  if (o.foot) text(s, o.foot, 0.5, 6.05, 12.3, 0.6, { size: 13, color: P.sub });
  if (o.j) jTag(s, 12.83 - 3.3, 0.3, 3.3, o.j);
  return s;
}

// Question and answer cards (2 or 3 per slide)
function qa(pres, o) {
  const s = slide(pres, o);
  const n = o.pairs.length, g = 0.2, y0 = 1.65, h = (5.3 - g * (n - 1)) / n;
  o.pairs.forEach((p, i) => {
    const y = y0 + i * (h + g);
    s.addText('', { x: 0.5, y, w: 12.33, h, shape: 'roundRect', rectRadius: 0.06, fill: { color: P.soft }, line: { color: P.line, width: 1 } });
    s.addText(p.q, { x: 0.75, y: y + 0.1, w: 3.7, h: h - 0.2, fontFace: FONTB, fontSize: 15, color: P.tealD, margin: 0, valign: 'middle', isTextBox: true });
    s.addText(p.a, { x: 4.7, y: y + 0.1, w: 7.9, h: h - 0.2, fontFace: FONT, fontSize: 14, color: P.ink, margin: 0, valign: 'middle', isTextBox: true });
  });
  if (o.j) jTag(s, 12.83 - 3.3, 0.3, 3.3, o.j);
  return s;
}

// Native table. o.head = [..], o.rows = [[..]], o.widths = [in...]
function table(pres, o) {
  const s = slide(pres, o);
  const hdr = o.head.map((t) => ({ text: t, options: { bold: true, color: P.white, fill: { color: P.navy }, fontFace: FONTB, fontSize: 11.5, valign: 'middle' } }));
  const rows = o.rows.map((r, ri) => r.map((c, ci) => ({ text: c, options: { fontFace: ci === 0 ? FONTB : FONT, fontSize: o.fs || 11, color: P.ink, fill: { color: ri % 2 ? 'FFFFFF' : P.soft }, valign: 'middle' } })));
  s.addTable([hdr, ...rows], { x: 0.5, y: 1.65, w: 12.33, colW: o.widths, rowH: [0.45, ...o.rows.map(() => o.rowH || 0.7)], border: { type: 'solid', pt: 0.5, color: P.line }, margin: [0.04, 0.1, 0.04, 0.1] });
  if (o.foot) text(s, o.foot, 0.5, 6.62, 12.3, 0.35, { size: 9.5, color: P.mute });
  if (o.j) jTag(s, 12.83 - 3.3, 0.3, 3.3, o.j);
  return s;
}

// Big-number tiles. o.stats = [{v, l, j}]
function stats(pres, o) {
  const s = slide(pres, o);
  const n = o.stats.length, g = 0.22, w = (12.33 - g * (n - 1)) / n, y = 1.75, h = o.h || 2.5;
  o.stats.forEach((st, i) => {
    const x = 0.5 + i * (w + g);
    s.addText('', { x, y, w, h, shape: 'roundRect', rectRadius: 0.06, fill: { color: st.j ? P.amberL : P.soft }, line: { color: st.j ? P.amber : P.line, width: 1 } });
    s.addText(st.v, { x: x + 0.15, y: y + 0.2, w: w - 0.3, h: 0.9, fontFace: FONTB, fontSize: st.size || 34, color: st.j ? P.warnText : P.teal, margin: 0, align: 'center', valign: 'middle', isTextBox: true });
    s.addText(st.l, { x: x + 0.15, y: y + 1.1, w: w - 0.3, h: h - 1.2, fontFace: FONT, fontSize: 14, color: P.ink, margin: 0, align: 'center', valign: 'top', isTextBox: true });
  });
  if (o.body) text(s, o.body, 0.5, y + h + 0.35, 12.3, 2.2, { size: o.bodySize || 16, color: P.ink });
  if (o.j) jTag(s, 12.83 - 3.3, 0.3, 3.3, o.j);
  return s;
}

// Dashed placeholders for the team's photos and videos. o.slots = ['caption', ...]
function media(pres, o) {
  const s = slide(pres, o);
  const n = o.slots.length, cols = o.cols || n, rows = Math.ceil(n / cols), g = 0.22, w = (12.33 - g * (cols - 1)) / cols, h = (5.2 - g * (rows - 1)) / rows;
  o.slots.forEach((c, i) => {
    const x = 0.5 + (i % cols) * (w + g), y = 1.65 + Math.floor(i / cols) * (h + g);
    s.addText(`${o.what || 'Photo'} to add\n${c}`, { x, y, w, h, shape: 'roundRect', rectRadius: 0.05, fill: { color: 'FFFFFF' }, line: { color: P.amber, width: 1.5, dashType: 'dash' }, fontFace: FONT, fontSize: 13, color: P.warnText, align: 'center', valign: 'middle', margin: 8, isTextBox: true });
  });
  return s;
}

module.exports = { divider, cols, steps, qa, table, stats, media };
