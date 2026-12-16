const { newDeck } = require('./lib');
const T = require('./slides/tpl');
const A = require('./slides/content');
const E = require('./slides/content2');
const { ucDiagram, ucVideo, UC } = require('./slides/uc');
const OUT = process.argv[2] || 'KLE_Industry_SDV_Final_Review_v2.pptx';

const pres = newDeck('KLE industry project: Eclipse Software-Defined Vehicle final review');
// A  Introduction
require('./slides/title')(pres); A.team(pres); A.agenda(pres); A.glance(pres); A.evolution(pres);
// B  Eclipse SDV ecosystem
T.divider(pres, 1, 'The Eclipse SDV ecosystem', 'What a software-defined vehicle is, and every active project in the Eclipse SDV working group');
A.whatIsSdv(pres); A.groupInNumbers(pres); A.catVehicleData(pres); A.catOs(pres); A.catComms(pres); A.catTools(pres);
require('./slides/fullstack')(pres);
// C  Scope and our stack
T.divider(pres, 2, 'Scope and our stack', 'The agreed use cases, the industry shortlist, our architecture and how mature each part is');
A.useCases(pres); A.shortlist(pres); require('./slides/ourstack')(pres); A.layers1(pres); A.layers2(pres); A.layers3(pres);
A.maturity1(pres); A.maturity2(pres); A.maturity3(pres); A.customize(pres); A.ledaChanges(pres);
// D  Use cases
T.divider(pres, 3, 'Use cases', 'Eight flows. Each has a block diagram of what data moves where, and a live animation of the same flow');
UC.forEach((u) => { ucDiagram(pres, u); ucVideo(pres, u, `media/uc${u.id}-flow.gif`); });
// E  Engineering
T.divider(pres, 4, 'Engineering', 'Hardware, dependencies, how we integrated and validated, and what protects the system');
E.hardware(pres); E.dependencies(pres); E.integration(pres); E.devflow(pres); E.security(pres); E.secGaps(pres); E.failures(pres); E.failTests(pres); E.gaps(pres);
// F  Setup and results
T.divider(pres, 5, 'Our setup and results', 'Why we built it this way, how it behaves end to end, and what it showed');
E.whySetup(pres); E.endToEnd(pres); E.results(pres); E.photos1(pres); E.photos2(pres); E.videos(pres);
// G  Close
T.divider(pres, 6, 'What we learnt', 'Conclusion, lessons, the questions that point to SDV, limits and handover');
E.conclusion(pres); E.challenges(pres); E.learnt(pres); E.why1(pres); E.why2(pres); E.why3(pres); E.roadmap(pres); E.handover(pres); E.thanks(pres);

pres.writeFile({ fileName: OUT }).then((f) => console.log('wrote', f));
