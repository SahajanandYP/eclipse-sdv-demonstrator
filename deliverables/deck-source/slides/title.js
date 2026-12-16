const { P, L, FONT, FONTB, text, box } = require('../lib');
module.exports = (pres) => {
  const s = pres.addSlide({ masterName: 'DARK' });
  s.addText('KLE TECH UNIVERSITY  |  INDUSTRY PROJECT', { x: 0.8, y: 0.8, w: 8, h: 0.3, fontFace: FONTB, fontSize: 12, color: '5DCAA5', charSpacing: 3, margin: 0, isTextBox: true });
  s.addText('A software-defined vehicle\nbuilt on Eclipse open source', { x: 0.8, y: 1.9, w: 7.4, h: 2.0, fontFace: FONTB, fontSize: 40, color: P.white, margin: 0, valign: 'top', isTextBox: true });
  s.addText('Final review of the Eclipse SDV demonstrator: from CAN signals on a drive-by-wire skateboard to fleet management, owner updates and an AI health assistant, over the internet only.', { x: 0.8, y: 3.85, w: 6.8, h: 1.1, fontFace: FONT, fontSize: 15, color: 'B9CBD1', margin: 0, valign: 'top', isTextBox: true });
  s.addText('December 2026', { x: 0.8, y: 6.5, w: 4, h: 0.3, fontFace: FONT, fontSize: 12, color: '8FA6AE', margin: 0, isTextBox: true });
  // The stack, as the visual motif: one bar per layer in the colours used on every diagram
  const bars = [['Cloud, fleet and AI', '0B5F55', 'FFFFFF'], ['Connectivity', '0F8B7A', 'FFFFFF'], ['Vehicle apps', '3AA899', 'FFFFFF'], ['Vehicle data', '6BC2B5', '0E2A33'], ['OS and runtime', 'A5DAD1', '0E2A33'], ['Hardware', 'D5EFE9', '0E2A33']];
  bars.forEach(([name, fillc, txt], i) => {
    s.addText(name, { x: 8.6, y: 1.3 + i * 0.95, w: 4.0, h: 0.75, shape: 'roundRect', rectRadius: 0.08, fill: { color: fillc }, line: { color: fillc, width: 0.5 }, fontFace: FONTB, fontSize: 14, color: txt, align: 'center', valign: 'middle', margin: 4, isTextBox: true });
  });
  s.addNotes('Opening slide. The coloured stack on the right is the legend for every architecture diagram in the deck: the same colour always means the same layer.');
  return s;
};
