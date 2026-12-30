import { tabernacle } from './tabernacle.js';
import { temple } from './temple.js';
export { sources } from './sources.js';
export const components = [...tabernacle, ...temple];
export const byId = new Map(components.map((c) => [c.id, c]));
