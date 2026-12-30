// Writes every line of the game to one text file, to read the humour: node scripts/game_script.mjs [file]
import { chapters } from '../src/game/index.js'; import { readFileSync, writeFileSync } from 'node:fs';
import { resolveRef, refLabel } from '../src/core/schema.js';
const sc = JSON.parse(readFileSync(new URL('../data/scripture.json', import.meta.url))), cast = JSON.parse(readFileSync(new URL('../src/game/cast.json', import.meta.url))), nm = Object.fromEntries([...cast.tabernacle, ...cast.temple].map((p) => [p.id, p.name.toUpperCase()]));
const L = []; const w = (d, s) => L.push('  '.repeat(d) + s);
const st = (x, d) => { for (const s of x ?? []) { if (s.quote) w(d, `${s.by ? `${nm[s.by]} quotes ` : 'SCRIPTURE '}${refLabel(s.quote)}: ${s.part ?? resolveRef(sc, s.quote)[0].text}`); else if (s.you) { for (const o of s.you) { w(d, `> YOU: ${o.say}${o.back ? '  (the choice comes back)' : ''}`); st(o.then, d + 2); } } else if (s.say) w(d, `${nm[s.by]}: ${s.say}`); else if (s.note) w(d, `NARRATOR: ${s.note}`); else w(d, `(${Object.entries(s).map(([k, v]) => `${k} ${v}`).join(', ')})`); } };
for (const c of chapters) {
  w(0, `\n======== ${c.title.toUpperCase()} (${refLabel(c.date)}) ========`); w(0, c.blurb); w(0, `Titles, in order: ${c.ranks.join(' / ')}`);
  for (const s of c.scenes) {
    const j = s.job; w(0, `\n---- ${s.title}: ${s.task} [${nm[s.who]}, ${j.kind}]`); st(s.before, 0); w(0, `\n  JOB. ${j.prompt}`); const n = nm[s.who]; const one = (k, v) => v && w(1, `${k}: ${v}`);
    for (const [k, v] of Object.entries(Array.isArray(j.early) ? {} : j.early ?? {})) for (const [m, t] of Object.entries(v)) one(`too early, ${k}${m === 'any' ? '' : ` (needs ${m})`}`, t); for (const [k, v] of Object.entries(j.right ?? {})) one(`right, ${k}`, v);
    for (const [k, v] of Object.entries({ breaks: j.breaks, over: j.over, under: j.under, exact: j.exact, near: j.near, 'half right': j.off, 'far off': j.far, wrong: Array.isArray(j.wrong) ? j.wrong : null, early: Array.isArray(j.early) ? j.early : null, late: j.late, good: j.good })) (v ?? []).forEach((t) => one(k, t));
    for (const k of ['half', 'saysSo', 'turned', 'crowded', 'inward', 'many', 'few', 'none', 'wrongAny', 'nothing']) one(k, j[k]);
    (j.rounds ?? []).forEach((r) => Array.isArray(r) ? w(1, `cues: ${r.join(' | ')}`) : (one('asks', r.ask), one('exact', r.exact), one('if you guess a number', r.guessed), one('if you say the text is silent', r.unsaid)));
    (j.targets ?? []).forEach((t) => { one('asks', t.ask); one('found', t.found); st(t.more, 2); }); if (j.wrong && !Array.isArray(j.wrong)) for (const [k, v] of Object.entries(j.wrong)) one(`wrong, ${k}`, v);
    (j.people ?? []).forEach((p) => st(p.then, 1)); (j.answers ?? []).forEach((a) => { w(1, `> YOU: ${a.say}`); st(a.then, 3); }); (j.opinions ?? []).forEach((o) => one('opinion', o.say)); if (j.names) one('names', j.names.join(', '));
    (j.troubles ?? []).forEach((t) => { one(t.from, t.text); w(2, `answer ${refLabel(t.answer)}: ${resolveRef(sc, t.answer)[0].text}`); w(2, `then: ${t.right}`); }); for (const [k, v] of Object.entries(j.spare ?? {})) one(`spare card ${refLabel(k)}`, v);
    j.hints.forEach((t, i) => one(`hint ${i + 1}`, t)); (j.hintSilent ?? []).forEach((t, i) => one(`hint ${i + 1}, basin`, t));
    w(0, ''); st(s.after, 0); w(0, '  If skipped:'); st(s.skip, 1); w(0, `  Note afterwards [${s.fact.basis}; ${s.fact.refs.map(refLabel).join(', ')}]: ${s.fact.text}`);
  }
  w(0, '\n---- THE END OF THE CHAPTER. Nobody speaks.'); st(c.ending, 0); w(0, '\n---- A word between jobs'); for (const v of Object.entries(c.chat)) st(v[1].map((x) => (typeof x === 'string' ? { by: v[0], say: x } : { by: v[0], ...x })), 0);
}
const file = process.argv[2] ?? 'game-script.txt'; writeFileSync(file, L.join('\n') + '\n'); console.log(`${L.length} lines in ${file}`);
