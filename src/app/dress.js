// Swaps measured parts for their sculpted counterparts from public/assets, and scans in for flat materials.
// The measured part stays in the scene, hidden, so sizes and picking still come from it.
import * as T from 'three';
import { findComponent } from '../core/measure.js';

// Brings the ground to the colour it has in the rendered views: the page's tone curve makes dry earth too orange.
const LAND = { tabernacle: new T.Color(1.4, 1.62, 2.1), temple: new T.Color(1.5, 1.85, 2.8) };

export function createDresser({ mats, cut, base, anisotropy, setting }) {
  const json = async (u) => { try { const r = await fetch(base + u); return r.ok ? await r.json() : null; } catch { return null; } };
  let index, loader; const files = new Map(), texLoader = new T.TextureLoader();

  const phone = globalThis.matchMedia?.('(max-width: 760px), (pointer: coarse)').matches, cap = phone ? 512 : 1024;
  const shrink = (tex) => { // scans arrive at up to 4K; that is more than a walkable model needs and more than a phone can hold
    const { width: w, height: h } = tex.image, k = cap / Math.max(w, h); if (k >= 1) return tex;
    const c = document.createElement('canvas'); c.width = w * k; c.height = h * k; c.getContext('2d').drawImage(tex.image, 0, 0, c.width, c.height); tex.image = c; return tex;
  };
  let lists; const done = new Set();
  async function scans(used) {
    const tiles = lists ??= (await json('assets/tex/tiles.json')) ?? {}, woven = done.size ? {} : (await json('assets/tex/woven_tiles.json')) ?? {};
    for (const [k, t] of Object.entries(woven)) tiles[k] = { metalness: 0, ...tiles[k], baseColor: [1, 1, 1], tile: [t.u, t.v], maps: Object.fromEntries(['diff', 'nor', 'rough'].map((m) => [m, `woven_${k}_${m}.webp`])) };
    await Promise.all(Object.entries(tiles).map(async ([name, t]) => {
      const m = mats[name]; if (!m || !t?.maps || !used.has(m) || done.has(name)) return; done.add(name); const got = {};
      await Promise.all(Object.entries(t.maps ?? {}).map(async ([k, f]) => {
        const tex = await texLoader.loadAsync(`${base}assets/tex/${f}`).catch(() => null); if (!tex) return; shrink(tex);
        tex.wrapS = tex.wrapT = T.RepeatWrapping; tex.repeat.set(1 / t.tile[0], 1 / t.tile[1]); tex.anisotropy = anisotropy; if (k === 'diff') tex.colorSpace = T.SRGBColorSpace; got[k] = tex;
      }));
      // colour maps are normalised, so the base colour always multiplies them
      for (const q of [m, cut.get(m)]) {
        if (!q) continue; q.bumpMap = null; q.map = got.diff ?? null; q.normalMap = got.nor ?? null; q.roughnessMap = got.rough ?? null;
        q.color.setRGB(...t.baseColor); if (t.metalness != null) q.metalness = t.metalness; q.roughness = got.rough ? 1 : t.roughness ?? q.roughness; q.needsUpdate = true;
      }
    }));
  }

  return {
    async dress(root, structure, state) {
      const used = new Set([mats.sand]); root.traverse((o) => { if (o.isMesh) used.add(o.material); }); await scans(used); index ??= (await json('assets/index.json')) ?? [];
      const mine = index.filter((a) => a.structure === structure && !(a.boards && a.boards !== state.boards) && !(a.porch && a.porch !== state.porch)); if (!mine.length) return 1;
      if (!loader) { const { GLTFLoader } = await import('three/addons/loaders/GLTFLoader.js'); loader = new GLTFLoader(); }
      root.updateMatrixWorld(true); let n = 0;
      await Promise.all(mine.map(async (a) => {
        if (!files.has(a.file)) files.set(a.file, loader.loadAsync(`${base}assets/${a.file}`));
        const g = (await files.get(a.file).catch((e) => { console.warn(a.file, e); return null; }))?.scene.clone(true); if (!g) return;
        if (a.setting) { // the land around: it stands in for the plain ground and hills
          g.traverse((o) => { if (!o.isMesh) return; const m = o.material, d = mats[m.userData.detail]; m.fog = false; if (/_(near|far)$/.test(m.name) && !m.userData.toned) { m.userData.toned = true; m.color.multiply(LAND[structure]); } if (d?.normalMap && !m.normalMap) { m.normalMap = d.normalMap; m.normalScale.copy(d.normalScale); m.needsUpdate = true; } o.receiveShadow = true; });
          setting?.(g, structure); n++; return;
        }
        g.updateMatrixWorld(true); const layers = new Map(), put = new Set(), picked = [];
        root.traverse((o) => { if (o.isMesh && o.userData.part) { let c = o; while (!c.userData.component) c = c.parent; layers.set(`${c.userData.component}|${o.userData.part}`, o); } });
        g.traverse((o) => { if (!o.isMesh) return; let q = o; while (q && !q.userData.component) q = q.parent; if (q) picked.push([o, q.userData.component, q.userData.part ?? o.userData.part]); });
        for (const [o, id, part] of picked) { // a part that brings its own relief keeps it: the page's plain material would wipe the carving away
          const comp = findComponent(root, id), old = layers.get(`${id}|${part}`); if (!comp) continue;
          const m = new T.Mesh(o.geometry, o.material), lib = o.material.userData.own || o.material.normalMap ? null : mats[o.material.name.split('.')[0]]; if (lib) m.material = lib;
          else if (o.material.emissiveIntensity > 1 && !o.material.emissiveMap) { o.material.emissive.setRGB(1, 0.16, 0.02); o.material.emissiveIntensity = 0.02; if (!o.material.map) o.material.color.setRGB(0.035, 0.022, 0.015); } // glow painted by a Blender-only shader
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
