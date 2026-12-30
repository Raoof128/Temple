// Guided walks from the eastern gate to the Most Holy Place. `view` is optional, in cubits; without it the
// camera uses the item's own viewpoint from views.js.
import { h, icon, longRef } from './ui-dom.js';

const at = (position, target) => ({ position, target });
export const TOURS = {
  tabernacle: [
    { id: 'tab.gate', title: 'The eastern gate', ref: 'EXO 27:16', text: 'The court had one way in, a screen of coloured yarn and linen on the east side. Everyone who came in walked west.' },
    { id: 'tab.altar', title: 'The altar', ref: 'EXO 27:1', text: 'The first thing inside the gate was fire. The bronze altar stood five cubits square and three high.' },
    { id: 'tab.laver', title: 'The basin', ref: 'EXO 30:19', text: 'The priests washed here before going further. Its shape and size are not given, so what you see is conjecture.' },
    { id: 'tab.tachash', title: 'The coverings', ref: 'EXO 26:14', text: 'From outside the sanctuary looked plain: goat hair, then dyed ram skins, then an outer skin whose animal is uncertain.' },
    { id: 'tab.door', title: 'The door of the tent', ref: 'EXO 26:36', text: 'A second screen in the same three colours closed the tent. Beyond it only priests went in.' },
    { id: 'tab.table', title: 'The table on the north side', ref: 'EXO 25:30', text: 'Twelve loaves lay on the table, renewed every Sabbath.' },
    { id: 'tab.lampstand', title: 'The lampstand on the south side', ref: 'EXO 25:31', text: 'Seven lamps on one piece of hammered gold lit the windowless room. Exodus gives its weight but not its height.' },
    { id: 'tab.incense', title: 'The altar of incense', ref: 'EXO 30:7', text: 'Incense burned here morning and evening, directly in front of the veil.' },
    { id: 'tab.veil', title: 'The veil', ref: 'EXO 26:33', text: 'Cherubim worked in blue, purple and scarlet marked the limit. The high priest passed it on one day of the year.' },
    { id: 'tab.ark', title: 'The Most Holy Place', ref: 'EXO 25:22', text: 'Behind the veil stood the ark alone, under the mercy seat and its two cherubim. The walk ends here.', view: at([-1.3, 3.1, -20.8], [0, 2.5, -25]) },
  ],
  temple: [
    { id: 'tmp.court', title: 'The court from the east', ref: '1KI 6:36', text: 'Three courses of cut stone and one of cedar enclosed the inner court. The house faces you, open to the east.', view: at([0, 13, 152], [0, 12, 20]) },
    { id: 'tmp.altar', title: 'The bronze altar', ref: '2CH 4:1', text: 'Four times as long as the altar of the tabernacle. First Kings refers to it but only Chronicles gives the size.' },
    { id: 'tmp.sea', title: 'The molten sea', ref: '1KI 7:23', text: 'Ten cubits across and thirty around, resting on twelve bronze oxen. The priests washed in it.' },
    { id: 'tmp.stands', title: 'The ten stands', ref: '1KI 7:27', text: 'Wheeled bronze stands carried a basin each, five on either side of the house.' },
    { id: 'tmp.jachin', title: 'Jachin and Boaz', ref: '1KI 7:21', text: 'Two bronze pillars stood at the porch, eighteen cubits high before the capitals. Whether they carried the roof is debated.', view: at([0, 11, 56], [0, 15, 18]) },
    { id: 'tmp.hekhal', title: 'The main hall', ref: '1KI 6:29', text: 'Forty cubits long, lined with cedar, carved with cherubim, palms and open flowers, and covered with gold.' },
    { id: 'tmp.lampstands', title: 'Ten lampstands', ref: '1KI 7:49', text: 'The tabernacle had one lampstand. Solomon set five on each side of the hall.' },
    { id: 'tmp.doorsDebir', title: 'The inner doors', ref: '1KI 6:31', text: 'Olive wood doors led to the inner sanctuary, with gold chains across the front.' },
    { id: 'tmp.cherubim', title: 'The great cherubim', ref: '1KI 6:27', text: 'Two figures ten cubits high spread their wings from wall to wall in a room twenty cubits on every side.', view: at([0, 8, -40.9], [0, 10.6, -51]) },
    { id: 'tmp.ark', title: 'The Most Holy Place', ref: '1KI 8:9', text: 'Under the wings stood the ark from the tabernacle, with nothing in it except the two stone tablets. The walk ends here.' },
  ],
};

