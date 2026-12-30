// Help and method. Plain words, and candid about what this model cannot know.
import { NOTICE } from '../game/ui-game.js';
import { CUBITS, EVIDENCE } from '../core/schema.js';
import { h, icon, mark } from './ui-dom.js';

const dialog = (title, ...body) => {
  const d = h('dialog.cloth', { 'aria-label': title }, h('header', h('button.quiet.close', { type: 'button', 'aria-label': 'Close', onclick: () => d.close() }, icon('close')), h('h2', title)), h('div.prose', body));
  d.addEventListener('click', (e) => { if (e.target === d) d.close(); });
  document.body.append(d);
  return d;
};
const keys = (rows) => h('table.keys', h('tbody', rows.map(([k, t]) => h('tr', h('th', { scope: 'row' }, k), h('td', t)))));

export function createDialogs() {
  const help = dialog('Controls',
    h('h3', 'Model'), keys([['Drag', 'Turn the view'], ['Scroll or pinch', 'Move closer or further away'], ['Right drag or two fingers', 'Slide the view sideways'], ['Click or tap a part', 'Open its entry']]),
    h('h3', 'Photoreal'), keys([['Drag', 'Look around from where you stand'], ['Click a ring', 'Go to that viewpoint'], ['W or S, up or down', 'Move on, or back'], ['Viewpoints', 'Every standing point as a list']]),
    h('h3', 'Walk'), keys([['W A S D or arrows', 'Walk, once the 3D view is focused'], ['Shift', 'Walk faster'], ['Drag', 'Turn your head'], ['Thumb pad', 'Walk on a touch screen']]),
    h('h3', 'Keyboard'), keys([['/', 'Search'], ['Up, Down, Enter', 'Choose a result'], ['Esc', 'Close what is open, or stop walking'], ['?', 'This list']]));
  const about = dialog('About and method',
    h('p', 'This is a reconstruction. No drawing or remains of either building survive, so the model is built from what the biblical text says, and it marks every place where the text runs out.'),
    h('p', 'The photoreal view is a set of path-traced renders of the same model, made by simulating light from fixed viewpoints. They are not photographs, and a realistic surface does not make a guess any more certain.'),
    h('h3', 'How sure is each part?'),
    h('ul.key-list', Object.entries(EVIDENCE).map(([k, e]) => h('li', mark(k, { label: true }), h('span', e.hint)))),
    h('p', 'Every number in an entry carries one of these marks. A stated number links to its verse. An inferred or guessed number says why it was chosen.'),
    h('h3', 'How long is a cubit?'),
    h('p', 'Nobody knows exactly. The model is built in cubits, so its proportions do not depend on the answer. Metres do. You can choose between two common estimates:'),
    h('ul', Object.values(CUBITS).map((c) => h('li', c.label))),
    h('p', 'Ezekiel 40:5 speaks of a cubit that is a hand width longer than the ordinary one, and 2 Chronicles 3:3 says Solomon’s builders used “the first measure”. Neither gives a length we can check.'),
    h('h3', 'Where readers disagree'),
    h('p', 'Some verses can be read in more than one way. Entries list the reading shown, the others, and the reason for the choice. For the boards of the tabernacle and the porch of the temple you can switch between readings in the View panel.'),
    h('h3', 'The story'),
    h('p', NOTICE), h('p', 'Some of the people are named in the text and some are invented to stand for a group that it mentions. Each one says which. The jobs keep to what the text gives, and when a number or a detail is ours, the note after the job says so.'),
    h('h3', 'Text and type'),
    h('p', 'Scripture is from the World English Bible, which is in the public domain. The typefaces are cut-down versions of Gentium Book Plus and Alegreya Sans, used under the SIL Open Font License.'));
  return { help: () => help.showModal(), about: () => about.showModal(), get open() { return help.open || about.open; } };
}
