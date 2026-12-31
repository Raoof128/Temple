// People walking in the streets of the city and between the tents of the camp. Each figure's walk is stored as positions in a texture (studio/build_crowd.py), so the graphics card moves them
// and one draw call shows many, each at a moment of their own. All of them are invented and unnamed. The animals (studio/build_beasts.py) work the same way.
import * as T from 'three';
import { LAMPLIGHT, SOFTEN } from './city.js';

const FAR = [17, 48]; // cubits from the eye where the lighter copies take over
const WOOL = [[0.60, 0.52, 0.40], [0.50, 0.42, 0.31], [0.66, 0.60, 0.50], [0.36, 0.27, 0.18], [0.24, 0.17, 0.115], [0.40, 0.29, 0.15], [0.29, 0.115, 0.07], [0.115, 0.125, 0.165], [0.56, 0.48, 0.36]]; // undyed wool and linen, and the cheaper dyes: madder, ochre, weak indigo
const PALE = [[0.68, 0.63, 0.54], [0.60, 0.53, 0.42], [0.46, 0.36, 0.25], [0.30, 0.12, 0.075], [0.125, 0.135, 0.18], [0.27, 0.19, 0.13]];
const SASH = [[0.24, 0.07, 0.045], [0.07, 0.085, 0.15], [0.17, 0.10, 0.06], [0.42, 0.28, 0.10], [0.52, 0.45, 0.33]];

const DECODE = `uniform highp isampler2D walk; uniform int points; uniform float frames, unit, lift; attribute float phase;
  vec3 unfold(int n) { n += 32768; vec2 e = vec2(float(n / 256), float(n % 256)) / 255. * 2. - 1.; vec3 v = vec3(e, 1. - abs(e.x) - abs(e.y)); if (v.z < 0.) v.xy = (1. - abs(v.yx)) * vec2(v.x < 0. ? -1. : 1., v.y < 0. ? -1. : 1.); return normalize(v); }
  ivec4 stored(int f) { int i = f * points + gl_VertexID; return texelFetch(walk, ivec2(i % 2048, i / 2048), 0); }
  void step_(out vec3 p, out vec3 n) { float t = fract(phase) * frames; int a = int(t) % int(frames), b = (a + 1) % int(frames); ivec4 u = stored(a), v = stored(b); float k = fract(t); p = mix(vec3(u.xyz), vec3(v.xyz), k) * unit; p.y += lift; n = normalize(mix(unfold(u.w), unfold(v.w), k)); }\n`;

