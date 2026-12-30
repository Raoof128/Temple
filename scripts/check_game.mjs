// Plays the game in a browser. node scripts/check_game.mjs        both chapters, without 3D (about a minute)
//                              node scripts/check_game.mjs --3d   also every job and the first ending in the 3D view (slow without a graphics card)
import { finish, ok, run, tidy } from './browser.mjs';

const JOBS = { tabernacle: ['order', 'wagons', 'tally', 'cubits', 'layers', 'hook', 'room'], temple: ['oxen', 'pillars', 'wicks', 'proverbs', 'dull', 'one'] };
const at = (chapter, job) => ({ storage: { game: JSON.stringify({ chapter, scene: JOBS[chapter].indexOf(job), done: { [`${chapter}/${JOBS[chapter][0]}`]: 'done' } }) } });
const now = (p) => p.evaluate(() => ({ phase: document.getElementById('game').dataset.phase, line: document.querySelector('#game .line').textContent, detail: document.querySelector('#detail:not([hidden]) h2')?.textContent, focus: document.activeElement.textContent.slice(0, 40) }));
const open = async (p) => { await p.evaluate(() => { document.querySelector('.play').click(); document.querySelector('#game [data-k=go]').click(); }); await p.waitForFunction(() => document.getElementById('game').dataset.phase === 'roam'); await p.waitForTimeout(500); };
const toJob = (p) => p.evaluate(async () => { const g = document.getElementById('game'); for (let i = 0; i < 60 && !['job', 'end'].includes(g.dataset.phase); i++) { const o = g.querySelectorAll('.options .option-say'); (o.length ? o[o.length - 1] : g.querySelector('.foot .primary')).click(); await new Promise((r) => setTimeout(r, 10)); } });
const job = (size, chapter, id, steps, opt = {}) => run(`${size}-${id}`, size, `#${chapter}`, async (p, shot) => { await open(p); await toJob(p); await p.waitForTimeout(opt.flat ? 100 : 6000); await steps?.(p); ok(`${size} ${id}`, await tidy(p, id)); await shot('job'); }, { ...at(chapter, id), ...opt });

// Both chapters to the end, using hints and "Show me the next step", and a different answer each time there is a choice.
for (const size of ['desktop', 'phone']) await run(`play-${size}`, size, '#tabernacle', async (p, shot) => {
  await p.evaluate(() => { document.querySelector('.play').click(); document.querySelector('#game .chapters button').click(); }); await p.waitForTimeout(800);
  for (const chapter of ['tabernacle', 'temple']) {
    let phase = '', lost = 0, screens = 0;
    while (phase !== 'end' && screens++ < 900) {
      const s = await p.evaluate(async (n) => {
        const g = document.getElementById('game'), focus = g.contains(document.activeElement); if (g.dataset.phase === 'end') return { phase: 'end', focus };
        const o = g.querySelectorAll('.options .option-say'), b = o.length ? o[n % o.length] : g.dataset.phase === 'job' ? g.querySelector('[data-k=showme]') || g.querySelector('[data-k=hint]') : g.querySelector('.foot .primary');
        b.click(); await new Promise((r) => setTimeout(r, 15)); return { phase: g.dataset.phase, focus };
      }, screens);
      phase = s.phase; if (!s.focus) lost += 1; if (screens % 5 === 0) await tidy(p, `${size} ${chapter} screen ${screens}`);
    }
    ok(`${size}: ${chapter} played to the end`, phase === 'end', screens); ok(`${size}: focus always in the game`, !lost, lost); await shot(`${chapter}-end`);
    if (chapter === 'tabernacle') { await p.click('#game [data-k=go]'); await p.waitForFunction(() => document.querySelector('.game-title').textContent === 'Before the feast'); await p.waitForTimeout(800); }
  }
  const g = JSON.parse(await p.evaluate(() => localStorage.getItem('game'))); ok('saved', g.ended.tabernacle && g.ended.temple && Object.keys(g.done).length === 13, g);
  await p.click('#game [data-k=stay]'); await p.waitForTimeout(400); ok('back to exploring', await p.isHidden('#game') && await p.isVisible('#dock'));
}, { flat: true });

