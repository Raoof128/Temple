// Shared contract for registry entries. Geometry lives in src/model; facts live in src/data.
// The two never import each other: tests bind them by component id and part name.
//
// Component entry:
// {
//   id: 'tab.ark',                 matches kit.comp(id) in src/model
//   structure: 'tabernacle'|'temple',
//   name, group,                   group is one of GROUPS
//   original: 'aron ha-edut',      transliterated Hebrew term, optional
//   aliases: ['ark of the covenant'],
//   materials: 'acacia overlaid with pure gold',
//   summary: 'One or two plain sentences.',
//   evidence: 'stated'|'inferred'|'conjecture',   for the component's overall FORM as modelled
//   refs: ['EXO 25:10-22', ...],   must resolve in data/scripture.json
//   dims: [{ label, cubits, basis, ref, measure: { part, axis, each, tol }, note }],
//   counts: [{ label, n, basis, ref, part }],      part: string or array; '@unit' counts repeated units
//   disputes: [{ question, chosen, others: [..], why }],
//   sources: ['josephus-ant-3', ...]               ids in src/data/sources.js
// }
// basis: 'stated' (a verse gives the number; ref required), 'inferred' (follows from verses, geometry or an
// ancient source; note required), 'conjecture' (artistic or comparative choice; note required).
// measure.axis: 'x'|'y'|'z' extent in the component's own frame, 'area' sheet area, 'girth' circumference at
// height fraction measure.at (0..1). measure.each measures only the first mesh or instance of the part.
// measure.part may be an array: the union is measured. tol is relative, default 0.005.
export const EVIDENCE = {
  stated: { label: 'Stated', mark: '●', hint: 'A verse gives this.' },
  inferred: { label: 'Inferred', mark: '▲', hint: 'Follows from verses, geometry or an ancient source.' },
  conjecture: { label: 'Conjecture', mark: '◇', hint: 'A reasoned guess. The text is silent.' },
};
export const GROUPS = ['Sanctuary', 'Structure', 'Coverings', 'Furniture', 'Court', 'People and camp'];
export const BOOKS = { EXO: 'Exodus', LEV: 'Leviticus', NUM: 'Numbers', '1KI': '1 Kings', '2KI': '2 Kings', '1CH': '1 Chronicles', '2CH': '2 Chronicles', JER: 'Jeremiah', EZK: 'Ezekiel', PRO: 'Proverbs', HEB: 'Hebrews' };
export const CUBITS = {
  common: { label: 'Common cubit, 44.5 cm', m: 0.445 },
  royal: { label: 'Royal (long) cubit, 52.5 cm', m: 0.525 },
};

/** 'EXO 25:10-22' -> [{ref:'EXO 25:10', label:'Exodus 25:10', text}] */
export function resolveRef(scripture, ref) {
  const m = /^(\w+) (\d+):(\d+)(?:-(\d+))?$/.exec(ref);
  if (!m) throw new Error(`bad ref: ${ref}`);
  const [, b, c, v0, v1] = m, out = [];
  for (let v = +v0; v <= +(v1 ?? v0); v++) {
    const text = scripture[b]?.[c]?.[v];
    if (!text) throw new Error(`verse not in data/scripture.json: ${b} ${c}:${v}`);
    out.push({ ref: `${b} ${c}:${v}`, label: `${BOOKS[b]} ${c}:${v}`, text });
  }
  return out;
}
export const refLabel = (ref) => ref.replace(/^(\w+)/, (b) => BOOKS[b] ?? b);