function seeded(a) { return () => { a = (a + 0x6d2b79f5) | 0; let t = Math.imul(a ^ (a >>> 15), 1 | a); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; }

/** What people carry on their heads, in metres, standing on a ring of cloth: a water jar and a basket of fruit. */
function burdens() {
  const turn = (pts, n = 18) => new T.LatheGeometry(pts.map(([x, y]) => new T.Vector2(x, y)), n), paint = (g, c, rough = 0) => { const n = g.attributes.position.count, a = new Float32Array(n * 3), rnd = seeded(7); for (let i = 0; i < n; i++) { const k = 1 - rough * rnd(); a.set([c[0] * k, c[1] * k, c[2] * k], i * 3); } g.setAttribute('color', new T.BufferAttribute(a, 3)); g.deleteAttribute('uv'); return g; };
  const ring = () => paint(turn([[0.045, 0.005], [0.085, 0], [0.098, 0.018], [0.085, 0.038], [0.045, 0.036]]), [0.46, 0.38, 0.27]), join = (list) => { const g = new T.BufferGeometry(), idx = []; let n = 0; for (const q of list) { for (const i of q.index.array) idx.push(i + n); n += q.attributes.position.count; } for (const k of ['position', 'normal', 'color']) { const a = new Float32Array(n * 3); let at = 0; for (const q of list) { a.set(q.attributes[k].array, at); at += q.attributes[k].array.length; } g.setAttribute(k, new T.BufferAttribute(a, 3)); } g.setIndex(idx); return g; };
  const jar = join([ring(), paint(turn([[0, 0.02], [0.06, 0.02], [0.115, 0.08], [0.148, 0.17], [0.138, 0.25], [0.085, 0.31], [0.052, 0.335], [0.05, 0.37], [0.07, 0.395], [0.06, 0.4], [0.042, 0.37], [0, 0.35]], 22), [0.40, 0.22, 0.13], 0.14)]);
  const heap = []; const rnd = seeded(3); for (let i = 0; i < 26; i++) { const a = i * 2.4, d = 0.027 * Math.sqrt(i), g = new T.IcosahedronGeometry(0.036, 1), k = g.attributes.position.count; g.setIndex([...Array(k).keys()]); g.translate(Math.cos(a) * d, 0.196 - d * d * 1.5, Math.sin(a) * d); heap.push(paint(g, rnd() < 0.6 ? [0.20, 0.075, 0.095] : [0.36, 0.34, 0.12], 0.15)); }
  const basket = join([ring(), paint(turn([[0, 0.025], [0.10, 0.025], [0.165, 0.09], [0.195, 0.165], [0.205, 0.175], [0.19, 0.178], [0.15, 0.10], [0, 0.09]], 24), [0.44, 0.31, 0.16], 0.3), ...heap]);
  // for a donkey, measured from the middle of its back: two baskets of the harvest, or firewood, hung on straps over the cloth
  const strap = (z) => { const g = new T.TorusGeometry(0.236, 0.014, 5, 16, Math.PI).scale(1, 0.95, 2.6); g.translate(0, -0.212, z); return paint(g, [0.20, 0.13, 0.08]); }, straps = () => [strap(-0.12), strap(0.13)], packs = [], wood = []; // both kinds hang on the same two straps
  for (const x of [-0.345, 0.345]) {
    packs.push(paint(turn([[0, -0.44], [0.10, -0.44], [0.135, -0.36], [0.150, -0.20], [0.160, -0.06], [0.170, -0.05], [0.158, -0.045], [0.140, -0.10], [0, -0.09]], 20).scale(0.92, 1, 1.5).translate(x, 0, 0), [0.40, 0.29, 0.16], 0.32));
    for (let i = 0; i < 24; i++) { const a = i * 2.4, d = 0.031 * Math.sqrt(i), g = new T.IcosahedronGeometry(0.038, 1); g.setIndex([...Array(g.attributes.position.count).keys()]); g.translate(x + Math.cos(a) * d * 0.85, -0.052 - d * d * 1.2, Math.sin(a) * d * 1.42); packs.push(paint(g, x < 0 ? (rnd() < 0.7 ? [0.22, 0.05, 0.035] : [0.34, 0.15, 0.05]) : [0.30, 0.33, 0.10], 0.15)); }
    for (let i = 0; i < 17; i++) { const a = i * 2.4, d = 0.036 * Math.sqrt(i), r = 0.017 + rnd() * 0.012, g = new T.CylinderGeometry(r * 0.8, r, 0.78 + rnd() * 0.22, 6).rotateX(Math.PI / 2 + (rnd() - 0.5) * 0.09).rotateY((rnd() - 0.5) * 0.09).translate(x + Math.cos(a) * d, -0.20 + Math.sin(a) * d, (rnd() - 0.5) * 0.12); wood.push(paint(g, rnd() < 0.5 ? [0.20, 0.14, 0.09] : [0.27, 0.20, 0.135], 0.3)); }
  }
  // a halter rope, one metre long along z, that hangs through; it is stretched between the hand and the nose
  const rope = new T.TubeGeometry(new T.CatmullRomCurve3(Array.from({ length: 9 }, (_, i) => new T.Vector3(0, -0.16 * 4 * (i / 8) * (1 - i / 8), i / 8))), 10, 0.0095, 5).toNonIndexed(); rope.setIndex([...Array(rope.attributes.position.count).keys()]);
  return { jar, basket, packs: join([...straps(), ...packs]), wood: join([...straps(), ...wood]), rope: paint(rope, [0.34, 0.26, 0.17], 0.2) };
}

const fetched = new Map(), once = (k, make) => { if (!fetched.has(k)) fetched.set(k, make()); return fetched.get(k); }; // figures, pictures and walks are read once and shared by the city and the camp

/** `city` is the place they walk in: streets, heights and what is in the way (city.js or camp.js). */
export function createCrowd({ base, city, cubit = 0.445 }) {
  const group = new T.Group(); group.name = 'crowd'; const kinds = [], folk = []; let started = null;
  const loads = {}; // jar and basket, one draw call each
  const rnd = seeded(1004), pick = (a) => a[Math.floor(rnd() * a.length)], dye = (a) => { const k = 0.7 + rnd() * 0.3; return pick(a).map((c) => c * k); };

  function material(atlas, uniforms) {
    const m = new T.MeshStandardMaterial({ name: 'crowd', map: atlas, roughness: 0.9, side: T.DoubleSide });
    m.onBeforeCompile = (s) => {
      Object.assign(s.uniforms, uniforms);
      s.vertexShader = `${DECODE}attribute float part, shade; attribute vec3 cSkin, cTunic, cShawl, cSash; varying vec3 vDye, vWorld; varying float vPart, vShade; varying vec2 vAt;\n${s.vertexShader}`
        .replace('#include <beginnormal_vertex>', 'vec3 spot, objectNormal; step_(spot, objectNormal);').replace('#include <begin_vertex>', `vec3 transformed = spot + objectNormal * (part < .5 ? 0. : part < 1.5 ? .007 : part < 2.5 ? .021 : part < 3.5 ? .009 : 0.); vWorld = (modelMatrix * instanceMatrix * vec4(transformed, 1.)).xyz; vPart = part; vShade = shade; vAt = uv;
          vDye = part < .5 ? cSkin : part < 1.5 ? cTunic : part < 2.5 ? cShawl : part < 3.5 ? cSash : part < 4.5 ? cShawl : cSkin * vec3(.30, .24, .20); vPart = part > 6.5 ? -1. : part > 5.5 ? 0. : part; if (part > 6.5) vDye = cSkin; // hide of an animal; soles: the skin's picture, darkened by the road`);
      s.fragmentShader = `varying vec3 vDye, vWorld; varying float vPart, vShade; varying vec2 vAt; ${LAMPLIGHT}${s.fragmentShader}`
        .replace('#include <map_fragment>', `float shadeK = .28 + .72 * vShade; if (vPart < .5) diffuseColor.rgb = texture2D(map, vAt).rgb * vDye; else { vec2 w = vAt * 1500.; float near = clamp(1.3 - length(fwidth(w)) * .9, 0., 1.); diffuseColor.rgb = vDye * (1. - near * .25 * (.5 + .5 * sin(w.x) * sin(w.y))) * (.965 + .07 * fract(sin(floor(vAt.y * 160.) * 12.9) * 437.)); } diffuseColor.rgb *= shadeK;`)
        .replace('#include <roughnessmap_fragment>', 'float roughnessFactor = vPart < -.5 ? .9 : vPart < .5 ? .58 : .96;').replace('#include <emissivemap_fragment>', 'totalEmissiveRadiance += diffuseColor.rgb * lampGlow(vWorld, inverseTransformDirection(normal, viewMatrix));').replace('#include <lights_fragment_end>', SOFTEN);
    };
    m.customProgramCacheKey = () => 'crowd'; return m;
  }
  function depth(uniforms) { const m = new T.MeshDepthMaterial({ depthPacking: T.RGBADepthPacking, side: T.DoubleSide }); m.onBeforeCompile = (s) => { Object.assign(s.uniforms, uniforms); s.vertexShader = `${DECODE}${s.vertexShader}`.replace('#include <begin_vertex>', 'vec3 transformed, turn_; step_(transformed, turn_);'); }; m.customProgramCacheKey = () => 'crowd-depth'; return m; }

  function kind(d, bin, atlas, room, head) {
    const lods = d.lods.map((l, step) => {
      const n = l.points, walk = once(`${d.id}/${step}`, () => {
        const rows = Math.ceil((n * head.frames) / 2048), texels = new Int16Array(2048 * rows * 4); texels.set(new Int16Array(bin, l.path, n * head.frames * 4));
        const t = new T.DataTexture(texels, 2048, rows, T.RGBAIntegerFormat, T.ShortType); t.internalFormat = 'RGBA16I'; t.minFilter = t.magFilter = T.NearestFilter; t.needsUpdate = true; return t;
      }), texels = walk.image.data;
      const g = new T.BufferGeometry(), p = new Float32Array(n * 3); for (let i = 0; i < n; i++) for (let k = 0; k < 3; k++) p[i * 3 + k] = texels[i * 4 + k] * head.scale + (k === 1 ? head.lift : 0);
      g.setAttribute('position', new T.BufferAttribute(p, 3)); g.setAttribute('normal', new T.BufferAttribute(new Float32Array(n * 3), 3)); g.setAttribute('uv', new T.BufferAttribute(new Float32Array(bin, l.uv, n * 2), 2)); g.setAttribute('part', new T.BufferAttribute(new Uint8Array(bin, l.part, n), 1)); g.setAttribute('shade', new T.BufferAttribute(new Uint8Array(bin, l.shade, n), 1, true)); g.setIndex(new T.BufferAttribute(new Uint16Array(bin, l.index, l.triangles * 3), 1));
      const own = {}; for (const [k, w] of [['phase', 1], ['cSkin', 3], ['cTunic', 3], ['cShawl', 3], ['cSash', 3]]) { own[k] = new T.InstancedBufferAttribute(new Float32Array(room * w), w).setUsage(T.DynamicDrawUsage); g.setAttribute(k, own[k]); }
      const uniforms = { walk: { value: walk }, points: { value: n }, frames: { value: head.frames }, unit: { value: head.scale }, lift: { value: head.lift }, ...city.light };
      const m = new T.InstancedMesh(g, material(atlas, uniforms), room); m.customDepthMaterial = depth(uniforms); m.instanceMatrix.setUsage(T.DynamicDrawUsage); m.frustumCulled = false; m.count = 0; m.castShadow = m.receiveShadow = true; group.add(m); return { mesh: m, own };
    });
    if (d.mount) return { ...d, lods, crown: d.mount };
    const l = d.lods[0], P = new Int16Array(bin, l.path, l.points * head.frames * 4), crown = []; // the top of the head in every frame, for what is carried on it
    for (let f = 0; f < head.frames; f++) { let y = -1e9; for (let i = 0; i < l.points; i++) y = Math.max(y, P[(f * l.points + i) * 4 + 1]); const low = y - 0.03 / head.scale; let sx = 0, sz = 0, n = 0; for (let i = 0; i < l.points; i++) { const at = (f * l.points + i) * 4; if (P[at + 1] > low) { sx += P[at]; sz += P[at + 2]; n++; } } crown.push([(sx / n) * head.scale, y * head.scale + head.lift - 0.012, (sz / n) * head.scale]); }
    return { ...d, lods, crown };
  }

  // ---- ways: every way is a loop, out on one side and back on the other ----
  function ways(list) {
    return list.map(({ points, half, kind: type, share }) => { const s = [0]; for (let i = 1; i < points.length; i++) s.push(s[i - 1] + Math.hypot(points[i][0] - points[i - 1][0], points[i][1] - points[i - 1][1])); return { points, s, half, type, share, long: s.at(-1), round: Math.hypot(points[0][0] - points.at(-1)[0], points[0][1] - points.at(-1)[1]) < 1 }; });
  }
  function place(w, u, v, out) { // u along, v across
    u = Math.min(w.long, Math.max(0, u)); let i = out.i ?? 0; while (i < w.s.length - 2 && w.s[i + 1] < u) i++; while (i > 0 && w.s[i] > u) i--; out.i = i;
    const a = w.points[i], b = w.points[i + 1], k = (u - w.s[i]) / (w.s[i + 1] - w.s[i]), dx = (b[0] - a[0]) / (w.s[i + 1] - w.s[i]), dz = (b[1] - a[1]) / (w.s[i + 1] - w.s[i]); out.x = a[0] + (b[0] - a[0]) * k + dz * v; out.z = a[1] + (b[1] - a[1]) * k - dx * v; out.dx = dx; out.dz = dz; return out;
  }

  async function load(count) {
    const head = await fetch(`${base}assets/crowd/index.json`).then((r) => (r.ok ? r.json() : null)); if (!head || !(await city.load())) return null;
    const small = count < 150, skin = (n) => once(n, () => new T.TextureLoader().loadAsync(`${base}assets/crowd/${n}.jpg`).then((t) => { t.flipY = false; t.colorSpace = T.SRGBColorSpace; t.anisotropy = 4; return t; })); // walking and standing animals share a picture
    const people = head.people.filter((d) => !small || !d.extra), data = await Promise.all(people.map(async (d) => [d, ...(await Promise.all([once(`${d.id}.bin`, () => fetch(`${base}assets/crowd/${d.id}.bin`).then((r) => r.arrayBuffer())), skin(d.skin ?? d.id)]))])); // small screens leave out the extra faces
    for (const [d, b, t] of data) kinds.push(kind(d, b, t, d.animal ? 60 : count + city.info.posts.length + 12, head));
    const W = ways(city.info.paths), street = W.filter((w) => w.type === 'street'), rest = W.filter((w) => w.type !== 'street'), all = rest.reduce((a, w) => a + w.long * (w.type === 'lane' ? 1.4 : 0.7), 0), bag = people.flatMap((d, i) => d.stands || d.animal ? [] : Array({ boy: 1, elder: 1, man1: 2, man2: 2, woman1: 2, woman2: 2, girl: 1, small: 1 }[d.id] ?? 2).fill(i));
    const shares = W.reduce((a, w) => a + (w.share ?? 0), 0);
    for (let n = 0; n < count; n++) {
      let way = street[0]; if (shares) { let r = rnd() * shares; way = W.find((w) => (r -= w.share ?? 0) <= 0) ?? way; } else if (n % 100 >= 62) { let r = rnd() * all; way = rest.find((w) => (r -= w.long * (w.type === 'lane' ? 1.4 : 0.7)) <= 0) ?? rest[0]; }
      const k = bag[Math.floor(rnd() * bag.length)], d = kinds[k], child = d.height < 1.45, size = (child ? 0.86 + rnd() * 0.2 : 0.95 + rnd() * 0.09), dark = 0.78 + rnd() * 0.34;
      folk.push({ k, way, size, dir: rnd() < 0.5 ? 1 : -1, u: rnd() * way.long, side: 0.45 + rnd() * (way.half - 0.45), v: 0, phase: rnd(), pace: 0.86 + rnd() * 0.26, go: 1, x: 0, z: 0, y: 0, yaw: 0, at: {}, turn: 0, cSkin: [dark, dark * 1.02, dark * 1.07], cTunic: dye(WOOL), cShawl: dye(PALE), cSash: pick(SASH) });
    }
    for (const f of folk) { const id = kinds[f.k].id, w = rnd(); if (/woman/.test(id)) f.load = w < 0.3 ? 'jar' : w < 0.48 ? 'basket' : null; else if (/man/.test(id) && w < 0.1) f.load = 'basket'; }
    if (city.info.dry) for (const f of folk) if (f.load === 'basket') f.load = 'jar'; // no harvest in the wilderness
    herds(shares ? street : [street[0]], small);
    for (const [k, g] of Object.entries(burdens())) {
      const m = new T.MeshStandardMaterial({ name: k, vertexColors: true, roughness: 0.96, side: T.DoubleSide }); m.onBeforeCompile = (s) => { Object.assign(s.uniforms, city.light); s.vertexShader = `varying vec3 vWorld;\n${s.vertexShader}`.replace('#include <begin_vertex>', '#include <begin_vertex>\nvWorld = (modelMatrix * instanceMatrix * vec4(transformed, 1.)).xyz;'); s.fragmentShader = `varying vec3 vWorld; ${LAMPLIGHT}${s.fragmentShader}`.replace('#include <emissivemap_fragment>', 'totalEmissiveRadiance += diffuseColor.rgb * lampGlow(vWorld, inverseTransformDirection(normal, viewMatrix));').replace('#include <lights_fragment_end>', SOFTEN); };
      m.customProgramCacheKey = () => 'burden'; const mesh = new T.InstancedMesh(g, m, folk.filter((f) => (k === 'rope' ? f.rope : f.load === k)).length || 1); mesh.count = 0; mesh.frustumCulled = false; mesh.castShadow = mesh.receiveShadow = true; group.add(mesh); loads[k] = mesh;
    }
    for (const [x, z, yaw, who] of city.info.posts) { // those who stand and talk
      const k = kinds.findIndex((q) => q.id === who); if (k < 0) continue; const dark = 0.78 + rnd() * 0.34; folk.push({ k, stands: true, size: 0.95 + rnd() * 0.09, pace: 0.85 + rnd() * 0.3, phase: rnd(), x, z, y: city.height(x, z) ?? 0, yaw, cSkin: [dark, dark * 1.02, dark * 1.07], cTunic: dye(WOOL), cShawl: dye(PALE), cSash: pick(SASH) });
    }
    for (const [x, z, yaw, who] of small ? (city.info.tethers ?? []).filter((_, i) => i % 2) : city.info.tethers ?? []) { // donkeys waiting by a wall, and sheep and goats for sale
      const k = kinds.findIndex((q) => q.id === `${who}_rest`); if (k < 0) continue; folk.push({ ...beast(k), stands: true, pace: 0.85 + rnd() * 0.3, x, z, y: city.height(x, z) ?? 0, yaw });
    }
    for (const f of folk) { if (f.stands || f.lead) continue; f.v = f.side * f.dir; place(f.way, f.u, f.v, f.at); f.x = f.at.x; f.z = f.at.z; f.y = city.height(f.x, f.z) ?? 0; f.yaw = Math.atan2(f.at.dx * f.dir, f.at.dz * f.dir); if (f.herd) retrace(f); }
    for (const f of folk) if (f.lead) follow(f, 0, true);
    return folk.length;
  }

  const beast = (k) => { const id = kinds[k].id, tone = /goat/.test(id) ? 0.7 + rnd() * 1.1 : /donkey/.test(id) ? 0.5 + rnd() * 0.75 : 0.8 + rnd() * 0.25, warm = rnd() * 0.16; return { k, beast: true, r: /donkey/.test(id) ? 1.5 : 0.85, size: 0.93 + rnd() * 0.13, phase: rnd(), cSkin: [tone * (1 + warm), tone, tone * (1 - warm)], cTunic: [1, 1, 1], cShawl: dye(PALE), cSash: [1, 1, 1] }; };

  /** Donkeys on a halter behind whoever leads them, and flocks behind a shepherd. They stay on the great ways, away from the court. */
  function herds(ways_, small) {
    const of = (id) => kinds.findIndex((q) => q.id === id), donkey = of('donkey'), flock = [of('sheep'), of('sheep'), of('goat')]; if (donkey < 0) return; const men = kinds.flatMap((q, i) => (!q.stands && !q.animal && /^(man|elder|boy)/.test(q.id) ? [i] : [])), n = small ? 4 : 10;
    for (let i = 0; i < n; i++) {
      const way = ways_[i % ways_.length], sheep = i % 3 === 2, k = pick(men), dark = 0.78 + rnd() * 0.34, lead = { k, way, size: 0.96 + rnd() * 0.07, dir: i % 2 ? 1 : -1, u: 40 + ((way.long - 60) * (i + rnd() * 0.6)) / n, lo: way.round ? 0.4 : 34, side: sheep ? 1.9 : 1.2 + rnd() * 1.3, v: 0, phase: rnd(), pace: sheep ? 0.72 : 0.82, go: 1, x: 0, z: 0, y: 0, yaw: 0, at: {}, herd: [], cSkin: [dark, dark * 1.02, dark * 1.07], cTunic: dye(WOOL), cShawl: dye(PALE), cSash: pick(SASH) }; folk.push(lead);
      const add = (kind, gap, off, more) => { const f = { ...beast(kind), lead, gap, off, x: 0, z: 0, y: 0, yaw: 0, ...more }; lead.herd.push(f); folk.push(f); };
      if (sheep) for (let j = 0, m = small ? 4 : 5 + Math.floor(rnd() * 4); j < m; j++) add(pick(flock), 3.4 + Math.floor(j / 2) * 3.1 + rnd() * 0.8, (j % 2 ? 0.85 : -0.85) + (rnd() - 0.5) * 0.5);
      else { add(donkey, 5.2, 0.35, { rope: true, load: rnd() < 0.6 && !city.info.dry ? 'packs' : 'wood' }); if (rnd() < 0.3 && !small) add(donkey, 10.6, 0.2, { load: city.info.dry ? 'wood' : 'packs' }); }
    }
  }
  /** The ground a leader has covered, laid out afresh behind a new place. */
  function retrace(f) { f.trail = []; f.gone = 0; const p = {}; let x, z; for (let s = 30; s >= 0; s -= 0.5) { place(f.way, f.u - f.dir * s, f.v, p); if (x !== undefined) f.gone += Math.hypot(p.x - x, p.z - z); ({ x, z } = p); f.trail.push([x, z, f.gone]); } }
  /** An animal walks where its leader walked, some way behind. */
  function follow(f, dt, jump) {
    const t = f.lead.trail, s = f.lead.gone - f.gap; let i = t.length - 1; while (i > 1 && t[i - 1][2] > s) i--; const a = t[i - 1], b = t[i], L = Math.max(1e-6, b[2] - a[2]), k = Math.min(1, Math.max(0, (s - a[2]) / L)), n = Math.min(t.length - 1, i + 3), m = Math.max(0, i - 4), dx = t[n][0] - t[m][0], dz = t[n][1] - t[m][1], D = Math.hypot(dx, dz);
    if (D > 0.2) { const yaw = Math.atan2(dx, dz); f.yaw = jump ? yaw : f.yaw + wrap(yaw - f.yaw) * Math.min(1, dt * 3); } const px = f.x, pz = f.z; f.x = a[0] + (b[0] - a[0]) * k + Math.cos(f.yaw) * f.off; f.z = a[1] + (b[1] - a[1]) * k - Math.sin(f.yaw) * f.off;
    const d = kinds[f.k], h = city.height(f.x, f.z) ?? f.y; if (jump) { f.y = h; return; } f.y += (h - f.y) * Math.min(1, dt * 12); f.phase = (f.phase + (Math.min(Math.hypot(f.x - px, f.z - pz), 1) * cubit) / (d.speed * d.period * f.size)) % 1;
  }

  const m4 = new T.Matrix4(), q = new T.Quaternion(), up = new T.Vector3(0, 1, 0), pos = new T.Vector3(), scl = new T.Vector3(), ball = new T.Sphere(), frustum = new T.Frustum(), pv = new T.Matrix4();
  const wrap = (a) => a - Math.round(a / (2 * Math.PI)) * 2 * Math.PI;

  function move(f, dt, eye) {
    const d = kinds[f.k]; if (f.stands) { f.phase = (f.phase + (dt * f.pace) / d.period) % 1; return; }
    if (f.lead) return follow(f, dt); const long = (d.speed / cubit) * f.size; let slow = 1, push = 0; const hx = Math.sin(f.yaw), hz = Math.cos(f.yaw);
    const meet = (x, z, r) => { const ax = x - f.x, az = z - f.z, ahead = ax * hx + az * hz, side = ax * hz - az * hx, D = Math.hypot(ax, az); if (D > r + 2.6 || ahead < -0.3) return; if (Math.abs(side) < r) { const near = 1 - Math.max(0, ahead - 0.6) / (r + 2); push -= (side >= 0 ? 1 : -1) * near * 1.5; if (ahead < r + 0.5) slow = Math.min(slow, 0.35 + 0.5 * Math.max(0, ahead) / (r + 0.5)); } };
    for (const o of folk) if (o !== f && o.lead !== f && Math.abs(o.x - f.x) < 4 && Math.abs(o.z - f.z) < 4) meet(o.x, o.z, o.r ?? 1.05); if (eye) meet(eye.x, eye.z, 1.35);
    f.go += (slow - f.go) * Math.min(1, dt * 4); const v = long * f.pace * f.go, w = f.way;
    f.u += v * dt * f.dir; if (f.u > w.long - 0.4 && f.dir > 0) f.dir = -1; else if (f.u < (f.lo ?? 0.4) && f.dir < 0) f.dir = 1; // at the end of the way they turn round
    const want = f.side * f.dir + push * f.dir; f.v += T.MathUtils.clamp(T.MathUtils.clamp(want, -w.half, w.half) - f.v, -dt * v * 0.55, dt * v * 0.55);
    place(w, f.u, f.v, f.at); const px = f.x, pz = f.z; f.x = f.at.x; f.z = f.at.z; const mx = f.x - px, mz = f.z - pz, far = Math.hypot(mx, mz);
    if (far > 1e-4) f.yaw += wrap(Math.atan2(mx, mz) - f.yaw) * Math.min(1, dt * 5);
    f.phase = (f.phase + (Math.min(far, v * dt * 1.4) * cubit) / (d.speed * d.period * f.size)) % 1; const h = city.height(f.x, f.z) ?? f.y; f.y += (h - f.y) * Math.min(1, dt * 12);
    if (f.herd) { f.gone += far; const t = f.trail; if (f.gone - t.at(-2)[2] > 0.5) t.push([f.x, f.z, f.gone]); else t[t.length - 1] = [f.x, f.z, f.gone]; if (t.length > 90) t.splice(0, 25); } // the feet move exactly as far as the ground passes
  }

  const hand = new T.Vector3(), nose = new T.Vector3();
  /** The rope from the leader's left hand, which swings as crowd_walk.py swings it, to the donkey's nose. */
  function halter(f, k, t) {
    const L = f.lead, M = kinds[f.k].muzzle, a = M[Math.floor(t) % M.length], b = M[(Math.floor(t) + 1) % M.length], s = f.size / cubit, turn = (v, o, z) => v.multiplyScalar(z).applyAxisAngle(up, o.yaw).add(pos.set(o.x, o.y, o.z)); turn(nose.set(...a.map((v, n) => v + (b[n] - v) * k)), f, s);
    const w = ((4 - 21 * Math.cos(2 * Math.PI * (L.phase - 0.03))) * Math.PI) / 180, h = kinds[L.k].height / 1.7; turn(hand.set(0.25 * h, (1.38 - 0.29 * Math.cos(w) - 0.30 * Math.cos(w + 0.28)) * h, (0.29 * Math.sin(w) + 0.30 * Math.sin(w + 0.28)) * h), L, L.size / cubit);
    const d = nose.clone().sub(hand), D = d.length(), j = loads.rope; q.setFromUnitVectors(pos.set(0, 0, 1), d.divideScalar(D)); m4.compose(hand, q, scl.set(1 / cubit, 1 / cubit, D)); j.setMatrixAt(j.count++, m4);
  }

  return {
    group, folk, kinds,
    load: (count) => (started ??= load(count).catch((e) => { console.warn('crowd', e); return null; })),
    /** Give a visitor who has just arrived some room. */
    clear(x, z, r) { for (const q of folk) { const f = q.lead ?? q; if (f.stands || Math.hypot(q.x - x, q.z - z) >= r) continue; f.u = (f.u + r * 2.5) % f.way.long; f.at.i = 0; place(f.way, f.u, f.v, f.at); f.x = f.at.x; f.z = f.at.z; f.y = city.height(f.x, f.z) ?? f.y; if (f.herd) { retrace(f); for (const b of f.herd) follow(b, 0, true); } } },
    get size() { return folk.length - folk.filter((f) => f.beast).length; }, get beasts() { return folk.filter((f) => f.beast).length; },
    step(dt, camera, walking, still) {
      if (!folk.length || !group.visible) return; const eye = walking ? camera.position : null; if (!still && dt > 0) for (const f of folk) move(f, dt, eye);
      camera.updateMatrixWorld(); pv.multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse); frustum.setFromProjectionMatrix(pv); for (const k of kinds) for (const l of k.lods) l.mesh.count = 0; for (const m of Object.values(loads)) m.count = 0;
      for (const f of folk) {
        const D = Math.hypot(f.x - camera.position.x, f.y + 2 - camera.position.y, f.z - camera.position.z); ball.center.set(f.x, f.y + 2, f.z); ball.radius = D < 30 ? 9 : 3; if (!frustum.intersectsSphere(ball)) continue; // near ones are kept a little longer: their shadows may still be seen
        const { mesh, own } = kinds[f.k].lods[D < FAR[0] ? 0 : D < FAR[1] ? 1 : 2], i = mesh.count++; pos.set(f.x, f.y, f.z); scl.setScalar(f.size / cubit); q.setFromAxisAngle(up, f.yaw); m4.compose(pos, q, scl); mesh.setMatrixAt(i, m4); own.phase.setX(i, f.phase); for (const c of ['cSkin', 'cTunic', 'cShawl', 'cSash']) own[c].setXYZ(i, ...f[c]);
        if (f.load && D < 90) { const C = kinds[f.k].crown, t = f.phase * C.length, a = C[Math.floor(t) % C.length], b = C[(Math.floor(t) + 1) % C.length], k = t % 1, j = loads[f.load]; pos.set(...a.map((v, n) => v + (b[n] - v) * k)).applyMatrix4(m4); m4.setPosition(pos); j.setMatrixAt(j.count++, m4); if (f.rope && D < 60) halter(f, k, t); }
      }
      for (const m of Object.values(loads)) { m.visible = m.count > 0; m.instanceMatrix.needsUpdate = true; }
      for (const k of kinds) for (const { mesh, own } of k.lods) { mesh.visible = mesh.count > 0; if (!mesh.count) continue; mesh.instanceMatrix.needsUpdate = true; for (const a of Object.values(own)) a.needsUpdate = true; }
    },
  };
}
