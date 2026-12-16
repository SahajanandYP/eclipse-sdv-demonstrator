const { P, L, slide, text, box } = require('../lib');
// Slide with a looping data-flow animation and three key facts
module.exports = (pres, o) => {
  const s = slide(pres, { kicker: o.kicker, title: o.title, sub: o.sub, section: 'Use cases', notes: o.notes });
  s.addImage({ path: o.gif, x: 0.5, y: 1.6, w: 12.33, h: 12.33 * 560 / 1600, altText: o.alt });
  const y = 6.05, k = o.facts.length, g = 0.2, w = (12.33 - g * (k - 1)) / k;
  o.facts.forEach(([h, d], i) => box(s, 0.5 + i * (w + g), y, w, 0.85, h, d, { fill: P.soft, line: P.line, size: 12, bodySize: 10, align: 'left', margin: [4, 10, 4, 10] }));
  return s;
};
