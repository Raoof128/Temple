// The 3D world: rendering, light, cameras, picking, cutaways and dimension lines.
// Scene units are cubits. The cubit choice changes labels and the size of people, not the building's proportions.
import * as T from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { createMaterials } from '../model/materials.js';
import { buildTabernacle } from '../model/tabernacle.js';
import { buildTemple, PODIUM } from '../model/temple.js';
import { CUBITS } from '../core/schema.js';
import { findComponent } from '../core/measure.js';
import { dressMaterials, evidenceMaterials, puff } from './textures.js';
import { VIEWS, OVERVIEW, SECTION_VIEW } from './views.js';

const HUMAN_EYE = 1.62; // metres
const ease = (t) => (t < 0.5 ? 4 * t ** 3 : 1 - (-2 * t + 2) ** 3 / 2);
const V3 = (a) => new T.Vector3(...a);

export async function createWorld(canvas, { components }) {
  const entries = new Map(components.map((c) => [c.id, c]));
  const renderer = new T.WebGLRenderer({ canvas, antialias: true, powerPreference: 'high-performance' });
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = T.PCFShadowMap;
  renderer.shadowMap.autoUpdate = false;
  renderer.toneMapping = T.NeutralToneMapping;
  renderer.localClippingEnabled = true;
  const scene = new T.Scene(), camera = new T.PerspectiveCamera(48, 1, 0.12, 1600);
  const controls = new OrbitControls(camera, canvas);
  Object.assign(controls, { enableDamping: true, dampingFactor: 0.09, minDistance: 0.8, maxDistance: 420, maxPolarAngle: Math.PI * 0.497, zoomToCursor: true, rotateSpeed: 0.7 });

  const state = { structure: null, selected: null, mode: 'orbit', peel: 0, section: false, time: 'day', cubit: 'common', evidence: false, dimensions: true, camp: true, boards: 'plank', porch: 'house' };
  const handlers = {}, emit = (e, v) => (handlers[e] ?? []).forEach((f) => f(v));
  const reduced = globalThis.matchMedia?.('(prefers-reduced-motion: reduce)').matches;

  // ---- Materials, plus twins that obey the section plane ----------------------------------
  const mats = dressMaterials(createMaterials());
  const plane = new T.Plane(new T.Vector3(1, 0, 0), 0);
  const cut = new Map();
  for (const m of [...Object.values(mats)]) {
    const c = m.clone(); c.clippingPlanes = [plane]; c.clipShadows = true;
    if (m.side !== T.DoubleSide) { // solids: paint the exposed inside flat so a cut wall reads as solid
      c.side = T.DoubleSide; c.shadowSide = T.BackSide;
      const cap = new T.Color(m.metalness > 0.5 ? 0x8a6a2c : m.color).multiplyScalar(m.map ? 0.55 : 0.7);
      if (/stone/i.test(m.name)) cap.set(0x8d7f66);
      c.onBeforeCompile = (s) => { s.uniforms.cap = { value: cap }; s.fragmentShader = `uniform vec3 cap;\n${s.fragmentShader}`.replace('#include <opaque_fragment>', 'if (!gl_FrontFacing) outgoingLight = cap * 0.75;\n#include <opaque_fragment>'); };
      c.customProgramCacheKey = () => 'cap';
    }
    cut.set(m, c);
  }
  const ev = evidenceMaterials(), evCut = Object.fromEntries(Object.entries(ev).map(([k, m]) => { const c = m.clone(); c.clippingPlanes = [plane]; return [k, c]; }));

  // ---- Sky, ground, light -----------------------------------------------------------------
  const TIMES = {
    day: { top: 0x2c66ad, mid: 0x86b4dc, low: 0xd9d2c0, sun: 0xffe9c8, sunI: 3.3, hemi: 0.28, env: 0.42, dir: [-62, 96, 74], stars: 0, exp: 0.88, fog: 0xc9c3b4 },
    dusk: { top: 0x2b3a68, mid: 0xb87a72, low: 0xf2b476, sun: 0xffb06a, sunI: 2.9, hemi: 0.22, env: 0.42, dir: [-48, 26, -96], stars: 0.35, exp: 1.02, fog: 0xc99a7c },
    night: { top: 0x070c1c, mid: 0x111b36, low: 0x26304c, sun: 0x9fb6e8, sunI: 0.55, hemi: 0.2, env: 0.28, dir: [58, 92, 40], stars: 1, exp: 1.25, fog: 0x182038 },
  };
  const skyU = { top: { value: new T.Color() }, mid: { value: new T.Color() }, low: { value: new T.Color() }, sunC: { value: new T.Color() }, sunD: { value: new T.Vector3(0, 1, 0) }, stars: { value: 0 } };
  const sky = new T.Mesh(new T.SphereGeometry(1300, 48, 24), new T.ShaderMaterial({ side: T.BackSide, depthWrite: false, fog: false, uniforms: skyU,
    vertexShader: 'varying vec3 d; void main(){ d = normalize(position); gl_Position = projectionMatrix * modelViewMatrix * vec4(position,1.); }',
    fragmentShader: `varying vec3 d; uniform vec3 top, mid, low, sunC, sunD; uniform float stars;
      float h3(vec3 p){ return fract(sin(dot(p, vec3(127.1,311.7,74.7))) * 43758.5453); }
      void main(){ vec3 n = normalize(d); float y = max(n.y, 0.); vec3 c = mix(low, mid, smoothstep(0., .22, y)); c = mix(c, top, smoothstep(.15, .8, y));
        float s = max(dot(n, normalize(sunD)), 0.); c += sunC * (pow(s, 900.) * 3. + pow(s, 40.) * .16 + pow(s, 6.) * .05);
        vec3 g = floor(n * 210.); float r = h3(g); vec3 f = fract(n * 210.) - .5; c += stars * step(.9965, r) * smoothstep(.42, 0., length(f)) * (.5 + r) * smoothstep(.02, .25, y);
        gl_FragColor = vec4(c, 1.); 
        #include <tonemapping_fragment>
        #include <colorspace_fragment>
      }` }));
  sky.renderOrder = -10; scene.add(sky);
  const env = new T.Group(); scene.add(env);
  const noise = (x, z) => { let v = 0, a = 1, f = 0.0065; for (let i = 0; i < 5; i++) { v += a * Math.abs(Math.sin(x * f + i * 1.7 + Math.sin(z * f * 0.8 + i)) * Math.cos(z * f * 1.1 - i * 2.3)); a *= 0.5; f *= 2.07; } return v; };
  const land = new T.PlaneGeometry(2300, 2300, 230, 230).rotateX(-Math.PI / 2), lp = land.attributes.position;
  const flat = { tabernacle: 235, temple: 150 };
  const landMat = mats.sand.clone(); landMat.vertexColors = true; land.setAttribute('color', new T.BufferAttribute(new Float32Array(lp.count * 3), 3));
  const TINT = { tabernacle: [0xffffff, 0xc58a62, 0x7d5a4a], temple: [0xe9e2c4, 0xa9a674, 0x8f8a62] };
  const ground = new T.Mesh(land, landMat); ground.receiveShadow = true; env.add(ground);
  const shapeLand = (s) => { for (let i = 0; i < lp.count; i++) { const x = lp.getX(i), z = lp.getZ(i), r = Math.hypot(x, z), k = T.MathUtils.smoothstep(r, flat[s], flat[s] + 330); lp.setY(i, (s === 'temple' ? -0.32 : -0.02) + k * noise(x, z) * (s === 'temple' ? 58 : 92) - (s === 'temple' ? T.MathUtils.smoothstep(r, 128, 230) * 26 : 0)); land.attributes.uv.setXY(i, x, z); } lp.needsUpdate = land.attributes.uv.needsUpdate = true; land.computeVertexNormals();
    const [a, b, d] = TINT[s].map((h) => new T.Color(h)), q = new T.Color(), nn = land.attributes.normal, col = land.attributes.color;
    for (let i = 0; i < lp.count; i++) { const h = T.MathUtils.smoothstep(lp.getY(i), 2, 60), steep = T.MathUtils.smoothstep(1 - nn.getY(i), 0.04, 0.3); q.copy(a).lerp(b, h).lerp(d, steep * 0.8); col.setXYZ(i, q.r, q.g, q.b); } col.needsUpdate = true; };

  const sun = new T.DirectionalLight(); sun.castShadow = true; sun.shadow.mapSize.set(4096, 4096); sun.shadow.bias = -0.0004; sun.shadow.normalBias = 0.06;
  scene.add(sun, sun.target);
  const hemi = new T.HemisphereLight(0xdfeaff, 0xb8925c, 1); scene.add(hemi);
  const pmrem = new T.PMREMGenerator(renderer), envMaps = {};
  function envFor(key) {
    if (envMaps[key]) return envMaps[key];
    const s = new T.Scene();
    if (key === 'inside') { // a dim gilded room with lamps along both sides, so gold has something warm to reflect
      s.add(new T.Mesh(new T.BoxGeometry(20, 14, 40), new T.MeshBasicMaterial({ color: 0x2c1a09, side: T.BackSide })));
      for (const x of [-7, 7]) for (let z = -16; z <= 16; z += 8) { const l = new T.Mesh(new T.SphereGeometry(0.9, 12, 8), new T.MeshBasicMaterial({ color: new T.Color(1, 0.62, 0.26).multiplyScalar(26) })); l.position.set(x, 0.5, z); s.add(l); }
      const f = new T.Mesh(new T.PlaneGeometry(20, 40).rotateX(-Math.PI / 2), new T.MeshBasicMaterial({ color: 0x6b4312 })); f.position.y = -6.9; s.add(f);
      const c = new T.Mesh(new T.PlaneGeometry(16, 34).rotateX(Math.PI / 2), new T.MeshBasicMaterial({ color: 0x7a5524 })); c.position.y = 6.9; s.add(c);
    } else {
      const k = sky.clone(); k.scale.setScalar(0.05); s.add(k);
      s.add(new T.Mesh(new T.CircleGeometry(60, 32).rotateX(-Math.PI / 2).translate(0, -2, 0), new T.MeshBasicMaterial({ color: new T.Color(TIMES[key].low).multiply(new T.Color(0xc2a070)) })));
    }
    return (envMaps[key] = pmrem.fromScene(s, key === 'inside' ? 0.03 : 0, 0.1, 200).texture);
  }

  // lamps and altar fire
  const lampLights = new T.Group(); scene.add(lampLights);
  const LAMPS = {
    tabernacle: [[-2.7, 3.4, -14.5, 26, 16], [0, 2.8, -17.6, 5, 7], [0, 7.5, -25.5, 7, 9], [0, 5.5, 27, 30, 26]],
    temple: [[0, PODIUM + 6, -7, 60, 26], [0, PODIUM + 6, -20, 70, 26], [0, PODIUM + 6, -33, 60, 26], [0, PODIUM + 12, -48.5, 34, 22], [0, 14, 62, 90, 40]],
  };
  // cloud by day, fire by night (Exodus 40:38), and altar smoke
  const cloud = new T.Group(); scene.add(cloud);
  const cloudMat = new T.SpriteMaterial({ map: puff('rgba(255,255,255,.55)', 'rgba(255,255,255,0)'), depthWrite: false, transparent: true });
  const smokeMat = new T.SpriteMaterial({ map: puff('rgba(150,143,136,.13)', 'rgba(150,143,136,0)'), depthWrite: false, transparent: true });
  const smokes = [];
  const puffs = (n, mat, o, h, r0, r1, speed) => { for (let i = 0; i < n; i++) { const s = new T.Sprite(mat); s.userData = { o, h, r0, r1, speed, p: i / n, a: i * 2.4 }; s.raycast = () => {}; cloud.add(s); smokes.push(s); } };

  let root = null, collide = [], floorAt = () => 0;
  const box3 = new T.Box3();

  const componentOf = (o) => { while (o && !o.userData.component) o = o.parent; return o; };
  function applyMaterials() {
    root?.traverse((o) => {
      if (!o.isMesh) return;
      const comp = componentOf(o), id = comp.userData.component, clipped = state.section && (o.userData.layer > 0 || id === 'tab.pins');
      const base = (o.userData.base ??= o.material);
      const e = entries.get(id)?.evidence;
      o.material = state.evidence && e && base !== mats.flame ? (clipped ? evCut : ev)[e] : clipped ? cut.get(base) : base;
      o.userData.clipped = clipped;
      const L = o.userData.layer;
      o.visible = !(L > 0 && L <= state.peel);
    });
    if (root) for (const id of ['tab.camp', 'tab.standards']) { const g = findComponent(root, id); if (g) g.visible = state.camp; }
    renderer.shadowMap.needsUpdate = true;
  }
  function applyCubit() {
    const k = CUBITS.common.m / CUBITS[state.cubit].m;
    for (const id of ['tab.priest', 'tmp.priest']) { const g = root && findComponent(root, id); if (g) g.scale.setScalar(k); }
    renderer.shadowMap.needsUpdate = true;
  }
  let inside = 0;
  function applyTime() {
    const t = TIMES[state.time];
    skyU.top.value.set(t.top); skyU.mid.value.set(t.mid); skyU.low.value.set(t.low); skyU.sunC.value.set(t.sun); skyU.sunD.value.set(...t.dir); skyU.stars.value = t.stars;
    sun.color.set(t.sun); sun.intensity = t.sunI;
    scene.fog = new T.Fog(t.fog, 260, 1150);
    cloudMat.color.set(state.time === 'night' ? 0xff9a3c : state.time === 'dusk' ? 0xffdcc0 : 0xffffff);
    cloudMat.blending = state.time === 'night' ? T.AdditiveBlending : T.NormalBlending; cloudMat.opacity = state.time === 'night' ? 0.42 : 0.6; cloudMat.needsUpdate = true;
    fitSun(); applyInside(true);
  }
  function fitSun() {
    const t = TIMES[state.time], tab = state.structure === 'tabernacle', c = tab ? [0, 0, 0] : [0, 6, 8], R = tab ? 72 : 122;
    sun.target.position.set(...c); sun.position.set(...c).add(V3(t.dir).normalize().multiplyScalar(260));
    Object.assign(sun.shadow.camera, { left: -R, right: R, top: R, bottom: -R, near: 60, far: 460 }); sun.shadow.camera.updateProjectionMatrix(); renderer.shadowMap.needsUpdate = true;
  }
  function insideAmount() {
    if (state.peel > (state.structure === 'temple' ? 0 : 3) || state.section) return 0;
    const p = camera.position;
    if (state.structure === 'tabernacle') return Math.abs(p.x) < 5.2 && p.z < 0.2 && p.z > -30.2 && p.y < 10.2 ? 1 : 0;
    const y = p.y - PODIUM;
    if (Math.abs(p.x) < 10.1 && p.z < 1 && p.z > -60.1 && y < 30.5) return 1;
    return Math.abs(p.x) < 10.1 && p.z < 16 && p.z > 0 && y < 30 ? 0.35 : 0;
  }
  let envKey = '';
  function applyInside(force) {
    const t = TIMES[state.time], k = inside;
    const key = k > 0.5 ? 'inside' : state.time;
    if (force || key !== envKey) { envKey = key; scene.environment = envFor(key); }
    scene.environmentIntensity = k > 0.5 ? T.MathUtils.lerp(0.7, 1.25, k) : t.env * (1 - k * 0.6);
    hemi.intensity = t.hemi * (1 - k * 0.95);
    renderer.toneMappingExposure = T.MathUtils.lerp(t.exp, 1.08, k);
  }

  // ---- Loading ------------------------------------------------------------------------------
  async function load(structure, opts = {}) {
    Object.assign(state, { structure, boards: opts.boards ?? state.boards, porch: opts.porch ?? state.porch });
    select(null);
    if (root) { scene.remove(root); root.traverse((o) => { if (o.isMesh) o.geometry.dispose(); if (o.isInstancedMesh) o.dispose(); }); }
    root = (structure === 'tabernacle' ? buildTabernacle(mats, { boards: state.boards }) : buildTemple(mats, { porch: state.porch })).root;
    scene.add(root);
    root.traverse((o) => { if (o.isInstancedMesh) { o.computeBoundingBox(); o.computeBoundingSphere(); } if (o.isMesh) { o.geometry.computeBoundingSphere(); if (componentOf(o).userData.component === 'tab.camp') o.castShadow = false; } });
    shapeLand(structure);
    lampLights.clear();
    for (const [x, y, z, i, d] of LAMPS[structure]) { const l = new T.PointLight(0xffb566, i, d, 1.6); l.position.set(x, y, z); l.userData.i = i; lampLights.add(l); }
    cloud.clear(); smokes.length = 0;
    if (structure === 'tabernacle') { puffs(46, cloudMat, [0, 13, -25], 74, 9, 26, 0.012); puffs(14, smokeMat, [0, 4.6, 27], 26, 2, 11, 0.05); } else puffs(22, smokeMat, [0, 14, 62], 60, 5, 24, 0.03);
    const wallsT = (t) => [[4.95, 5.7 + t, -30.6, 0.1, 5], [-5.7 - t, -4.95, -30.6, 0.1, 5], [-5.6, 5.6, -31 - t, -29.95, 5], [24.6, 25.4, -50, 50, 9], [-25.4, -24.6, -50, 50, 9], [-25, 25, -50.4, -49.6, 9], [10, 25, 49.6, 50.4, 9], [-25, -10, 49.6, 50.4, 9], [-2.9, 2.9, 24.1, 29.9, 9], [-1.5, 1.5, -26.2, -23.9, 9], [-0.8, 0.8, -18.3, -16.9, 9], [2.3, 3.5, -15.7, -13.3, 9], [-3.4, -2.4, -16, -13, 9], [-2.7, -0.3, 8.8, 11.2, 9]];
    const wallsS = [[10, 26, -76, 6, 4], [-26, -10, -76, 6, 4], [-26, 26, -76, -60, 4], [2.5, 10, 0, 6, 4], [-10, -2.5, 0, 6, 4], [2, 10, -40.4, -39.4, 5], [-10, -2, -40.4, -39.4, 5], [10, 13, 6, 17.5, 4], [-13, -10, 6, 17.5, 4], [7, 13, 16, 17.5, 4], [-13, -7, 16, 17.5, 4], [-10.2, 10.2, 51.8, 72.2, 9], [-7.4, -3.4, 18.5, 22.5, 9], [3.4, 7.4, 18.5, 22.5, 9], [-62, -7, 104, 107, 9], [7, 62, 104, 107, 9], [62, 65, -99, 107, 9], [-65, -62, -99, 107, 9], [-62, 62, -99, -96, 9], [-1.4, 1.4, -52, -50, 9], [-0.7, 0.7, -37.5, -36, 9]];
    collide = structure === 'tabernacle' ? wallsT(state.boards === 'cubit' ? 1 : 0.3) : wallsS;
    floorAt = structure === 'tabernacle' ? () => 0 : (x, z) => (Math.abs(x) <= 28 && z <= 8 && z >= -78) || (Math.abs(x) <= 16 && z <= 26 && z > 0) ? PODIUM : Math.abs(x) <= 8 && z > 26 && z < 32 ? PODIUM * (1 - (z - 26) / 6) : 0;
    applyMaterials(); applyCubit(); applyTime();
    emit('loaded', structure);
  }

  // ---- Selection and dimension lines ----------------------------------------------------------
  const halo = new T.Group(), dims = new T.Group(); scene.add(halo, dims);
  const haloMat = new T.MeshBasicMaterial({ color: 0x6fc4ff, transparent: true, opacity: 0.2, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -2, side: T.DoubleSide, clippingPlanes: [] });
  const lineMat = new T.LineBasicMaterial({ color: 0xffffff, depthTest: false, transparent: true });
  const disposeIn = (g) => { g.traverse((o) => { if (o.isSprite) { o.material.map.dispose(); o.material.dispose(); } if (o.isLineSegments) o.geometry.dispose(); }); g.clear(); };
  const frac = (n) => { const w = Math.floor(n + 1e-6), f = n - w, g = [[0.5, '½'], [0.25, '¼'], [0.75, '¾'], [1 / 6, '⅙'], [1 / 3, '⅓'], [2 / 3, '⅔']].find(([v]) => Math.abs(v - f) < 0.004); return f < 0.004 ? `${w}` : g ? `${w || ''}${g[1]}` : n.toFixed(2); };
  function label(text, mark) {
    const c = document.createElement('canvas'), g = c.getContext('2d'), font = '600 44px ui-sans-serif, system-ui, sans-serif'; g.font = font;
    const s = `${mark}  ${text}`; c.width = Math.ceil(g.measureText(s).width) + 44; c.height = 76; g.font = font;
    g.fillStyle = 'rgba(20,18,28,.88)'; g.beginPath(); g.roundRect(0, 0, c.width, c.height, 14); g.fill(); g.fillStyle = '#fff'; g.textBaseline = 'middle'; g.fillText(s, 22, 40);
    const t = new T.CanvasTexture(c); t.colorSpace = T.SRGBColorSpace;
    const sp = new T.Sprite(new T.SpriteMaterial({ map: t, depthTest: false, sizeAttenuation: false, toneMapped: false })); sp.scale.set(c.width / c.height * 0.034, 0.034, 1); sp.renderOrder = 30; sp.raycast = () => {};
    return sp;
  }
  function drawDims() {
    disposeIn(dims);
    const entry = entries.get(state.selected), comp = root && findComponent(root, state.selected);
    if (!state.dimensions || !entry || !comp) return;
    const unit = comp.children.find((c) => c.userData.unit) ?? comp, done = new Set(), mark = { stated: '●', inferred: '▲', conjecture: '◇' }, pts = [];
    for (const d of entry.dims ?? []) {
      const m = d.measure; if (!m || !'xyz'.includes(m.axis) || done.has(m.axis)) continue; done.add(m.axis);
      const b = new T.Box3(), inv = unit.matrixWorld.clone().invert(), want = [].concat(m.part); let first = true;
      unit.traverse((o) => { if (!o.isMesh || !want.includes(o.userData.part) || (m.each && !first)) return; first = false; const M = inv.clone().multiply(o.matrixWorld); if (!o.geometry.boundingBox) o.geometry.computeBoundingBox(); if (o.isInstancedMesh && m.each) { const im = new T.Matrix4(); o.getMatrixAt(0, im); b.union(box3.copy(o.geometry.boundingBox).applyMatrix4(M.multiply(im))); } else b.union(box3.copy(o.isInstancedMesh ? o.boundingBox : o.geometry.boundingBox).applyMatrix4(M)); });
      if (b.isEmpty()) continue;
      const s = b.getSize(new T.Vector3()), off = 0.12 + 0.05 * Math.max(s.x, s.y, s.z), tk = off * 0.5;
      const seg = { x: [[b.min.x, b.min.y, b.max.z + off], [b.max.x, b.min.y, b.max.z + off], [0, 0, tk]], y: [[b.max.x + off, b.min.y, b.max.z], [b.max.x + off, b.max.y, b.max.z], [tk, 0, 0]], z: [[b.min.x - off, b.min.y, b.min.z], [b.min.x - off, b.min.y, b.max.z], [tk, 0, 0]] }[m.axis];
      const [A, B, t] = seg.map(V3), w = (p) => p.clone().applyMatrix4(unit.matrixWorld);
      pts.push(w(A), w(B)); for (const p of [A, B]) pts.push(w(p.clone().sub(t)), w(p.clone().add(t)));
      const l = label(`${frac(d.cubits)} cubit${d.cubits > 1 ? 's' : ''}  ·  ${(d.cubits * CUBITS[state.cubit].m).toFixed(2)} m`, mark[d.basis]); l.position.copy(w(A.clone().lerp(B, 0.5))); dims.add(l);
    }
    if (pts.length) { const l = new T.LineSegments(new T.BufferGeometry().setFromPoints(pts), lineMat); l.renderOrder = 29; l.raycast = () => {}; dims.add(l); }
  }
  function select(id) {
    halo.clear(); state.selected = id && root && findComponent(root, id) ? id : null;
    if (state.selected) {
      const comp = findComponent(root, id); comp.updateWorldMatrix(true, true);
      let tris = 0; comp.traverse((o) => { if (o.isMesh) tris += o.geometry.attributes.position.count * (o.count ?? 1); });
      haloMat.clippingPlanes = state.section ? [plane] : [];
      if (tris < 1.2e6) comp.traverse((o) => { if (!o.isMesh || !o.visible) return; const h = o.isInstancedMesh ? new T.InstancedMesh(o.geometry, haloMat, o.count) : new T.Mesh(o.geometry, haloMat); if (o.isInstancedMesh) h.instanceMatrix = o.instanceMatrix; h.matrixAutoUpdate = false; h.matrix.copy(o.matrixWorld); h.raycast = () => {}; h.renderOrder = 5; h.frustumCulled = false; halo.add(h); });
      haloAt = performance.now();
    }
    drawDims();
  }
  let haloAt = 0;

  // ---- Camera ---------------------------------------------------------------------------------
  let fly = null;
  const look = new T.Vector3(), walk = { yaw: 0, pitch: 0, keys: new Set(), mx: 0, my: 0, vel: new T.Vector3() };
  const eye = () => HUMAN_EYE / CUBITS[state.cubit].m;
  function boundsOf(id) {
    const g = findComponent(root, id), b = new T.Box3(); if (!g) return b;
    g.updateWorldMatrix(true, true);
    g.traverse((o) => { if (!o.isMesh) return; if (!o.geometry.boundingBox) o.geometry.computeBoundingBox(); b.union(box3.copy(o.isInstancedMesh ? o.boundingBox : o.geometry.boundingBox).applyMatrix4(o.matrixWorld)); });
    return b;
  }
  function viewFor(id) {
    const wide = Math.max(1, 1.15 / camera.aspect);
    if (id === 'overview') { const v = state.section ? SECTION_VIEW[state.structure] : OVERVIEW[state.structure]; const t = V3(v.target), p = V3(v.position).sub(t).multiplyScalar(wide).add(t); return { position: p, target: t }; }
    const v = VIEWS[id]; if (v) return { position: V3(v.position), target: V3(v.target) };
    const b = boundsOf(id), c = b.getCenter(new T.Vector3()), r = b.getSize(new T.Vector3()).length() / 2;
    return { position: c.clone().add(new T.Vector3(-0.55, 0.42, 0.85).normalize().multiplyScalar(Math.max(1.4, r * 2.3 * wide))), target: c };
  }
  function goTo({ position, target }, duration = 1700) {
    if (state.mode === 'walk') setMode('orbit', true);
    const p1 = position.isVector3 ? position.clone() : V3(position), t1 = target.isVector3 ? target.clone() : V3(target);
    return new Promise((done) => {
      fly?.done(); if (reduced || duration <= 0) { camera.position.copy(p1); controls.target.copy(t1); controls.update(); fly = null; done(); return; }
      const p0 = camera.position.clone(), t0 = controls.target.clone(), d = p0.distanceTo(p1);
      fly = { p0, p1, t0, t1, at: performance.now(), dur: duration, lift: Math.min(14, d * 0.1), done }; controls.enabled = false;
    });
  }
  const flyTo = (id, { duration = 1700 } = {}) => goTo(viewFor(id), duration);
  function setMode(mode, quiet) {
    if (mode === state.mode) return; state.mode = mode; walk.keys.clear(); walk.mx = walk.my = 0;
    if (mode === 'walk') {
      fly?.done(); fly = null; controls.enabled = false;
      camera.getWorldDirection(look); walk.yaw = Math.atan2(-look.x, -look.z); walk.pitch = 0;
      const out = Math.abs(camera.position.x) > 60 || Math.abs(camera.position.z) > 110 || camera.position.y > 14;
      if (out) { camera.position.set(0, 0, state.structure === 'tabernacle' ? 58 : 96); walk.yaw = 0; if (state.structure === 'temple') camera.position.set(14, 0, 96); }
      camera.position.y = floorAt(camera.position.x, camera.position.z) + eye();
    } else { camera.getWorldDirection(look); controls.target.copy(camera.position).addScaledVector(look, 6); controls.enabled = true; if (!quiet) controls.update(); }
    emit('mode', mode);
  }
  const blocked = (x, z) => collide.some(([x0, x1, z0, z1, layer]) => (layer === 9 || layer > state.peel) && x > x0 - 0.45 && x < x1 + 0.45 && z > z0 - 0.45 && z < z1 + 0.45);
  function stepWalk(dt) {
    const k = walk.keys, f = (k.has('w') || k.has('arrowup')) - (k.has('s') || k.has('arrowdown')) + walk.my, s = (k.has('d') || k.has('arrowright')) - (k.has('a') || k.has('arrowleft')) + walk.mx;
    const sp = (k.has('shift') ? 5.5 : 2.2) / CUBITS[state.cubit].m, sin = Math.sin(walk.yaw), cos = Math.cos(walk.yaw), n = Math.max(1, Math.hypot(f, s));
    look.set((-sin * f + cos * s) / n, 0, (-cos * f - sin * s) / n).multiplyScalar(sp); walk.vel.lerp(look, 1 - Math.exp(-dt * 9));
    const p = camera.position, stuck = blocked(p.x, p.z), nx = p.x + walk.vel.x * dt, nz = p.z + walk.vel.z * dt;
    if (stuck || !blocked(nx, p.z)) p.x = T.MathUtils.clamp(nx, -200, 200); if (stuck || !blocked(p.x, nz)) p.z = T.MathUtils.clamp(nz, -200, 200);
    p.y += (floorAt(p.x, p.z) + eye() - p.y) * (1 - Math.exp(-dt * 10));
    camera.rotation.set(walk.pitch, walk.yaw, 0, 'YXZ');
  }

  // ---- Input ----------------------------------------------------------------------------------
  const ray = new T.Raycaster(), ptr = new T.Vector2(); let down = null, hoverT = 0;
  function pick(x, y) {
    if (!root) return null; const r = canvas.getBoundingClientRect(); ptr.set(((x - r.left) / r.width) * 2 - 1, -((y - r.top) / r.height) * 2 + 1); ray.setFromCamera(ptr, camera);
    const hit = ray.intersectObject(root, true).find((h) => { for (let o = h.object; o; o = o.parent) if (!o.visible) return false; return !(h.object.userData.clipped && h.point.x < 0); });
    return hit ? componentOf(hit.object).userData.component : null;
  }
  canvas.style.touchAction = 'none';
  canvas.addEventListener('pointerdown', (e) => { down = { x: e.clientX, y: e.clientY, id: e.pointerId, t: performance.now(), moved: false }; if (fly) { fly.done(); fly = null; controls.enabled = state.mode === 'orbit'; } if (state.mode === 'walk') canvas.setPointerCapture?.(e.pointerId); clearTimeout(hoverT); emit('hover', null); });
  canvas.addEventListener('pointermove', (e) => {
    if (down && down.id === e.pointerId) { if (Math.hypot(e.clientX - down.x, e.clientY - down.y) > 6) down.moved = true; if (state.mode === 'walk') { walk.yaw += e.movementX * 0.0032; walk.pitch = T.MathUtils.clamp(walk.pitch + e.movementY * 0.0032, -1.35, 1.35); } return; }
    if (e.pointerType !== 'mouse') return; clearTimeout(hoverT); emit('hover', null); const { clientX: x, clientY: y } = e; hoverT = setTimeout(() => { const id = pick(x, y); emit('hover', id ? { id, x, y } : null); }, 140);
  });
  canvas.addEventListener('pointerup', (e) => { if (down && !down.moved && performance.now() - down.t < 500) emit('pick', pick(e.clientX, e.clientY)); down = null; });
  canvas.addEventListener('pointercancel', () => (down = null)); canvas.addEventListener('pointerleave', () => { clearTimeout(hoverT); emit('hover', null); });
  const typing = (e) => e.defaultPrevented || !!e.target?.closest?.('input,select,textarea,button,summary,[role=slider],[role=listbox],[role=option],[contenteditable=true]'), MOVE = ['w', 'a', 's', 'd', 'arrowup', 'arrowdown', 'arrowleft', 'arrowright', 'shift'];
  addEventListener('keydown', (e) => { const k = e.key.toLowerCase(); if (state.mode !== 'walk' || typing(e) || !MOVE.includes(k) || e.ctrlKey || e.metaKey) return; walk.keys.add(k); if (k.startsWith('arrow')) e.preventDefault(); });
  addEventListener('keyup', (e) => walk.keys.delete(e.key.toLowerCase())); addEventListener('blur', () => walk.keys.clear());

  // ---- Frame ----------------------------------------------------------------------------------
  let ratio = Math.min(devicePixelRatio || 1, 2), slow = 0, last = performance.now();
  function resize() { const w = canvas.clientWidth || innerWidth, h = canvas.clientHeight || innerHeight; renderer.setPixelRatio(ratio); renderer.setSize(w, h, false); camera.aspect = w / h; camera.fov = w < h ? 60 : 48; applyInsets(); camera.updateProjectionMatrix(); }
  let insets = { top: 0, right: 0, bottom: 0, left: 0 };
  function applyInsets() { const w = canvas.clientWidth || innerWidth, h = canvas.clientHeight || innerHeight, x = (insets.right - insets.left) / 2, y = (insets.bottom - insets.top) / 2; if (x || y) camera.setViewOffset(w, h, x, y, w, h); else camera.clearViewOffset(); }
  new ResizeObserver(resize).observe(canvas); resize();
  function frame(now) {
    const dt = Math.min(0.1, (now - last) / 1000); last = now;
    if (dt > 0.045 && !document.hidden) { if (++slow > 50 && ratio > 0.8) { ratio = Math.max(0.75, ratio * 0.8); slow = 0; resize(); } } else slow = Math.max(0, slow - 1);
    if (fly) { const k = Math.min(1, (now - fly.at) / fly.dur), e = ease(k); camera.position.lerpVectors(fly.p0, fly.p1, e); camera.position.y += Math.sin(k * Math.PI) * fly.lift; controls.target.lerpVectors(fly.t0, fly.t1, e); camera.lookAt(controls.target); if (k >= 1) { const f = fly; fly = null; controls.enabled = true; f.done(); } }
    else if (state.mode === 'walk') stepWalk(dt); else controls.update();
    const want = insideAmount(); if (Math.abs(want - inside) > 0.002) { inside += (want - inside) * (1 - Math.exp(-dt * 5)); applyInside(); }
    const fl = reduced ? 1 : 0.92 + 0.06 * Math.sin(now * 0.011) + 0.05 * Math.sin(now * 0.027 + 1.3), open = state.time === 'day' && want < 0.5 ? 0.35 : 1;
    mats.flame.emissiveIntensity = 1.7 * fl; for (const l of lampLights.children) l.intensity = l.userData.i * fl * open;
    for (const s of smokes) { const { o, h, r0, r1, speed, p, a } = s.userData, k = (p + (reduced ? 0 : now * 0.001 * speed)) % 1, r = r0 + (r1 - r0) * k; s.position.set(o[0] + Math.sin(a + k * 5) * r * 0.22, o[1] + k * h, o[2] + Math.cos(a * 1.3 + k * 4) * r * 0.22); s.scale.setScalar(r); }
    cloud.visible = inside < 0.5;
    haloMat.opacity = 0.1 + 0.22 * Math.max(0, 1 - (now - haloAt) / 1600);
    sky.position.copy(camera.position); renderer.render(scene, camera);
  }
  renderer.setAnimationLoop(frame);
  controls.addEventListener('change', () => emit('camera'));

  async function exportGLB(id) {
    const { GLTFExporter } = await import('three/addons/exporters/GLTFExporter.js');
    const src = id ? findComponent(root, id) : root, out = new T.Group(), k = CUBITS[state.cubit].m, im = new T.Matrix4();
    src.updateWorldMatrix(true, true); const inv = id ? src.matrixWorld.clone().invert() : new T.Matrix4();
    src.traverse((o) => { // bake instances: many viewers do not read the instancing extension
      if (!o.isMesh || ['tab.camp', 'tab.standards'].includes(componentOf(o).userData.component) && !id) return;
      const base = inv.clone().multiply(o.matrixWorld), mat = o.userData.base ?? o.material;
      for (let i = 0; i < (o.isInstancedMesh ? o.count : 1); i++) { const m = new T.Mesh(o.geometry, mat); m.name = o.name; m.matrixAutoUpdate = false; m.matrix.copy(base); if (o.isInstancedMesh) { o.getMatrixAt(i, im); m.matrix.multiply(im); } m.matrix.decompose(m.position, m.quaternion, m.scale); out.add(m); }
    });
    out.scale.setScalar(k); out.name = id ?? state.structure; const e = entries.get(id); out.userData = { cubitMetres: k, ...(e ? { id: e.id, name: e.name, evidence: e.evidence, refs: e.refs } : {}) };
    return new Blob([await new GLTFExporter().parseAsync(out, { binary: true, maxTextureSize: 1024 })], { type: 'model/gltf-binary' });
  }

  const setter = (k, f) => (v) => { state[k] = v; f(v); };
  return {
    state, load, select, flyTo, goTo, setMode, exportGLB,
    setMove(x, y) { walk.mx = x; walk.my = y; },
    setPeel: setter('peel', () => { applyMaterials(); select(state.selected); }),
    setSection: setter('section', (v) => { applyMaterials(); select(state.selected); if (v && state.mode === 'orbit' && !state.selected) flyTo('overview'); }),
    setTime: setter('time', applyTime),
    setCubit: setter('cubit', () => { applyCubit(); drawDims(); }),
    setEvidence: setter('evidence', applyMaterials),
    setDimensions: setter('dimensions', drawDims),
    setCamp: setter('camp', applyMaterials),
    on(e, f) { (handlers[e] ??= []).push(f); return () => (handlers[e] = handlers[e].filter((g) => g !== f)); },
    project(id) { const b = boundsOf(id), p = b.getCenter(new T.Vector3()).project(camera), r = canvas.getBoundingClientRect(); return { x: r.left + ((p.x + 1) / 2) * r.width, y: r.top + ((1 - p.y) / 2) * r.height, visible: p.z < 1 && Math.abs(p.x) < 1 && Math.abs(p.y) < 1 }; },
    get camera() { return { position: camera.position.toArray(), target: controls.target.toArray() }; },
    setInsets(v) { insets = { top: 0, right: 0, bottom: 0, left: 0, ...v }; applyInsets(); },
    evidenceColors: { stated: '#2f6db3', inferred: '#e9a63a', conjecture: '#ecebe6' },
    renderer,
  };
}