const drag = async (p, a, b) => { const x = await p.locator(a).first().boundingBox(), y = await p.locator(b).first().boundingBox(); await p.mouse.move(x.x + 20, x.y + 15); await p.mouse.down(); await p.mouse.move(x.x + 60, x.y + 30, { steps: 3 }); await p.mouse.move(y.x + y.width / 2, y.y + y.height / 2, { steps: 4 }); await p.mouse.up(); await p.waitForTimeout(100); };
await job('desktop', 'tabernacle', 'order', async (p) => {
  await drag(p, '[data-drag=sockets]', '[data-drop=place]'); ok('drag a stick', await p.locator('.placed li').count() === 1);
  await drag(p, '[data-drag=boards]', '.speaker'); ok('a drop elsewhere does nothing', await p.locator('.placed li').count() === 1); await p.click('[data-k=boards]'); ok('click still works', await p.locator('.placed li').count() === 2);
}, { flat: true });
await job('desktop', 'tabernacle', 'wagons', async (p) => { await drag(p, '.crate', '[data-drop="on:2"]'); ok('drag onto a wagon', await p.locator('[data-drop="on:2"] .block').count() === 1); await p.click('.block'); ok('take it off', await p.locator('.block').count() === 0); }, { flat: true });
await job('desktop', 'temple', 'one', async (p) => { for (let i = 0; i < 40 && (await now(p)).phase === 'job'; i++) await p.click(/is level/.test(await p.textContent('#game .cue')) ? '#game .part .primary' : '#game .part button:has-text("Wait")'); ok('trumpets, without a clock', (await now(p)).phase === 'talk', await now(p)); }, { flat: true });
await job('desktop', 'temple', 'one', async (p) => { await p.check('#game input[type=checkbox]'); await p.click('#game .part .primary'); const x = () => p.evaluate(() => document.querySelector('.beat i')?.getBoundingClientRect().left); await p.waitForTimeout(500); const a = await x(); await p.waitForTimeout(400); ok('trumpets, in time: the mark moves', await x() > a, a); }, { flat: true });
await run('keys', 'desktop', '#tabernacle', async (p) => {
  await p.click('.play'); await p.click('#game .chapters button'); await p.waitForTimeout(600); await p.keyboard.press('Enter'); ok('Enter meets the porter', /first month/.test((await now(p)).line), await now(p));
  await p.click('#game .ref'); await p.waitForTimeout(300); ok('a reference opens the reader', (await now(p)).detail === 'Exodus 40:17', await now(p)); await p.keyboard.press('Escape'); ok('Escape closes it', !(await now(p)).detail);
  await p.evaluate(() => document.querySelector('#game .next').focus()); await p.keyboard.press('Space'); ok('Space moves on', /new one/.test((await now(p)).line), await now(p)); await p.keyboard.press('Space'); await p.keyboard.press('1'); ok('1 chooses the first answer', /Forty-eight/.test((await now(p)).line), await now(p));
}, { flat: true });

if (process.argv.includes('--3d')) {
  for (const size of ['desktop', 'phone']) for (const [chapter, ids] of Object.entries(JOBS)) for (const id of ids) await job(size, chapter, id);
  await run('ending', 'desktop', '#tabernacle', async (p, shot) => {
    await open(p); await toJob(p); await p.click('[data-k=skip]');
    for (let i = 0; i < 40; i++) { const s = await now(p); if (s.phase === 'end') break; if (/covered the Tent/.test(s.line)) { await p.waitForTimeout(8000); await shot('cloud'); } await p.evaluate(() => { const o = document.querySelectorAll('.options .option-say'); (o.length ? o[0] : document.querySelector('#game .foot .primary')).click(); }); await p.waitForTimeout(60); }
    ok('the first ending', (await now(p)).phase === 'end');
  }, at('tabernacle', 'room'));
}
finish();