export function createTour(app, root) {
  let stops = null, i = 0, timer = 0, auto = false, before = null;
  const heading = h('h2', { tabIndex: -1 }), text = h('p'), quote = h('blockquote'), count = h('p.fine'), ticks = h('div.ticks', { 'aria-hidden': 'true' });
  const back = h('button', { type: 'button', onclick: () => go(i - 1) }, 'Back');
  const next = h('button.primary', { type: 'button', onclick: () => (i === stops.length - 1 ? stop() : go(i + 1)) }, 'Next');
  const more = h('button.link', { type: 'button', onclick: () => app.open(stops[i].id, { focus: true, fly: false, verse: stops[i].ref }) }, 'Read the full entry');
  const play = h('input', { type: 'checkbox', onchange: () => { auto = play.checked; schedule(); } });
  root.append(ticks, h('button.quiet.close', { type: 'button', 'aria-label': 'End the walk', onclick: () => stop() }, icon('close')), count, heading, text, quote,
    h('div.actions', back, next, h('label.toggle', play, h('span', 'Play by itself')), more));
  root.addEventListener('keydown', (e) => { if (e.target.tagName === 'INPUT') return; if (e.key === 'ArrowRight' && i < stops.length - 1) go(i + 1); if (e.key === 'ArrowLeft' && i > 0) go(i - 1); });

  const schedule = () => { clearTimeout(timer); if (auto && stops && i < stops.length - 1) timer = setTimeout(() => go(i + 1, true), 5000 + (text.textContent.length + quote.textContent.length) * 55); };
  function go(n, quiet) {
    i = n; const s = stops[i], v = s.ref.match(/^(\w+) (\d+):(\d+)$/);
    count.textContent = `Stop ${i + 1} of ${stops.length}`; heading.textContent = s.title; text.textContent = s.text;
    quote.replaceChildren(app.scripture[v[1]][v[2]][v[3]].replace(/^“(?!.*”)/, ''), h('cite', longRef(s.ref)));
    ticks.replaceChildren(...stops.map((_, k) => h(k <= i ? 'i.on' : 'i')));
    back.disabled = i === 0; next.textContent = i === stops.length - 1 ? 'Finish' : 'Next'; more.hidden = !app.byId.has(s.id);
    app.closeDetail(); app.world.select(null); app.setView({ peel: 0 }, { auto: true }); 
    app.layout();
    if (s.view && !app.photoFor(s.id)) app.setView({ mode: 'orbit' }, { auto: true }).then(() => app.world.goTo(s.view, app.dur(2600))); else app.fly(s.id, 2600);
    if (quiet) app.say(`${s.title}. ${s.text}`); else heading.focus({ preventScroll: true });
    schedule();
  }
  function start(structure) {
    before ??= { peel: app.view.peel, section: app.view.section };
    app.setView({ section: false }, { auto: true });
    app.preferPhoto();
    stops = TOURS[structure]; root.hidden = false; document.body.dataset.tour = 'on';
    auto = play.checked = false; go(0);
  }
  function stop({ fly = true } = {}) {
    if (!stops) return;
    clearTimeout(timer); stops = null; auto = false; root.hidden = true; delete document.body.dataset.tour;
    app.setView(before, { auto: true }); before = null; app.layout();
    if (fly) app.fly('overview');
  }
  return { start, stop, get active() { return !!stops; } };
}
