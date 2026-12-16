const { makeGif } = require('./gif');
const UC = require('./slides/ucdata');
(async () => {
  for (const u of UC) {
    const flow = { rows: [6, u.nodes.length - 6], packets: 3, label: u.gifLabel, nodes: u.nodes.map(([t, d, o]) => ({ t, d, o })) };
    await makeGif(flow, `media/uc${u.id}-flow.gif`, { frames: 48, delay: 110 });
    console.log('gif', u.id);
  }
})();
