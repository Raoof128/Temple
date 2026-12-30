export const tabernacle = [
  {
    id: 'tab.ark', structure: 'tabernacle', name: 'Ark of the Covenant', original: 'aron ha-edut', group: 'Sanctuary',
    aliases: ['ark of the testimony', 'mercy seat', 'kapporet', 'cherubim'], materials: 'Acacia overlaid with pure gold; mercy seat of solid gold',
    summary: 'The gold covered chest that held the covenant, closed by the mercy seat with its two cherubim.',
    evidence: 'inferred', refs: ['EXO 25:10-22', 'EXO 37:1-9', 'NUM 4:5-6'],
    dims: [
      { label: 'Length', cubits: 2.5, basis: 'stated', ref: 'EXO 25:10', measure: { part: 'chest', axis: 'x' } },
      { label: 'Width', cubits: 1.5, basis: 'stated', ref: 'EXO 25:10', measure: { part: 'chest', axis: 'z', tol: 0.03 } },
      { label: 'Height', cubits: 1.5, basis: 'stated', ref: 'EXO 25:10', measure: { part: 'chest', axis: 'y' } },
    ],
    counts: [{ label: 'Rings', n: 4, basis: 'stated', ref: 'EXO 25:12', part: 'ring' }, { label: 'Cherubim', n: 2, basis: 'stated', ref: 'EXO 25:18', part: 'cherub' }],
    disputes: [{ question: 'Which way did the ark face?', chosen: 'Long side north to south, poles running east to west.', others: ['Long side east to west, poles on the long sides (cf. Josephus, Ant. 3.136).'], why: 'b. Menahot 98a-b argues it from 1 Kings 8:8, where the pole ends are seen from the holy place.' }],
    sources: ['talmud-menahot'],
  },
];
