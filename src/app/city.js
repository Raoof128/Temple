// The city south of the court: streets, houses and stalls from studio/build_city.py. A reconstruction; the text gives no plan of it.
import * as T from 'three';

const BODY = { // how each material turns its pictures into colour and relief; `tint` is the painted colour, `coat` how much plaster hides the stone
  wall: `vec2 a = vPlace / 5.2, b = vPlace / 6.7; vec3 st = texture2D(map, a).rgb, pl = texture2D(plaster, b).rgb, ns = texture2D(normalMap, a).xyz, np = texture2D(plasterN, b).xyz;
    float big = texture2D(plaster, vPlace / 31.).g * 3. - 1.1, h = ns.z; k = smoothstep(-.10, .10, vTint.a * 1.5 - .42 + (big - .3) * .5 - h * .42);
    float edge = k * (1. - k) * 4.; tone = mix(st, pl, k) * 2.38 * (1. - .22 * edge); ns.xy = ns.xy * 2. - 1.; ns.z = sqrt(max(0., 1. - dot(ns.xy, ns.xy))); np = np * 2. - 1.; relief = normalize(mix(ns * vec3(1.25, 1.25, 1.), np, k));`,
  ground: `vec2 a = vPlace / 6.1, b = mat2(.8, -.6, .6, .8) * vPlace / 17.3; vec3 c = texture2D(map, a).rgb, d = texture2D(map, b).rgb; tone = mix(c, d, .45) * 2.38; relief = normalize(texture2D(normalMap, a).xyz * 2. - 1. + vec3((texture2D(normalMap, b).xy * 2. - 1.) * .8, 0.));`,
  wood: `float g = sin(vPlace.y * 3. + sin(vPlace.x * 41.) * 2.) * .5 + .5, f = fract(sin(dot(floor(vPlace * vec2(60., 1.5)), vec2(12.9898, 78.233))) * 43758.5); tone = vec3(.72 + .32 * f + .14 * g); rough = .85;`,
  cloth: `vec2 w = vPlace * 26.; float near = clamp(1.4 - length(fwidth(w)) * 1.2, 0., 1.); tone = vec3(1. - near * .22 * (.5 + .5 * sin(w.x * 6.283) * sin(w.y * 6.283)));  rough = 1.;`,
  clay: `float n = texture2D(plaster, vPlace / 2.3).g * 2.4; tone = vec3(mix(.72, 1.12, clamp(n, 0., 1.))); rough = .8;`,
  leaf: `if (abs(vPlace.y) > .16 && fract(vPlace.x * 13. + abs(vPlace.y) * 1.7) > .66) discard; tone = vec3(.75 + .5 * fract(vPlace.x * 6.5)); rough = .7;`,
};

/** Light shared by the streets and the people in them: the nearest oil lamps, and softer sky light than on the open hill. */
export const LAMPLIGHT = `uniform vec4 lamps[8]; uniform vec3 calm; vec3 lampGlow(vec3 at, vec3 n) { vec3 s = vec3(0.); for (int i = 0; i < 8; i++) { vec3 d = lamps[i].xyz - at; float r = dot(d, d); s += vec3(1., .46, .16) * lamps[i].w * max(dot(n, d) / sqrt(r + .01) * .8 + .2, 0.) / (r + 1.5); } return s; }\n`;
export const SOFTEN = `#include <lights_fragment_end>
  { vec3 w = vec3(.2126, .7152, .0722); float l = dot(reflectedLight.indirectDiffuse, w); reflectedLight.indirectDiffuse = mix(reflectedLight.indirectDiffuse, diffuseColor.rgb * l / max(dot(diffuseColor.rgb, w), .001), calm.x) * calm.y; reflectedLight.indirectSpecular *= calm.z; }`;
export const CALM = { day: [0.1, 1, 0.7], dusk: [0.62, 1.25, 0.4], night: [0.35, 2.1, 0.6] };

