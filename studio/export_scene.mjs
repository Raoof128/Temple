// Writes the parametric model as raw buffers for Blender: one record per mesh, instances kept as matrices.
//   node studio/export_scene.mjs tabernacle|temple <outDir>
import fs from 'node:fs';
import path from 'node:path';
import { createMaterials } from '../src/model/materials.js';
import { buildTabernacle } from '../src/model/tabernacle.js';
import { buildTemple } from '../src/model/temple.js';
import { Matrix4 } from 'three';

const [structure = 'tabernacle', out = 'studio/work'] = process.argv.slice(2);
const mats = createMaterials(), root = (structure === 'tabernacle' ? buildTabernacle(mats) : buildTemple(mats)).root;
root.updateMatrixWorld(true);
fs.mkdirSync(out, { recursive: true });
const chunks = []; let at = 0;
const put = (a) => { const b = Buffer.from(a.buffer, a.byteOffset, a.byteLength), o = at; chunks.push(b); at += b.length; const pad = (4 - (at % 4)) % 4; if (pad) { chunks.push(Buffer.alloc(pad)); at += pad; } return [o, a.length]; };
const geos = new Map(), records = [];
root.traverse((o) => {
  if (!o.isMesh) return;
  let g = o.geometry;
  if (!geos.has(g)) {
    const idx = g.index ? Uint32Array.from(g.index.array) : Uint32Array.from({ length: g.attributes.position.count }, (_, i) => i);
    geos.set(g, { id: geos.size, position: put(Float32Array.from(g.attributes.position.array)), normal: put(Float32Array.from(g.attributes.normal.array)), uv: g.attributes.uv ? put(Float32Array.from(g.attributes.uv.array)) : null, index: put(idx) });
  }
  let c = o; while (!c.userData.component) c = c.parent;
  const m = [], im = new Matrix4();
  for (let i = 0; i < (o.isInstancedMesh ? o.count : 1); i++) { const w = o.matrixWorld.clone(); if (o.isInstancedMesh) { o.getMatrixAt(i, im); w.multiply(im); } m.push(...w.elements); }
  const mat = Array.isArray(o.material) ? o.material[0] : o.material;
  records.push({ component: c.userData.component, part: o.userData.part, layer: o.userData.layer ?? 0, material: mat.name, geometry: geos.get(g).id, matrices: put(Float32Array.from(m)) });
});
fs.writeFileSync(path.join(out, `${structure}.bin`), Buffer.concat(chunks));
fs.writeFileSync(path.join(out, `${structure}.json`), JSON.stringify({ structure, geometries: [...geos.values()], records }));
console.log(structure, geos.size, 'geometries', records.length, 'records', (at / 1e6).toFixed(1), 'MB');
