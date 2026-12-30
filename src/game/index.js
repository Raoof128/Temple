// The two chapters and the facts the jobs read from the registry.
import tabernacle from './story-tabernacle.js';
import temple from './story-temple.js';
import { byId } from '../data/index.js';

export const chapters = [tabernacle, temple];
const dimOf = (r) => byId.get(r.of)?.dims.find((d) => d.label === r.dim);
export const facts = {
  dim: dimOf,
  answer: (r) => dimOf(r).cubits,
  name: (id) => { const n = byId.get(id)?.name; return n ? `${/^(Jachin|Boaz|Solomon|Ten |Two )/.test(n) ? '' : 'the '}${n.replace(/^The /, '').replace(/\b(?!Jachin|Boaz|Solomon|Israel|Temple|Tabernacle)[A-Z]/g, (c) => c.toLowerCase())}` : null; },
};