/** House or tent outlines by square, for walking round them: is one within `r` cubits of a place? */
export function outlines(blocks, cell = 12) {
  const none = [], grid = new Map(); for (const c of blocks) { const x = c.map((v) => v[0]), z = c.map((v) => v[1]); for (let i = Math.floor((Math.min(...x) - 1) / cell); i <= (Math.max(...x) + 1) / cell; i++) for (let k = Math.floor((Math.min(...z) - 1) / cell); k <= (Math.max(...z) + 1) / cell; k++) { const key = `${i},${k}`; if (!grid.has(key)) grid.set(key, []); grid.get(key).push(c); } }
  return (x, z, r) => (grid.get(`${Math.floor(x / cell)},${Math.floor(z / cell)}`) ?? none).some((c) => {
    let inside = true; const n = c.length, turn = Math.sign((c[1][0] - c[0][0]) * (c[2][1] - c[1][1]) - (c[1][1] - c[0][1]) * (c[2][0] - c[1][0]));
    for (let i = 0; i < n && inside; i++) { const [ax, az] = c[i], [bx, bz] = c[(i + 1) % n], L = Math.hypot(bx - ax, bz - az); if ((turn * ((bx - ax) * (z - az) - (bz - az) * (x - ax))) / L < -r) inside = false; }
    return inside;
  });
}

/** Height of the ground at a place, between its measured points, or null outside them. */
export function heights(g, high, x, z) {
  const a = (x - g.x) / g.step, b = (z - g.z) / g.step; if (a < 0 || b < 0 || a > g.nx - 1.001 || b > g.nz - 1.001) return null;
  const i = Math.floor(a), k = Math.floor(b), f = a - i, h = b - k, at = (p, q) => high[p * g.nz + q] * g.scale; return (at(i, k) * (1 - f) + at(i + 1, k) * f) * (1 - h) + (at(i, k + 1) * (1 - f) + at(i + 1, k + 1) * f) * h;
}

