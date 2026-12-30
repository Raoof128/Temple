import { sourcesTabernacle } from './sources-tabernacle.js';
import { sourcesTemple } from './sources-temple.js';
// read: 'full' | 'part' (the passages named were read) | 'summary' (known only through a search summary or index)
export const sources = {
  web: { cite: 'World English Bible (2020 stable text) eBible.org, viewed 30 December 2026.', url: 'https://ebible.org/web/', read: 'part', note: 'Public domain. Text of every cited verse.' },
  ...sourcesTabernacle,
  ...sourcesTemple,
};
