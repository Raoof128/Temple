// Search, entries, addresses, WebMCP tools, variants, download and help, in the 3D view: node scripts/check_explorer.mjs (after npm run build)
import { finish, ok, run } from './browser.mjs';
const init = () => { window.__t = {}; window.toolManager = { registerTool: async (t) => { window.__t[t.name] = t; }, waitForToolsUntil: (p) => { window.__w = p; } }; };

  await run('explorer', 'desktop', '', async (p, s) => {
    const st = () => p.evaluate(() => ({ hash: location.hash, focus: document.activeElement.tagName + '#' + document.activeElement.id + ':' + document.activeElement.textContent.slice(0, 40), h2: document.querySelector('#detail:not([hidden]) h2')?.textContent, mode: document.body.dataset.mode, title: document.title }));
    const T = (n, i) => p.evaluate(([n, i]) => window.__t[n].execute(i), [n, i]);
    ok('tools', (await p.evaluate(() => Object.keys(window.__t).join())) === 'search,get_component,show_component,set_view,list_viewpoints,go_to_viewpoint', await p.evaluate(() => Object.keys(window.__t).join()));
    ok('schemas', await p.evaluate(() => Object.values(window.__t).every((t) => t.naturalLanguageProperties.inputSchema && t.naturalLanguageProperties.outputSchema)));
    await p.keyboard.press('/'); await p.keyboard.type('bronze sea'); await p.waitForTimeout(300); await p.keyboard.press('Enter'); await p.waitForTimeout(4000);
    let x = await st(); ok('search switches structure', x.hash === '#temple/tmp.sea' && /H2/.test(x.focus), JSON.stringify(x));
    await p.goBack(); await p.waitForTimeout(4000); x = await st(); ok('back', x.hash === '' || /tabernacle/.test(x.hash), JSON.stringify(x)); 
    ok('back closes', !x.h2, JSON.stringify(x));
    await p.keyboard.press('/'); await p.keyboard.press('ControlOrMeta+a'); await p.keyboard.type('exodus 26:33'); await p.waitForFunction(() => /things and/.test(document.getElementById('status').textContent), null, { timeout: 5000 }).catch(() => {});
    ok('live', /things and/.test(await p.textContent('#status')), await p.textContent('#status'));
    const n = await p.$$eval('.option', (o) => o.length); for (let i = 0; i < n - 1; i++) await p.keyboard.press('ArrowDown'); await p.keyboard.press('Enter'); await p.waitForTimeout(2500); x = await st(); ok('verse', x.hash.includes('EXO.26.33') && x.h2 === 'Exodus 26:33', JSON.stringify(x)); await s('verse');
    await p.keyboard.press('Escape'); x = await st(); ok('esc closes', !x.h2); ok('focus returns', !/BODY/.test(x.focus), x.focus);
    await p.keyboard.press('/'); await p.keyboard.press('ControlOrMeta+a'); await p.keyboard.type('zzqx'); await p.waitForTimeout(300); ok('none', (await p.textContent('#results')).includes('Nothing matches')); await p.keyboard.press('Escape'); await p.keyboard.press('Escape');
    ok('results hidden', await p.isHidden('#results'));
    const r = await T('search', { query: 'lampstand' }); ok('mcp search', r.components.length && r.verses.length);
    const c = await T('get_component', { id: 'tab.ark' }); ok('mcp get', c.component.dims[0].metres > 1 && c.verses.length > 5);
    ok('mcp show', (await T('show_component', { id: 'tmp.boaz' })).shown === 'tmp.boaz'); await p.waitForTimeout(500);
    const v = await T('set_view', { structure: 'tabernacle', peel: 4, time: 'dusk', evidence: true }); ok('mcp view', v.view.peel === 4 && v.view.structure === 'tabernacle', JSON.stringify(v)); 
    ok('mcp bad', await p.evaluate(() => window.__t.set_view.execute({ peel: 9 }).then(() => false, (e) => e instanceof RangeError)));
    ok('mcp views', (await T('list_viewpoints', {})).viewpoints.length > 0); 
    const g = await T('go_to_viewpoint', { id: (await T('list_viewpoints', {})).viewpoints[0].id }); ok('mcp go', g.viewpoints[0].current, JSON.stringify(g)); ok('photo mode', (await st()).mode === 'photo');
    await p.click('#dock >> text="View"'); await p.waitForTimeout(200); await p.check('#left >> label:has-text("Cut away") >> input'); await p.waitForTimeout(800); ok('model-only leaves photo', (await st()).mode === 'orbit', JSON.stringify(await st()));
    await p.click('#left >> label:has-text("one cubit")'); await p.waitForTimeout(5000); ok('variant rebuilds', await p.isHidden('#cover'));
    await p.check('#left input[value=royal]'); await p.click('#dock >> text=All items'); await p.click('.item >> text=Boards of the Tabernacle'); await p.waitForTimeout(3000); ok('royal metres', (await p.textContent('#detail')).includes('royal (long) cubit') || (await p.textContent('#detail')).includes('Royal'), ''); await s('boards');
    const [d] = await Promise.all([p.waitForEvent('download'), p.click('text=Download 3D model')]); ok('glb', d.suggestedFilename() === 'tab-boards.glb'); await p.waitForTimeout(500); console.log(await p.textContent('.actions [role=status]'));
    await p.click('text=Copy link'); await p.waitForTimeout(400); console.log(await p.textContent('.actions [role=status]'));
    await p.keyboard.press('Escape'); await p.keyboard.press('Escape'); await p.keyboard.press('?'); await p.waitForTimeout(200); await s('help'); ok('help', await p.isVisible('dialog[open]')); await p.keyboard.press('Escape');
    await p.mouse.move(700, 420); await p.waitForTimeout(1200); await p.mouse.move(705, 425); await p.waitForTimeout(1500); console.log('tip:', await p.textContent('#tip'), await p.isVisible('#tip'));
    // tab order: everything focusable has a visible name
    console.log('unnamed:', await p.evaluate(() => [...document.querySelectorAll('button,input,select,a[href]')].filter((e) => !(e.getAttribute('aria-label') || e.textContent.trim() || e.labels?.[0]?.textContent.trim())).map((e) => e.outerHTML.slice(0, 90)).join('|') || 'none'));
  }, { init });
  await run('no-webgl', 'desktop', '#tabernacle/tab.ark', async (p, s) => { await s('x'); ok('no webgl entry', (await p.textContent('#detail')).includes('Ark')); }, { flat: true });
finish();