export function createCity({ base, anisotropy }) {
  const group = new T.Group(); group.name = 'city'; group.visible = false;
  const glow = { value: 0 }, light = { lamps: { value: Array.from({ length: 8 }, () => new T.Vector4()) }, calm: { value: new T.Vector3(...CALM.day) } }; let fires = null, lit = 0; let info = null, high = null, covers = null, started = null;
  let near = null;

  const picture = async (n, colour) => { const t = await new T.TextureLoader().loadAsync(`${base}assets/city/${n}.webp`); t.wrapS = t.wrapT = T.RepeatWrapping; t.anisotropy = anisotropy; if (colour) t.colorSpace = T.SRGBColorSpace; return t; };
  function material(name, pics) {
    const m = new T.MeshStandardMaterial({ name: `city_${name}`, roughness: 0.95, metalness: 0, map: name === 'ground' ? pics.street_diff : name === 'wall' ? pics.wall_diff : null, normalMap: name === 'ground' ? pics.street_nor : name === 'wall' ? pics.wall_nor : null, side: name === 'cloth' || name === 'leaf' ? T.DoubleSide : T.FrontSide });
    m.shadowSide = T.DoubleSide;
    m.onBeforeCompile = (s) => {
      Object.assign(s.uniforms, { plaster: { value: pics.plaster_diff }, plasterN: { value: pics.plaster_nor }, glow, ...light });
      s.vertexShader = `attribute vec4 tint; varying vec4 vTint; varying vec2 vPlace; varying vec3 vSpot;\n${s.vertexShader}`.replace('#include <begin_vertex>', '#include <begin_vertex>\nvTint = vec4(tint.rgb * tint.rgb, tint.a); vPlace = uv; vSpot = position;');
      s.fragmentShader = `uniform sampler2D plaster, plasterN; uniform float glow; varying vec4 vTint; varying vec2 vPlace; varying vec3 vSpot; ${LAMPLIGHT} vec3 relief; float rough;\n${s.fragmentShader}`
        .replace('#include <map_fragment>', `vec3 tone = vec3(1.); float k = 0.; relief = vec3(0., 0., 1.); rough = .95; { ${BODY[name]} } diffuseColor.rgb = vTint.rgb * tone;`)
        .replace('#include <roughnessmap_fragment>', 'float roughnessFactor = rough;')
        .replace('#include <normal_fragment_maps>', name === 'wall' || name === 'ground' ? 'normal = normalize(tbn * relief);' : '')
        .replace('#include <emissivemap_fragment>', `totalEmissiveRadiance += diffuseColor.rgb * lampGlow(vSpot, inverseTransformDirection(normal, viewMatrix)); ${name === 'wood' ? 'if (max(vTint.r, vTint.g) < .02) { float lit = step(.45, fract(sin(dot(floor(vSpot.xz / 7.), vec2(41.3, 289.1))) * 9631.7)); totalEmissiveRadiance += glow * lit * vec3(1., .42, .11); }' : ''}`).replace('#include <lights_fragment_end>', SOFTEN);
    };
    m.customProgramCacheKey = () => `city-${name}`; return m;
  }

  async function load() {
    const [j, b, ...p] = await Promise.all([fetch(`${base}assets/city/city.json`).then((r) => (r.ok ? r.json() : null)), fetch(`${base}assets/city/city.bin`).then((r) => (r.ok ? r.arrayBuffer() : null)), ...['wall_diff', 'plaster_diff', 'street_diff', 'wall_nor', 'plaster_nor', 'street_nor'].map((n) => picture(n, n.endsWith('diff')))]);
    if (!j || !b) return null;
    const pics = Object.fromEntries(['wall_diff', 'plaster_diff', 'street_diff', 'wall_nor', 'plaster_nor', 'street_nor'].map((n, i) => [n, p[i]])), mats = {};
    for (const q of j.parts) {
      const g = new T.BufferGeometry(), n = q.points; mats[q.material] ??= material(q.material, pics);
      g.setAttribute('position', new T.BufferAttribute(new Float32Array(b, q.position, n * 3), 3)); g.setAttribute('uv', new T.BufferAttribute(new Float32Array(b, q.uv, n * 2), 2));
      g.setAttribute('normal', new T.InterleavedBufferAttribute(new T.InterleavedBuffer(new Int8Array(b, q.normal, n * 4), 4), 3, 0, true)); g.setAttribute('tint', new T.BufferAttribute(new Uint8Array(b, q.colour, n * 4), 4, true));
      g.setIndex(new T.BufferAttribute(new (q.wide ? Uint32Array : Uint16Array)(b, q.index, q.triangles * 3), 1)); g.computeBoundingSphere();
      const m = new T.Mesh(g, mats[q.material]); m.receiveShadow = true; m.castShadow = q.material !== 'ground'; m.matrixAutoUpdate = false; group.add(m);
    }
    const flame = new T.SphereGeometry(0.06, 8, 6).scale(1, 1.9, 1); fires = new T.InstancedMesh(flame, new T.MeshBasicMaterial({ color: new T.Color(2.6, 1.15, 0.28), fog: false }), j.lamps.length); const at = new T.Matrix4(); j.lamps.forEach((p, i) => fires.setMatrixAt(i, at.makeTranslation(...p))); fires.visible = lit > 0; group.add(fires);
    high = new Int16Array(b, j.ground.at, j.ground.nx * j.ground.nz); covers = new Uint8Array(b, j.ground.cover, j.ground.nx * j.ground.nz); info = j;
    near = outlines(j.blocks);
    return j;
  }

  const api = {
    group, light,
    setTime(time) { glow.value = { day: 0, dusk: 0.5, night: 1.5 }[time]; lit = { day: 0, dusk: 7, night: 17 }[time]; light.calm.value.set(...CALM[time]); if (fires) fires.visible = lit > 0; },
    /** The eight lamps nearest to the visitor light the street; each fades out before it leaves the list. */
    step(eye, now, still) {
      const L = light.lamps.value; if (!info || !lit) { if (L[0].w) L.forEach((v) => (v.w = 0)); return; }
      const near8 = info.lamps.map((p, i) => [Math.hypot(p[0] - eye.x, p[1] - eye.y, p[2] - eye.z), i]).sort((a, b) => a[0] - b[0]).slice(0, 9), edge = near8[8]?.[0] ?? 60;
      for (let i = 0; i < 8; i++) { const [d, k] = near8[i] ?? [1e3, 0], p = info.lamps[k]; L[i].set(...p, lit * Math.min(1, Math.max(0, (edge - d) / (edge * 0.25))) * (still ? 1 : 0.9 + 0.1 * Math.sin(now * 0.013 + k * 2.1) * Math.sin(now * 0.0071 + k))); }
    },
    /** How far the streets' own ground covers a place, 0 to 1: the land below must stay under it. */
    cover(x, z) { const g = info.ground, i = Math.round((x - g.x) / g.step), k = Math.round((z - g.z) / g.step); return i < 0 || k < 0 || i >= g.nx || k >= g.nz ? 0 : covers[i * g.nz + k] / 255; },
    /** Does the built-up ground cover this place? Used to clear the open country's trees and rocks. */
    holds(x, z) { return api.cover(x, z) > 0.12; },
    load: () => (started ??= load().catch((e) => { console.warn('city', e); return null; })),
    get info() { return info; },
    /** Height of the street at a place, or null outside the measured ground. */
    height: (x, z) => (high ? heights(info.ground, high, x, z) : null),
    /** Is there a house or a stall within `r` cubits? */
    blocked: (x, z, r = 0.5) => !!near?.(x, z, r),
    get ready() { return !!info; },
  };
  return api;
}
