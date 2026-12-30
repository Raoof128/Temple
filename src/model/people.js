// Stand-in figures for the people of the game. Sculpted people replace them when their files are present.
import * as T from 'three';
import { Kit } from './kit.js';
import { robedFigure } from './figures.js';

const CLOTH = { 'ppl.porter': 'earth', 'ppl.ithamar': 'linen', 'ppl.mirror': 'blue', 'ppl.oholiab': 'purple', 'ppl.bezalel': 'ramSkin', 'ppl.huram': 'bronzeDark', 'ppl.trumpeter': 'linen', 'ppl.solomon': 'purple', 'ppl.lamps': 'linen' };
export const HEAD = 3.42; // height of the eyes above the feet, in cubits

export function buildPeople(mats, cast, stations) {
  const group = new T.Group(); group.name = 'people'; const kit = new Kit(mats, group);
  for (const p of cast) {
    const s = stations.find((q) => q.id === p.station), [x, y, z] = p.at;
    kit.comp(p.id, { x, y, z, ry: s ? Math.atan2(s.position[0] - x, s.position[2] - z) : 0 }).add('person', CLOTH[p.id] ?? 'linen', robedFigure(3.8));
  }
  return group;
}
