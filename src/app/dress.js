// Swaps measured parts for their sculpted counterparts from public/assets, and scans in for flat materials.
// The measured part stays in the scene, hidden, so sizes and picking still come from it.
import * as T from 'three';
import { findComponent } from '../core/measure.js';

export function createDresser({ mats, cut, base, anisotropy }) {
  const json = async (u) => { try { const r = await fetch(base + u); return r.ok ? await r.json() : null; } catch { return null; } };
  let index, loader; const files = new Map(), texLoader = new T.TextureLoader();

  async function scans() {
    const tiles = (await json('assets/tex/tiles.json')) ?? {}, woven = (await json('assets/tex/woven_tiles.json')) ?? {};
    for (const [k, t] of Object.entries(woven)) tiles[k] = { metalness: 0, ...tiles[k], baseColor: [1, 1, 1], tile: [t.u, t.v], maps: Object.fromEntries(['diff', 'nor', 'rough'].map((m) => [m, `woven_${k}_${m}.webp`])) };
    await Promise.all(Object.entries(tiles).map(async ([name, t]) => {
      const m = mats[name]; if (!m || !t.maps) return; const got = {};
      await Promise.all(Object.entries(t.maps ?? {}).map(async ([k, f]) => {
        const tex = await texLoader.loadAsync(`${base}assets/tex/${f}`).catch(() => null); if (!tex) return;
        tex.wrapS = tex.wrapT = T.RepeatWrapping; tex.repeat.set(1 / t.tile[0], 1 / t.tile[1]); tex.anisotropy = anisotropy; if (k === 'diff') tex.colorSpace = T.SRGBColorSpace; got[k] = tex;
      }));
      for (const q of [m, cut.get(m)]) {
        if (!q) continue; q.bumpMap = null; q.map = got.diff ?? null; q.normalMap = got.nor ?? null; q.roughnessMap = got.rough ?? null;
        q.color.setRGB(...t.baseColor); // colour maps are normalised, so the base colour always multiplies them if (t.metalness != null) q.metalness = t.metalness; q.roughness = got.rough ? 1 : t.roughness ?? q.roughness; q.needsUpdate = true;
      }
    }));
  }
  let scanned;

  return {
    async dress(root, structure, state) {
      await (scanned ??= scans()); index ??= (await json('assets/index.json')) ?? [];
      const mine = index.filter((a) => a.structure === structure && !(a.boards && a.boards !== state.boards) && !(a.porch && a.porch !== state.porch)); if (!mine.length) return 1;
      if (!loader) { const { GLTFLoader } = await import('three/addons/loaders/GLTFLoader.js'); loader = new GLTFLoader(); }
      root.updateMatrixWorld(true); let n = 0;
      await Promise.all(mine.map(async (a) => {
        if (!files.has(a.file)) files.set(a.file, loader.loadAsync(`${base}assets/${a.file}`));
        const g = (await files.get(a.file).catch((e) => { console.warn(a.file, e); return null; }))?.scene.clone(true); if (!g) return;
        g.updateMatrixWorld(true); const layers = new Map(), put = new Set(), picked = [];
        root.traverse((o) => { if (o.isMesh && o.userData.part) { let c = o; while (!c.userData.component) c = c.parent; layers.set(`${c.userData.component}|${o.userData.part}`, o); } });
        g.traverse((o) => { if (!o.isMesh) return; let q = o; while (q && !q.userData.component) q = q.parent; if (q) picked.push([o, q.userData.component, q.userData.part ?? o.userData.part]); });
        for (const [o, id, part] of picked) {
          const comp = findComponent(root, id), old = layers.get(`${id}|${part}`); if (!comp) continue;
          const m = new T.Mesh(o.geometry, o.material), lib = o.material.userData.own ? null : mats[o.material.name.split('.')[0]]; if (lib) m.material = lib;
          m.matrixAutoUpdate = false; m.matrix.copy(comp.matrixWorld).invert().multiply(o.matrixWorld); m.matrix.decompose(m.position, m.quaternion, m.scale);
          m.userData = { part, layer: old?.userData.layer ?? 0, dressed: true }; m.castShadow = m.receiveShadow = m.material !== mats.flame; comp.add(m); put.add(`${id}|${part}`); n++;
          if (!lib && !cut.has(m.material)) cut.set(m.material, m.material);
        }
        const gone = new Set(a.replaces.map((r) => r.join('|')));
        root.traverse((o) => { if (!o.isMesh || o.userData.dressed || !o.userData.part) return; let c = o; while (!c.userData.component) c = c.parent; const k = `${c.userData.component}|${o.userData.part}`; if (gone.has(k) && put.has(k)) o.userData.replaced = true; });
      }));
      return n + 1;
    },
  };
}
