// Shared look and helpers for the final review deck (16:9 wide, 13.333 x 7.5 in).
const pptxgen = require('pptxgenjs');

const FONT = 'Segoe UI';
const FONTB = 'Segoe UI Semibold';

const P = {
  ink: '14232B', sub: '52616B', mute: '8A94A0', line: 'D7DEE3', soft: 'F4F7F8', white: 'FFFFFF',
  teal: '0F8B7A', tealD: '0B5F55', tealL: 'E1F5EE', navy: '0E2A33',
  amber: 'B8740A', amberL: 'FAEEDA', warnText: '854F0B',
};

// One colour per stack layer, used the same way on every architecture slide.
const NEUTRAL = { c: '0E2A33', f: 'F4F7F8' };
const L = { hw: { ...NEUTRAL, name: 'Hardware' }, os: { ...NEUTRAL, name: 'OS and runtime' }, data: { ...NEUTRAL, name: 'Vehicle data' }, apps: { ...NEUTRAL, name: 'Vehicle apps' }, conn: { ...NEUTRAL, name: 'Connectivity' }, cloud: { ...NEUTRAL, name: 'Cloud and fleet' }, ai: { ...NEUTRAL, name: 'AI' }, tools: { ...NEUTRAL, name: 'Tools and testing' } };
// Origin colouring on diagrams: Eclipse project = teal, built by our team = amber, anything else = neutral
const ORG = { e: { f: 'D5EFE9', c: '0F6E56' }, b: { f: 'FAEEDA', c: '9A5E0A' }, x: { f: 'EEF3F5', c: '52616B' } };

const SLIDE_W = 13.333, SLIDE_H = 7.5, MX = 0.5;

function newDeck(title) {
  const pres = new pptxgen();
  pres.layout = 'LAYOUT_WIDE';
  pres.title = title;
  pres.author = 'KLE Tech University';
  pres.company = 'KLE Tech University industry project';
  pres.theme = { headFontFace: FONTB, bodyFontFace: FONT };
  pres.defineSlideMaster({
    title: 'CONTENT',
    background: { color: P.white },
    objects: [
      { text: { text: 'KLE Tech University industry project     Eclipse Software-Defined Vehicle: final review', options: { x: MX, y: 7.08, w: 9, h: 0.25, fontFace: FONT, fontSize: 9, color: P.mute, margin: 0 } } },
    ],
    slideNumber: { x: 12.3, y: 7.08, w: 0.55, h: 0.25, fontFace: FONT, fontSize: 9, color: P.mute, align: 'right' },
  });
  pres.defineSlideMaster({ title: 'DARK', background: { color: P.navy } });
  return pres;
}

// Slide with kicker, headline and optional subtitle. Content area is y 1.55 to 6.95.
function slide(pres, { kicker, title, sub, notes, section }) {
  if (section) {
    pres._secs = pres._secs || new Set();
    if (!pres._secs.has(section)) { pres._secs.add(section); pres.addSection({ title: section }); }
  }
  const s = pres.addSlide({ masterName: 'CONTENT', sectionTitle: section });
  s.addText((kicker || '').toUpperCase(), { x: MX, y: 0.32, w: 9, h: 0.25, fontFace: FONTB, fontSize: 10, color: P.teal, charSpacing: 2, margin: 0, isTextBox: true });
  s.addText(title, { x: MX, y: 0.58, w: 12.3, h: 0.6, fontFace: FONTB, fontSize: 26, color: P.ink, margin: 0, valign: 'middle', isTextBox: true });
  if (sub) s.addText(sub, { x: MX, y: 1.18, w: 12.3, h: 0.3, fontFace: FONT, fontSize: 13, color: P.sub, margin: 0, isTextBox: true });
  if (notes) s.addNotes(notes);
  return s;
}

// Rounded box with a bold title and optional body lines. opts: fill, line, lineW, dash, color, size, bodySize, align, valign
function box(s, x, y, w, h, title, body, o = {}) {
  const runs = [];
  if (title) runs.push({ text: title, options: { fontFace: FONTB, bold: false, fontSize: o.size || 11, color: o.color || P.ink, breakLine: !!body } });
  if (body) runs.push({ text: body, options: { fontFace: FONT, fontSize: o.bodySize || 9, color: o.bodyColor || P.sub } });
  s.addText(runs, {
    x, y, w, h, shape: 'roundRect', rectRadius: o.radius === undefined ? 0.06 : o.radius,
    fill: { color: o.fill || P.white },
    line: { color: o.line || P.line, width: o.lineW || 0.75, dashType: o.dash || 'solid' },
    margin: o.margin === undefined ? [3, 6, 3, 6] : o.margin,
    align: o.align || 'center', valign: o.valign || 'middle', isTextBox: true,
    objectName: o.name,
  });
}

// Plain text helper
function text(s, str, x, y, w, h, o = {}) {
  s.addText(str, {
    x, y, w, h, fontFace: o.bold ? FONTB : FONT, fontSize: o.size || 12, color: o.color || P.ink,
    align: o.align || 'left', valign: o.valign || 'top', margin: 0, isTextBox: true, charSpacing: o.spacing, lineSpacingMultiple: o.line,
  });
}

// Layer label (small coloured heading)
function layerLabel(s, x, y, w, h, layer, label) {
  s.addText(label || layer.name, { x, y, w, h, shape: 'roundRect', rectRadius: 0.05, fill: { color: layer.c }, fontFace: FONTB, fontSize: 9.5, color: P.white, align: 'center', valign: 'middle', margin: 2, isTextBox: true });
}

// Arrow from (x1,y1) to (x2,y2)
function arrow(s, x1, y1, x2, y2, o = {}) {
  s.addShape('line', {
    x: Math.min(x1, x2), y: Math.min(y1, y2), w: Math.abs(x2 - x1), h: Math.abs(y2 - y1), flipH: x2 < x1, flipV: y2 < y1,
    line: { color: o.color || P.sub, width: o.width || 1.5, dashType: o.dash || 'solid', endArrowType: o.noHead ? undefined : 'triangle', beginArrowType: o.both ? 'triangle' : undefined },
  });
}

// Small pill (origin or status tag)
function pill(s, x, y, w, str, fill, color) {
  s.addText(str, { x, y, w, h: 0.2, shape: 'roundRect', rectRadius: 0.1, fill: { color: fill }, fontFace: FONTB, fontSize: 7.5, color, align: 'center', valign: 'middle', margin: 0, isTextBox: true });
}

// Amber note for facts that wait for the Jetson handover documents
function jTag(s, x, y, w, str) {
  s.addText(str || 'To confirm from the Jetson handover', { x, y, w, h: 0.24, shape: 'roundRect', rectRadius: 0.12, fill: { color: P.amberL }, line: { color: P.amber, width: 0.75 }, fontFace: FONTB, fontSize: 8.5, color: P.warnText, align: 'center', valign: 'middle', margin: 0, isTextBox: true });
}

module.exports = { pptxgen, P, L, ORG, FONT, FONTB, SLIDE_W, SLIDE_H, MX, newDeck, slide, box, text, layerLabel, arrow, pill, jTag };
