// Writes exports/tabernacle.glb and exports/temple.glb in metres, +Y up, +X north, +Z east.
// Usage: node scripts/export_glb.mjs [--cubit common|royal] [--no-expand] [--all] [--out folder]
//   --no-expand  keep repeated parts as EXT_mesh_gpu_instancing (small files, but Blender ignores the copies)
//   --all        include the camp of Israel and the tribal standards
import { mkdirSync, writeFileSync } from 'node:fs';
import { join, resolve } from 'node:path';
import { parseArgs } from 'node:util';
import * as T from 'three';
import { GLTFExporter } from 'three/addons/exporters/GLTFExporter.js';
import { mergeGeometries, mergeVertices } from 'three/addons/utils/BufferGeometryUtils.js';
import { createMaterials } from '../src/model/materials.js';
import { buildTabernacle } from '../src/model/tabernacle.js';
import { buildTemple } from '../src/model/temple.js';
import { CUBITS } from '../src/core/schema.js';
import { byId } from '../src/data/index.js';

const CLUTTER = ['tab.camp', 'tab.standards'];

// GLTFExporter assembles its buffers with the browser's FileReader; Node has Blob but not this.
globalThis.FileReader ??= class {
  readAsArrayBuffer(blob) { blob.arrayBuffer().then((r) => { this.result = r; this.onloadend?.(); }); }
};

/** Copy of a finished structure, sizes baked to metres so no node carries a scale. */
function toMetres(root, name, { m, cubit, expand, all }) {
  const scene = new T.Scene(), cache = new Map(), im = new T.Matrix4();
  scene.name = name;
  scene.userData = { structure: name, cubit, metresPerCubit: m, axes: '+X north, +Y up, +Z east' };

  const geometry = (o) => {
    const key = `${o.geometry.uuid}|${o.isInstancedMesh && expand ? o.instanceMatrix.array.join() : ''}`;
    if (!cache.has(key)) {
      let g = mergeVertices(o.geometry.clone(), 1e-5);
      if (o.isInstancedMesh && expand) g = mergeGeometries(Array.from({ length: o.count }, (_, k) => { o.getMatrixAt(k, im); return g.clone().applyMatrix4(im); }));
      cache.set(key, g.scale(m, m, m));
    }
    return cache.get(key);
  };
  const place = (from, to) => { to.name = from.name; to.position.copy(from.position).multiplyScalar(m); to.quaternion.copy(from.quaternion); return to; };

  const copy = (o, parentId) => {
    if (o.isMesh) {
      const mat = o.material, out = !expand && o.isInstancedMesh ? new T.InstancedMesh(geometry(o), mat, o.count) : new T.Mesh(geometry(o), mat);
      if (out.isInstancedMesh) for (let k = 0; k < o.count; k++) { o.getMatrixAt(k, im); im.elements[12] *= m; im.elements[13] *= m; im.elements[14] *= m; out.setMatrixAt(k, im); }
      out.userData = { part: o.userData.part, copies: o.isInstancedMesh ? o.count : 1 };
      return place(o, out);
    }
    const id = o.userData.component, g = place(o, new T.Group());
    if (o.userData.unit) g.userData = { unitOf: parentId };
    else if (id) { const e = byId.get(id); g.userData = { id, name: e?.name ?? id, evidence: e?.evidence ?? 'unknown', refs: e?.refs ?? [], cubit }; }
    for (const c of o.children) if (all || !CLUTTER.includes(c.userData.component)) g.add(copy(c, id));
    return g;
  };
  for (const c of root.children) if (all || !CLUTTER.includes(c.userData.component)) scene.add(copy(c));
  return scene;
}

const { values: o } = parseArgs({ allowNegative: true, options: { cubit: { type: 'string', default: 'common' }, expand: { type: 'boolean', default: true }, all: { type: 'boolean', default: false }, out: { type: 'string', default: 'exports' } } });
if (!Object.hasOwn(CUBITS, o.cubit)) { console.error(`--cubit must be one of: ${Object.keys(CUBITS).join(', ')}`); process.exit(2); }

const out = resolve(import.meta.dirname, '..', o.out), mats = createMaterials();
mkdirSync(out, { recursive: true });
for (const [name, build] of [['tabernacle', buildTabernacle], ['temple', buildTemple]]) {
  const scene = toMetres(build(mats).root, name, { ...o, m: CUBITS[o.cubit].m });
  const glb = Buffer.from(await new GLTFExporter().parseAsync(scene, { binary: true, onlyVisible: false }));
  writeFileSync(join(out, `${name}.glb`), glb);
  console.log(`${join(out, `${name}.glb`)}  ${(glb.length / 1e6).toFixed(1)} MB, ${scene.children.length} components, ${o.cubit} cubit ${CUBITS[o.cubit].m} m`);
}
