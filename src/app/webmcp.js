// WebMCP (W3C draft, 29 December 2026): lets an in-browser agent use the same actions as the interface.
// Does nothing when window.toolManager is missing.
import { CUBITS, EVIDENCE, resolveRef } from '../core/schema.js';
import { BOARD_VARIANTS } from '../model/tabernacle.js';
import { PORCH_VARIANTS } from '../model/temple.js';

const str = (description, extra = {}) => ({ type: 'string', description, ...extra });
const obj = (properties, required = []) => ({ type: 'object', properties, required, additionalProperties: false });
const list = { type: 'array', items: { type: 'object' } };
const structure = str('Which building', { enum: ['tabernacle', 'temple'] });

export function registerTools(app) {
  let manager;
  try { manager = window.toolManager; } catch { return; }
  if (typeof manager?.registerTool !== 'function') return;
  const find = (id) => { const c = app.byId.get(id); if (!c) throw new RangeError(`No component "${id}". Use search to find ids such as tab.ark or tmp.sea.`); return c; };
  const viewSchema = {
    mode: str('How to move', { enum: ['photo', 'orbit', 'walk'], description: 'photo: rendered viewpoints, when available. orbit: turn the 3D model. walk: at eye level' }), peel: { type: 'integer', minimum: 0, maximum: 5, description: 'Layers removed from the outside in, 0 (complete) to 5' }, section: { type: 'boolean', description: 'Cut away the south side' },
    time: str('Time of day', { enum: ['day', 'dusk', 'night'] }), cubit: str('Cubit used for metres', { enum: Object.keys(CUBITS) }), evidence: { type: 'boolean', description: 'Colour by evidence level' },
    dimensions: { type: 'boolean', description: 'Dimension lines on the selected item' }, camp: { type: 'boolean', description: 'Camp of Israel around the tabernacle' },
    boards: str('Tabernacle board thickness', { enum: Object.keys(BOARD_VARIANTS) }), porch: str('Temple porch height', { enum: Object.keys(PORCH_VARIANTS) }),
  };
  const valid = (k, v) => { const s = viewSchema[k]; return s && (s.enum ? s.enum.includes(v) : s.type === 'boolean' ? typeof v === 'boolean' : Number.isInteger(v) && v >= 0 && v <= 5); };
  const tools = [
    { name: 'search', title: 'Search items and verses', effect: 'none',
      description: 'Search the parts of the Tabernacle and Solomon’s Temple, and the Bible verses they are built from. Accepts plain words or a reference such as "Exodus 26:14". Returns component ids for the other tools.',
      input: obj({ query: str('Words or a Bible reference', { minLength: 1, maxLength: 200 }), structure }, ['query']),
      output: obj({ components: list, verses: list }, ['components', 'verses']),
      run: ({ query, structure: s }) => app.search(String(query ?? '').slice(0, 200), { structure: s }) },
    { name: 'get_component', title: 'Read one entry', effect: 'none',
      description: 'Full entry for one component: measurements in cubits and metres, the evidence level of each (stated, inferred or conjecture), debated readings, sources, and the text of every cited verse.',
      input: obj({ id: str('Component id, for example tab.ark') }, ['id']),
      output: obj({ component: { type: 'object' }, verses: list, sources: list, evidenceLevels: { type: 'object' } }, ['component', 'verses', 'sources', 'evidenceLevels']),
      run: ({ id }) => {
        const c = find(id), m = CUBITS[app.view.cubit].m;
        return { component: { ...c, dims: (c.dims ?? []).map(({ measure, ...d }) => ({ ...d, metres: +(d.cubits * (measure?.axis === 'area' ? m * m : m)).toFixed(3) })) },
          verses: c.refs.flatMap((r) => resolveRef(app.scripture, r)), sources: (c.sources ?? []).map((s) => ({ id: s, ...app.sources[s] })), evidenceLevels: EVIDENCE };
      } },
    { name: 'show_component', title: 'Show an item in 3D', effect: 'modifies',
      description: 'Move the camera to a component and open its entry for the person to see. Switches between the Tabernacle and the Temple when needed.',
      input: obj({ id: str('Component id, for example tmp.sea') }, ['id']),
      output: obj({ shown: str('Id now shown'), name: str('Its name'), structure }, ['shown', 'name', 'structure']),
      run: async ({ id }) => { const c = find(id); await app.open(id); return { shown: id, name: c.name, structure: c.structure }; } },
    { name: 'set_view', title: 'Change the view', effect: 'modifies',
      description: 'Change what the 3D view shows. Only the settings given are changed.',
      input: obj({ structure, ...viewSchema }), output: obj({ view: { type: 'object' } }, ['view']),
      run: async ({ structure: s, ...patch }) => {
        for (const [k, v] of Object.entries(patch)) if (!valid(k, v)) throw new RangeError(`Bad value for ${k}`);
        if (s && !['tabernacle', 'temple'].includes(s)) throw new RangeError('structure must be tabernacle or temple');
        if (s) await app.switchTo(s);
        await app.setView(patch);
        return { view: { structure: app.structure, ...app.view } };
      } },
  ];
  const views = () => (app.world.stations ?? []).map(({ id, name, place }) => ({ id, name, place, current: app.world.state.station === id }));
  tools.push(
    { name: 'list_viewpoints', title: 'List viewpoints', effect: 'none', description: 'Rendered viewpoints in the building now shown. Path-traced renders of the reconstruction, not photographs. Empty when this copy has none.',
      input: obj({}), output: obj({ viewpoints: list }, ['viewpoints']), run: () => ({ viewpoints: views() }) },
    { name: 'go_to_viewpoint', title: 'Go to a viewpoint', effect: 'modifies', description: 'Stand at one rendered viewpoint. Use list_viewpoints for ids. Returns all viewpoints with the current one marked.',
      input: obj({ id: str('Viewpoint id, for example t-gate') }, ['id']), output: obj({ viewpoints: list }, ['viewpoints']),
      run: async ({ id }) => { if (!views().some((v) => v.id === id)) throw new RangeError(`No viewpoint "${id}" here. Use list_viewpoints.`); if (app.view.mode !== 'photo') await app.setView({ mode: 'photo' }); await app.goStation(id); return { viewpoints: views() }; } });
  const ready = Promise.allSettled(tools.map((t) => manager.registerTool({
    name: t.name,
    naturalLanguageProperties: { title: t.title, description: t.description, inputSchema: t.input, outputSchema: t.output, annotations: { effectHint: t.effect, outputTrustHint: 'trusted' } },
    async execute(input) { return t.run(input ?? {}); },
  })));
  ready.then((rs) => rs.forEach((r, i) => r.status === 'rejected' && console.warn(`WebMCP: ${tools[i].name} was not registered`, r.reason)));
  manager.waitForToolsUntil?.(ready);
}
