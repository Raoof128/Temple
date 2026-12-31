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
import { createPhoto } from './photo.js';
import { createDresser } from './dress.js';
import { buildPeople, HEAD } from '../model/people.js';
import { createCity } from './city.js';
import { createCamp } from './camp.js';
import { createCrowd } from './crowd.js';
import STATIONS from '../../studio/stations.json';
import CAST from '../game/cast.json';

const HUMAN_EYE = 1.62; // metres
const ease = (t) => (t < 0.5 ? 4 * t ** 3 : 1 - (-2 * t + 2) ** 3 / 2);
const V3 = (a) => new T.Vector3(...a);

export async function createWorld(canvas, { components, base = './' }) {
  const entries = new Map(components.map((c) => [c.id, c]));
  const renderer = new T.WebGLRenderer({ canvas, antialias: true, powerPreference: 'high-performance' });
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = T.PCFShadowMap;
  renderer.shadowMap.autoUpdate = false;
  renderer.toneMapping = T.NeutralToneMapping;
  renderer.localClippingEnabled = true;
  const scene = new T.Scene(), camera = new T.PerspectiveCamera(48, 1, 0.12, 100000);
  const controls = new OrbitControls(camera, canvas);
  Object.assign(controls, { enableDamping: true, dampingFactor: 0.09, minDistance: 0.8, maxDistance: 420, maxPolarAngle: Math.PI * 0.497, zoomToCursor: true, rotateSpeed: 0.7 });

  const state = { structure: null, selected: null, mode: 'orbit', peel: 0, section: false, time: 'day', cubit: 'common', evidence: false, dimensions: true, camp: true, boards: 'plank', porch: 'house', station: null, people: true };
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
    day: { top: 0x2c66ad, mid: 0x86b4dc, low: 0xd9d2c0, sun: 0xfffaf0, sunI: 4.6, hemi: 0.5, env: 1.45, sky: 2, dir: [-62, 96, 74], stars: 0, exp: 1.25, fog: 0xc6ccd0 },
    dusk: { top: 0x2b3a68, mid: 0xb87a72, low: 0xf2b476, sun: 0xffb06a, sunI: 3.2, hemi: 0.45, env: 1.7, dir: [-48, 26, -96], stars: 0.35, exp: 1.25, fog: 0xc99a7c },
    night: { top: 0x070c1c, mid: 0x111b36, low: 0x26304c, sun: 0x9fb6e8, sunI: 0.55, hemi: 0.2, env: 0.9, dir: [58, 92, 40], stars: 1, exp: 1.25, fog: 0x182038 },
  };
  const skyU = { top: { value: new T.Color() }, mid: { value: new T.Color() }, low: { value: new T.Color() }, sunC: { value: new T.Color() }, sunD: { value: new T.Vector3(0, 1, 0) }, stars: { value: 0 }, pic: { value: null }, usePic: { value: 0 }, gain: { value: 1 } };
  const sky = new T.Mesh(new T.SphereGeometry(1300, 48, 24), new T.ShaderMaterial({ side: T.BackSide, depthWrite: false, fog: false, uniforms: skyU,
    vertexShader: 'varying vec3 d; void main(){ d = normalize(position); gl_Position = projectionMatrix * modelViewMatrix * vec4(position,1.); }',
    fragmentShader: `varying vec3 d; uniform vec3 top, mid, low, sunC, sunD; uniform float stars, usePic, gain; uniform sampler2D pic;
      float h3(vec3 p){ return fract(sin(dot(p, vec3(127.1,311.7,74.7))) * 43758.5453); }
      void main(){ vec3 n = normalize(d);
        if (usePic > .5) { gl_FragColor = vec4(textureLod(pic, vec2(atan(n.x, -n.z) * .15915494 + .5, asin(clamp(n.y, -1., 1.)) * .31830989 + .5), 0.).rgb, 1.); gl_FragColor.rgb *= gain / (1. + (gain - 1.) * gl_FragColor.rgb); // brighter, with white left white
        #include <colorspace_fragment>
        return; }
        float y = max(n.y, 0.); vec3 c = mix(low, mid, smoothstep(0., .22, y)); c = mix(c, top, smoothstep(.15, .8, y));
        float s = max(dot(n, normalize(sunD)), 0.); c += sunC * (pow(s, 900.) * 3. + pow(s, 40.) * .16 + pow(s, 6.) * .05);
        vec3 g = floor(n * 210.); float r = h3(g); vec3 f = fract(n * 210.) - .5; c += stars * step(.9965, r) * smoothstep(.42, 0., length(f)) * (.5 + r) * smoothstep(.02, .25, y);
        gl_FragColor = vec4(c, 1.); 
        #include <tonemapping_fragment>
        #include <colorspace_fragment>
      }` }));
  sky.renderOrder = -10; sky.scale.setScalar(70); scene.add(sky);
  const env = new T.Group(); scene.add(env);
  const noise = (x, z) => { let v = 0, a = 1, f = 0.0065; for (let i = 0; i < 5; i++) { v += a * Math.abs(Math.sin(x * f + i * 1.7 + Math.sin(z * f * 0.8 + i)) * Math.cos(z * f * 1.1 - i * 2.3)); a *= 0.5; f *= 2.07; } return v; };
  const land = new T.PlaneGeometry(2300, 2300, 230, 230).rotateX(-Math.PI / 2), lp = land.attributes.position;
  const flat = { tabernacle: 235, temple: 150 };
  const landMat = mats.sand.clone(); landMat.vertexColors = true; land.setAttribute('color', new T.BufferAttribute(new Float32Array(lp.count * 3), 3));
  const TINT = { tabernacle: [0xffffff, 0xd9b596, 0xa98d7c], temple: [0xe9e2c4, 0xa9a674, 0x8f8a62] };
  const ground = new T.Mesh(land, landMat); ground.receiveShadow = true; env.add(ground);
  const shapeLand = (s) => { for (let i = 0; i < lp.count; i++) { const x = lp.getX(i), z = lp.getZ(i), r = Math.hypot(x, z), k = T.MathUtils.smoothstep(r, flat[s], flat[s] + 330); lp.setY(i, (s === 'temple' ? -0.32 : -0.02) + k * noise(x, z) * (s === 'temple' ? 58 : 92) - (s === 'temple' ? T.MathUtils.smoothstep(r, 128, 230) * 26 : 0)); land.attributes.uv.setXY(i, x, z); } lp.needsUpdate = land.attributes.uv.needsUpdate = true; land.computeVertexNormals();
    const [a, b, d] = TINT[s].map((h) => new T.Color(h)), q = new T.Color(), nn = land.attributes.normal, col = land.attributes.color;
    for (let i = 0; i < lp.count; i++) { const h = T.MathUtils.smoothstep(lp.getY(i), 2, 60), steep = T.MathUtils.smoothstep(1 - nn.getY(i), 0.04, 0.3); q.copy(a).lerp(b, h).lerp(d, steep * 0.8); col.setXYZ(i, q.r, q.g, q.b); } col.needsUpdate = true; };

  const sun = new T.DirectionalLight(); sun.castShadow = true; sun.shadow.mapSize.set(4096, 4096); sun.shadow.bias = -0.0004; sun.shadow.normalBias = 0.06;
  scene.add(sun, sun.target);
  const hemi = new T.HemisphereLight(0xe6eeff, 0xc9b18c, 1); scene.add(hemi);
  const pmrem = new T.PMREMGenerator(renderer), envMaps = {};
  // Gold is only as good as what it reflects, so indoors it reflects the rendered view of the room it stands in.
  const ROOM = { tabernacle: (z) => (z > -20 ? 't-holy' : 't-most'), temple: (z) => (z > -40 ? 's-mid' : 's-debir') }, roomPics = {};
  function roomPhoto(id) {
    if (roomPics[id]) return roomPics[id].isTexture ? roomPics[id] : null; roomPics[id] = 'loading';
    new T.TextureLoader().loadAsync(`${base}photo/${id}-small.webp`).then((q) => { q.colorSpace = T.SRGBColorSpace; q.generateMipmaps = false; q.minFilter = T.LinearFilter; roomPics[id] = q; applyInside(true); dirty = true; }).catch(() => {}); return null;
  }
  const roomSphere = (pic) => new T.Mesh(new T.SphereGeometry(50, 64, 32), new T.ShaderMaterial({ side: T.BackSide, depthWrite: false, uniforms: { pic: { value: pic } },
    vertexShader: 'varying vec3 d; void main() { d = position; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }',
    // the picture stops at white: lamps and doorways get back the brightness it cut off, and the walls lose some of their colour, which the gold adds again
    fragmentShader: 'uniform sampler2D pic; varying vec3 d; void main() { vec3 n = normalize(d); vec3 c = textureLod(pic, vec2(atan(n.x, -n.z) * 0.15915494 + 0.5, asin(n.y) * 0.31830989 + 0.5), 0.0).rgb; float l = dot(c, vec3(0.2126, 0.7152, 0.0722)); gl_FragColor = vec4(mix(c, vec3(l), 0.3) * (0.55 + 2.4 * l * l), 1.0); }' }));
  function envFor(key) {
    if (envMaps[key]) return envMaps[key];
    const s = new T.Scene();
    if (roomPics[key]?.isTexture) { s.add(roomSphere(roomPics[key])); return (envMaps[key] = pmrem.fromScene(s, 0, 0.1, 200).texture); }
    if (key === 'inside') { // a dim gilded room with lamps along both sides, so gold has something warm to reflect
      s.add(new T.Mesh(new T.BoxGeometry(20, 14, 40), new T.MeshBasicMaterial({ color: 0x2c1a09, side: T.BackSide })));
      for (const x of [-7, 7]) for (let z = -16; z <= 16; z += 8) { const l = new T.Mesh(new T.SphereGeometry(0.9, 12, 8), new T.MeshBasicMaterial({ color: new T.Color(1, 0.62, 0.26).multiplyScalar(26) })); l.position.set(x, 0.5, z); s.add(l); }
      const f = new T.Mesh(new T.PlaneGeometry(20, 40).rotateX(-Math.PI / 2), new T.MeshBasicMaterial({ color: 0x6b4312 })); f.position.y = -6.9; s.add(f);
      const c = new T.Mesh(new T.PlaneGeometry(16, 34).rotateX(Math.PI / 2), new T.MeshBasicMaterial({ color: 0x7a5524 })); c.position.y = 6.9; s.add(c);
    } else {
      const k = sky.clone(); k.scale.setScalar(0.05); s.add(k);
      s.add(new T.Mesh(new T.CircleGeometry(60, 32).rotateX(-Math.PI / 2).translate(0, -2, 0), new T.MeshBasicMaterial({ color: new T.Color(TIMES[key].low).multiply(new T.Color(0xc4b094)).multiplyScalar(0.42) })));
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

  // A flame is glowing gas: thick in the middle, clear at the edge, yellow low down and orange at the tip.
  Object.assign(mats.flame, { transparent: true, depthWrite: false, blending: T.AdditiveBlending, side: T.FrontSide, opacity: 1 });
  mats.flame.onBeforeCompile = (s) => {
    s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nattribute float flameH; varying float vH;').replace('#include <begin_vertex>', '#include <begin_vertex>\nvH = flameH;');
    s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\nvarying float vH;').replace('#include <opaque_fragment>', `
      float thick = pow(abs(dot(normalize(vNormal), normalize(vViewPosition))), 1.7);
      vec3 fire = mix(vec3(1.0, 0.30, 0.04), vec3(1.0, 0.72, 0.30), thick * (1.0 - vH * 0.55));
      outgoingLight = fire * thick * (1.0 - vH * vH * 0.75) * smoothstep(0.0, 0.14, vH) * emissive.r * 0.6; diffuseColor.a = 1.0;
      #include <opaque_fragment>`);
  };
  const flameHeights = (geo) => { if (geo.attributes.flameH) return; geo.computeBoundingBox(); const { min, max } = geo.boundingBox, p = geo.attributes.position, h = new Float32Array(p.count); for (let i = 0; i < p.count; i++) h[i] = (p.getY(i) - min.y) / (max.y - min.y || 1); geo.setAttribute('flameH', new T.BufferAttribute(h, 1)); };
  let land3D = null; // measured skyline and ground, once it has loaded
  const dresser = createDresser({ mats, cut, base, anisotropy: renderer.capabilities.getMaxAnisotropy(), setting: (g, s) => { if (s !== state.structure) return; if (land3D) env.remove(land3D); land3D = g; env.add(g); ground.visible = false; showCity(); dirty = true; } });
  let root = null, collide = [], floorAt = () => 0;
  // ---- The city or the camp outside the court, and the people in it -------------------------
  const city = createCity({ base, anisotropy: renderer.capabilities.getMaxAnisotropy() }), crowd = createCrowd({ base, city, cubit: CUBITS.common.m }); const camp = createCamp({ base, anisotropy: renderer.capabilities.getMaxAnisotropy() }), campers = createCrowd({ base, city: camp, cubit: CUBITS.common.m }); scene.add(city.group, crowd.group, camp.group, campers.group);
  const PLACE = { temple: { land: city, folk: crowd }, tabernacle: { land: camp, folk: campers } }, here = () => PLACE[state.structure] ?? PLACE.tabernacle;
  const outside = (x, z) => here().land.ready && (state.structure === 'temple' ? z > 107 || Math.abs(x) > 65.5 : state.camp && (Math.abs(x) > 27 || Math.abs(z) > 53));
  const small = globalThis.matchMedia?.('(pointer: coarse)').matches || (navigator.hardwareConcurrency ?? 8) < 6;
  function showCity() {
    const { land, folk } = here(), on = state.mode !== 'photo' && (land === city || state.camp);
    for (const p of Object.values(PLACE)) { p.land.group.visible = p.land === land && on && land.ready; p.folk.group.visible = p.land.group.visible && state.people; }
    if (on && !land.ready) return land.load().then((j) => { if (j && land === here().land) showCity(); return folk.load(small ? 60 : 150); }).then((n) => { if (n && land === here().land) { showCity(); emit('city', n); } return land.ready; });
    if (land === camp) { if (camp.ready) pitchCamp(); return Promise.resolve(camp.ready); }
    if (land3D && city.ready && !land3D.userData.cleared) { land3D.userData.cleared = true; const a = new T.Matrix4(), at = new T.Vector3(), none = new T.Matrix4().makeScale(0, 0, 0); land3D.updateMatrixWorld(true); land3D.traverse((o) => { if (o.isMesh && !o.isInstancedMesh && /near/.test(o.material.name) && !o.geometry.userData.sunk) { o.geometry.userData.sunk = true; const P = o.geometry.attributes.position, back = o.matrixWorld.clone().invert(); for (let i = 0; i < P.count; i++) { at.fromBufferAttribute(P, i).applyMatrix4(o.matrixWorld); const k = at.z > 107 || at.x < -66 ? city.cover(at.x, at.z) : 0; if (!k) continue; at.y -= 2.4 * k; at.applyMatrix4(back); P.setXYZ(i, at.x, at.y, at.z); } P.needsUpdate = true; } if (!o.isInstancedMesh) return; for (let i = 0; i < o.count; i++) { o.getMatrixAt(i, a); at.setFromMatrixPosition(a).applyMatrix4(o.matrixWorld); if (city.holds(at.x, at.z)) o.setMatrixAt(i, none); } o.instanceMatrix.needsUpdate = true; }); } renderer.shadowMap.needsUpdate = true; return Promise.resolve(city.ready);
  }
  /** The built tents and standards stand in for the plain ones, and stones and bushes make room for them. */
  function pitchCamp() {
    let fresh = false; root?.traverse((o) => { if (!o.isMesh || o.userData.replaced) return; const c = o.parent?.userData.component; if ((c === 'tab.camp' && o.userData.part === 'tent') || c === 'tab.standards') { o.userData.replaced = true; o.visible = false; fresh = true; } });
    if (land3D && !land3D.userData.cleared) { land3D.userData.cleared = fresh = true; const a = new T.Matrix4(), at = new T.Vector3(), none = new T.Matrix4().makeScale(0, 0, 0); land3D.updateMatrixWorld(true); land3D.traverse((o) => { if (!o.isInstancedMesh) return; for (let i = 0; i < o.count; i++) { o.getMatrixAt(i, a); at.setFromMatrixPosition(a).applyMatrix4(o.matrixWorld); if (camp.holds(at.x, at.z)) o.setMatrixAt(i, none); } o.instanceMatrix.needsUpdate = true; }); }
    if (fresh) { renderer.shadowMap.needsUpdate = true; dirty = true; }
  }
  const box3 = new T.Box3();

  const componentOf = (o) => { while (o && !o.userData.component) o = o.parent; return o; };
  const peelNow = () => (state.mode === 'photo' ? station()?.removed ?? 0 : state.peel);
  function applyMaterials() {
    root?.traverse((o) => {
      if (!o.isMesh) return;
      const comp = componentOf(o), id = comp.userData.component, clipped = state.section && state.mode !== 'photo' && (o.userData.layer > 0 || id === 'tab.pins');
      const base = (o.userData.base ??= o.material); if (base === mats.flame) flameHeights(o.geometry);
      const e = entries.get(id)?.evidence;
      o.material = state.evidence && e && base !== mats.flame ? (clipped ? evCut : ev)[e] : clipped ? cut.get(base) : base;
      o.userData.clipped = clipped;
      const L = o.userData.layer;
      o.visible = !(L > 0 && L <= peelNow()) && !o.userData.replaced;
    });
    if (root) for (const id of ['tab.camp', 'tab.standards']) { const g = findComponent(root, id); if (g) g.visible = state.camp; }
    const folk = root?.getObjectByName('people'); if (folk) folk.visible = state.people;
    renderer.shadowMap.needsUpdate = state.mode !== 'photo'; dirty = true;
  }
  function applyCubit() {
    const k = CUBITS.common.m / CUBITS[state.cubit].m;
    for (const id of ['tab.priest', 'tmp.priest']) { const g = root && findComponent(root, id); if (g) g.scale.setScalar(k); }
    renderer.shadowMap.needsUpdate = true;
  }
  let inside = 0;
  const skyPics = {}; // photographed skies, already tone mapped; the painted sky shows until they arrive
  function skyPhoto(time) {
    const t = skyPics[time]; skyU.usePic.value = t?.isTexture ? 1 : 0; if (t?.isTexture) { skyU.pic.value = t; return; } if (t) return; skyPics[time] = 'loading';
    new T.TextureLoader().loadAsync(`${base}assets/sky_${time}.webp`).then((q) => { q.colorSpace = T.SRGBColorSpace; q.generateMipmaps = false; q.minFilter = T.LinearFilter; q.wrapS = T.RepeatWrapping; skyPics[time] = q; if (state.time === time) { delete envMaps[time]; applyTime(); dirty = true; } }).catch(() => {});
  }
  function applyTime() {
    const t = TIMES[state.time];
    skyU.top.value.set(t.top); skyU.mid.value.set(t.mid); skyU.low.value.set(t.low); skyU.sunC.value.set(t.sun); skyU.sunD.value.set(...t.dir); skyU.stars.value = t.stars; skyU.gain.value = t.sky ?? 1; skyPhoto(state.time);
    sun.color.set(t.sun); sun.intensity = t.sunI;
    scene.fog = new T.Fog(t.fog, 260, 1150);
    cloudMat.color.set(state.time === 'night' ? 0xff9a3c : state.time === 'dusk' ? 0xffdcc0 : 0xffffff);
    cloudMat.blending = state.time === 'night' ? T.AdditiveBlending : T.NormalBlending; cloudMat.opacity = state.time === 'night' ? 0.42 : 0.6; cloudMat.needsUpdate = true;
    city.setTime(state.time); camp.setTime(state.time); fitSun(); applyInside(true);
  }
  function fitSun() {
    const t = TIMES[state.time], tab = state.structure === 'tabernacle', c = tab ? [0, 0, 0] : [0, 6, 8], R = tab ? 72 : 122;
    sun.target.position.set(...c); sun.position.set(...c).add(V3(t.dir).normalize().multiplyScalar(260));
    Object.assign(sun.shadow.camera, { left: -R, right: R, top: R, bottom: -R, near: 60, far: 460 }); sun.shadow.camera.updateProjectionMatrix(); renderer.shadowMap.needsUpdate = true;
  }
  // In the streets the sun's shadows are drawn round the visitor, again for every picture, because the people move.
  const sunX = new T.Vector3(), sunY = new T.Vector3(), sunZ = new T.Vector3(); let following = false, beat = 0;
  const grain = (n) => { sun.shadow.mapSize.set(n, n); sun.shadow.map?.dispose(); sun.shadow.map = null; };
  function followSun() {
    const on = state.mode === 'walk' && here().folk.group.visible && inside < 0.5; if (!on) { if (following) { following = false; grain(4096); fitSun(); } return; } if (!following) { following = true; grain(2048); }
    const R = 46, step = (2 * R) / sun.shadow.mapSize.x, p = camera.position, d = sunZ.fromArray(TIMES[state.time].dir).normalize(); camera.getWorldDirection(look); look.y = 0; look.normalize().multiplyScalar(26).add(p); look.y -= 3;
    sunX.set(0, 1, 0).cross(d).normalize(); sunY.crossVectors(d, sunX); const a = look.dot(sunX), b = look.dot(sunY); look.addScaledVector(sunX, Math.round(a / step) * step - a).addScaledVector(sunY, Math.round(b / step) * step - b); // whole steps, so that edges do not shimmer
    sun.target.position.copy(look); sun.position.copy(look).addScaledVector(d, 260); sun.target.updateMatrixWorld(); Object.assign(sun.shadow.camera, { left: -R, right: R, top: R, bottom: -R, near: 60, far: 460 }); sun.shadow.camera.updateProjectionMatrix(); renderer.shadowMap.needsUpdate = (beat ^= 1) === 1; // every second picture is enough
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
  // (photo mode ignores all of this: its light is already in the render)
  function applyInside(force) {
    const t = TIMES[state.time], k = inside;
    const id = k > 0.5 && ROOM[state.structure](camera.position.z), key = id ? (roomPhoto(id) ? id : 'inside') : state.time;
    if (force || key !== envKey) { envKey = key; scene.environment = envFor(key); }
    scene.environmentIntensity = k > 0.5 ? T.MathUtils.lerp(0.7, 1.0, k) : t.env * (1 - k * 0.6);
    hemi.intensity = t.hemi * (1 - k * 0.95);
    renderer.toneMappingExposure = T.MathUtils.lerp(t.exp, 0.8, k);
  }

  let loadToken = null;
  // ---- Loading ------------------------------------------------------------------------------
  async function load(structure, opts = {}) {
    Object.assign(state, { structure, boards: opts.boards ?? state.boards, porch: opts.porch ?? state.porch });
    select(null);
    if (root) { scene.remove(root); root.traverse((o) => { if (o.isMesh) o.geometry.dispose(); if (o.isInstancedMesh) o.dispose(); }); }
    root = (structure === 'tabernacle' ? buildTabernacle(mats, { boards: state.boards }) : buildTemple(mats, { porch: state.porch })).root;
    const folk = buildPeople(mats, CAST[structure], STATIONS[structure]); root.add(folk); root.updateMatrixWorld(true);
    scene.add(root);
    const token = (loadToken = {}); dresser.dress(root, structure, state).then((n) => { if (n && token === loadToken) { applyMaterials(); drawHalo(); emit('dressed', n); } }).catch((e) => console.warn('assets', e));
    root.traverse((o) => { if (o.isInstancedMesh) { o.computeBoundingBox(); o.computeBoundingSphere(); } if (o.isMesh) { o.geometry.computeBoundingSphere(); if (componentOf(o).userData.component === 'tab.camp') o.castShadow = false; } });
    if (land3D) { env.remove(land3D); land3D = null; } ground.visible = true; shapeLand(structure);
    lampLights.clear();
    for (const [x, y, z, i, d] of LAMPS[structure]) { const l = new T.PointLight(0xffd2a0, i, d, 1.6); l.position.set(x, y, z); l.userData.i = i; lampLights.add(l); }
    cloud.clear(); smokes.length = 0;
    if (structure === 'tabernacle') { puffs(46, cloudMat, [0, 13, -25], 74, 9, 26, 0.012); puffs(14, smokeMat, [0, 4.6, 27], 26, 2, 11, 0.05); } else puffs(22, smokeMat, [0, 14, 62], 60, 5, 24, 0.03);
    const wallsT = (t) => [[4.95, 5.7 + t, -30.6, 0.1, 5], [-5.7 - t, -4.95, -30.6, 0.1, 5], [-5.6, 5.6, -31 - t, -29.95, 5], [24.6, 25.4, -50, 50, 9], [-25.4, -24.6, -50, 50, 9], [-25, 25, -50.4, -49.6, 9], [10, 25, 49.6, 50.4, 9], [-25, -10, 49.6, 50.4, 9], [-2.9, 2.9, 24.1, 29.9, 9], [-1.5, 1.5, -26.2, -23.9, 9], [-0.8, 0.8, -18.3, -16.9, 9], [2.3, 3.5, -15.7, -13.3, 9], [-3.4, -2.4, -16, -13, 9], [-2.7, -0.3, 8.8, 11.2, 9]];
    const wallsS = [[10, 26, -76, 6, 4], [-26, -10, -76, 6, 4], [-26, 26, -76, -60, 4], [2.5, 10, 0, 6, 4], [-10, -2.5, 0, 6, 4], [2, 10, -40.4, -39.4, 5], [-10, -2, -40.4, -39.4, 5], [10, 13, 6, 17.5, 4], [-13, -10, 6, 17.5, 4], [7, 13, 16, 17.5, 4], [-13, -7, 16, 17.5, 4], [-10.2, 10.2, 51.8, 72.2, 9], [-7.4, -3.4, 18.5, 22.5, 9], [3.4, 7.4, 18.5, 22.5, 9], [-62, -7, 104, 107, 9], [7, 62, 104, 107, 9], [62, 65, -99, 107, 9], [-65, -62, -99, 107, 9], [-62, 62, -99, -96, 9], [-1.4, 1.4, -52, -50, 9], [-0.7, 0.7, -37.5, -36, 9]];
    collide = structure === 'tabernacle' ? wallsT(state.boards === 'cubit' ? 1 : 0.3) : wallsS;
    floorAt = structure === 'tabernacle' ? () => 0 : (x, z) => (Math.abs(x) <= 28 && z <= 8 && z >= -78) || (Math.abs(x) <= 16 && z <= 26 && z > 0) ? PODIUM : Math.abs(x) <= 8 && z > 26 && z < 32 ? PODIUM * (1 - (z - 26) / 6) : 0;
    applyMaterials(); applyCubit(); applyTime(); showCity();
    emit('loaded', structure);
  }

  // ---- Selection and dimension lines ----------------------------------------------------------
  const over = new T.Scene(), halo = new T.Group(), dims = new T.Group(), marks = new T.Group(); over.add(halo, dims, marks); // drawn after the world, against its depth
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
  // Drawn again when the detailed copies arrive, or the outline of the plain part would stay round the new one.
  function drawHalo() {
    halo.clear();
    if (state.selected) {
      const comp = findComponent(root, state.selected); comp.updateWorldMatrix(true, true);
      let tris = 0; comp.traverse((o) => { if (o.isMesh) tris += o.geometry.attributes.position.count * (o.count ?? 1); });
      haloMat.clippingPlanes = state.section ? [plane] : [];
      if (tris < 1.2e6) comp.traverse((o) => { if (!o.isMesh || !o.visible) return; const h = o.isInstancedMesh ? new T.InstancedMesh(o.geometry, haloMat, o.count) : new T.Mesh(o.geometry, haloMat); if (o.isInstancedMesh) h.instanceMatrix = o.instanceMatrix; h.matrixAutoUpdate = false; h.matrix.copy(o.matrixWorld); h.raycast = () => {}; h.renderOrder = 5; h.frustumCulled = false; halo.add(h); });
    }
  }
  function select(id) {
    dirty = true;
    state.selected = id && root && findComponent(root, id) ? id : null;
    drawHalo(); if (state.selected) haloAt = performance.now();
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
    if (state.mode !== 'orbit') setMode('orbit', true);
    const p1 = position.isVector3 ? position.clone() : V3(position), t1 = target.isVector3 ? target.clone() : V3(target);
    return new Promise((done) => {
      fly?.done(); if (reduced || duration <= 0) { camera.position.copy(p1); controls.target.copy(t1); controls.update(); fly = null; done(); return; }
      const p0 = camera.position.clone(), t0 = controls.target.clone(), d = p0.distanceTo(p1);
      fly = { p0, p1, t0, t1, at: performance.now(), dur: duration, lift: Math.min(14, d * 0.1), done }; controls.enabled = false;
    });
  }
  const flyTo = (id, { duration = 1700 } = {}) => (state.mode === 'photo' ? photoOf(id, duration) : goTo(viewFor(id), duration));
  function setMode(mode, quiet) {
    if (mode === state.mode) return;
    if (mode === 'photo') { const p = camera.position, near = stations().map((s) => [V3(s.position).distanceTo(p), s]).sort((a, b) => a[0] - b[0])[0]?.[1]; if (near) (state.selected ? photoOf(state.selected, 0) : goStation(near.id)); return; }
    const from = state.mode; state.mode = mode; walk.keys.clear(); walk.mx = walk.my = 0;
    if (from === 'photo') { hopToken++; hop = null; state.station = null; photo.key = null; photo.drop(); setFov(baseFov()); applyMaterials(); applyTime(); marks.clear(); drawDims(); }
    if (mode === 'walk') {
      fly?.done(); fly = null; controls.enabled = false;
      camera.getWorldDirection(look); if (from !== 'photo') walk.yaw = Math.atan2(-look.x, -look.z); walk.pitch = 0;
      const p0 = camera.position, h0 = outside(p0.x, p0.z) ? here().land.height(p0.x, p0.z) : null, street = h0 != null && p0.y - h0 < 12 && !here().land.blocked(p0.x, p0.z);
      const out = !street && (Math.abs(camera.position.x) > 60 || Math.abs(camera.position.z) > 110 || camera.position.y > 14);
      if (out) { camera.position.set(0, 0, state.structure === 'tabernacle' ? 58 : 96); walk.yaw = 0; if (state.structure === 'temple') camera.position.set(14, 0, 96); }
      camera.position.y = stand(camera.position.x, camera.position.z) + eye();
    } else { camera.getWorldDirection(look); controls.target.copy(camera.position).addScaledVector(look, 6); controls.enabled = true; if (!quiet) controls.update(); }
    showCity(); emit('mode', mode);
  }
  const stand = (x, z) => (outside(x, z) ? here().land.height(x, z) ?? 0 : floorAt(x, z));
  /** Put the visitor in the street or in the camp, `along` cubits from the gate of the court, looking towards it or away. */
  async function visitCity({ along = 250, look: way = 'temple', camp: tents = false } = {}) {
    if (state.structure !== (tents ? 'tabernacle' : 'temple')) return false; if (tents && !state.camp) { state.camp = true; applyMaterials(); } const { land, folk } = here(); if (!(await showCity()) && !land.ready) return false; if (state.mode !== 'walk') setMode('walk');
    const L = land.info.line, step = Math.hypot(L[1][0] - L[0][0], L[1][1] - L[0][1]), at = (k) => L[T.MathUtils.clamp(Math.round(k), 0, L.length - 1)];
    for (const t of [0, 6, -6, 12, -12, 18, -18, 24]) { const [x, z] = at((along + t) / step); if (!land.info.posts.some((q) => Math.hypot(q[0] - x, q[1] - z) < 5.5)) { along += t; break; } } // not in the middle of someone's talk
    const i = along / step, a = at(i), b = way === 'house' ? [0, -20] : at(way === 'temple' ? i - 5 : i + 5);
    folk.clear(a[0], a[1], 5); camera.position.set(a[0], stand(...a) + eye(), a[1]); walk.yaw = Math.atan2(a[0] - b[0], a[1] - b[1]); walk.pitch = 0; walk.vel.set(0, 0, 0); dirty = true; return true;
  }
  const blocked = (x, z) => (outside(x, z) ? here().land.height(x, z) == null || here().land.blocked(x, z, 0.55) : false) || collide.some(([x0, x1, z0, z1, layer]) => (layer === 9 || layer > state.peel) && x > x0 - 0.45 && x < x1 + 0.45 && z > z0 - 0.45 && z < z1 + 0.45);
  function stepWalk(dt) {
    const k = walk.keys, f = (k.has('w') || k.has('arrowup')) - (k.has('s') || k.has('arrowdown')) + walk.my, s = (k.has('d') || k.has('arrowright')) - (k.has('a') || k.has('arrowleft')) + walk.mx;
    const sp = (k.has('shift') ? 5.5 : 2.2) / CUBITS[state.cubit].m, sin = Math.sin(walk.yaw), cos = Math.cos(walk.yaw), n = Math.max(1, Math.hypot(f, s));
    look.set((-sin * f + cos * s) / n, 0, (-cos * f - sin * s) / n).multiplyScalar(sp); walk.vel.lerp(look, 1 - Math.exp(-dt * 9));
    const p = camera.position, stuck = blocked(p.x, p.z), nx = p.x + walk.vel.x * dt, nz = p.z + walk.vel.z * dt;
    if (stuck || !blocked(nx, p.z)) p.x = T.MathUtils.clamp(nx, state.structure === 'temple' ? -425 : -240, state.structure === 'temple' ? 200 : 240); if (stuck || !blocked(p.x, nz)) p.z = T.MathUtils.clamp(nz, state.structure === 'temple' ? -200 : -240, state.structure === 'temple' ? 262 : 240);
    p.y += (stand(p.x, p.z) + eye() - p.y) * (1 - Math.exp(-dt * 10));
    camera.rotation.set(walk.pitch, walk.yaw, 0, 'YXZ');
  }

  // ---- Photo mode: stand at a path-traced panorama ------------------------------------------
  const photo = createPhoto(renderer, `${base}photo/`);
  let patches = {}; // station -> person -> { box, poses } from photo/poses.json
  let large = new Set(); // pictures that also exist at 8192 x 4096, from photo/large.json
  const roomy = photo.limit >= 8192 && !globalThis.matchMedia?.('(pointer: coarse)').matches && (navigator.deviceMemory ?? 8) >= 8 && !navigator.connection?.saveData; // phones and small computers keep the usual size
  let shots = {}; // station id -> times rendered, from photo/index.json
  try { const q = await fetch(`${base}photo/index.json`); if (q.ok) shots = await q.json(); const z = await fetch(`${base}photo/poses.json`); if (z.ok) patches = await z.json(); const l = await fetch(`${base}photo/large.json`); if (l.ok) large = new Set(await l.json()); } catch { /* no panoramas in this build */ }
  const stations = (s = state.structure) => (STATIONS[s] ?? []).filter((t) => shots[t.id]);
  const station = (id = state.station) => stations().find((t) => t.id === id);
  const shotKey = (id) => (state.time !== 'day' && shots[id]?.includes(state.time) ? `${id}-${state.time}` : id);
  let hop = null, fov = 62, dirty = true, hopToken = 0;
  const baseFov = () => (camera.aspect < 1 ? 60 : 48);
  const setFov = (v) => { camera.fov = v; camera.updateProjectionMatrix(); dirty = true; };
  const aim = (from, to) => { const d = V3(to).sub(V3(from)); return { yaw: Math.atan2(-d.x, -d.z), pitch: Math.atan2(d.y, Math.hypot(d.x, d.z)) }; };
  const nearestTurn = (a, b) => b + Math.round((a - b) / (2 * Math.PI)) * 2 * Math.PI;
  function drawMarks() {
    marks.clear(); if (state.mode !== 'photo') return;
    for (const s of stations()) {
      if (s.id === state.station) continue; const high = s.position[1] > 12;
      const m = new T.Mesh(high ? MARK.high : MARK.floor, MARK.mat); m.position.set(s.position[0], high ? s.position[1] : s.position[1] - 3.55, s.position[2]); m.userData.station = s.id; m.renderOrder = 8; marks.add(m);
    }
  }
  const MARK = { floor: new T.RingGeometry(0.42, 0.6, 40).rotateX(-Math.PI / 2), high: new T.OctahedronGeometry(1.4), mat: new T.MeshBasicMaterial({ color: 0xffffff, transparent: true, opacity: 0.85, side: T.DoubleSide, depthWrite: false, toneMapped: false }) };
  async function goStation(id, { look = null, zoom = 62, duration = 1500 } = {}) {
    const s = station(id); if (!s) return false; if (person(state.selected)) select(null);
    const mine = ++hopToken, was = state.mode === 'photo', key = shotKey(id), to = aim(s.position, look ?? s.look);
    if (was && state.station === id && photo.key === key) { turnTo(to, zoom); return true; }
    let tex = await photo.texture(key, false).catch(() => null) ?? await photo.texture(key); if (mine !== hopToken) return false;
    const u = photo.uniforms, quick = reduced || !was || duration <= 0;
    if (!was) { walk.yaw = to.yaw; walk.pitch = to.pitch; fly?.done(); fly = null; controls.enabled = false; state.mode = 'photo'; showCity(); }
    const from = { p: camera.position.clone(), yaw: walk.yaw, pitch: walk.pitch, fov };
    u.mapB.value = tex; u.eyeB.value.set(...s.position); u.mixAB.value = 0; state.station = id; photo.key = key;
    photo.poses.reset(); poseNow.clear(); applyMaterials(); drawMarks(); emit('station', s); if (!was) emit('mode', 'photo');
    const settle = () => { u.mapA.value = u.mapB.value; u.eyeA.value.copy(u.eyeB.value); u.mixAB.value = 0; };
    if (quick) { hop = null; walk.yaw = to.yaw; walk.pitch = to.pitch; camera.position.set(...s.position); settle(); fov = zoom; setFov(fov); }
    else await new Promise((done) => { hop = { from, p: V3(s.position), yaw: nearestTurn(walk.yaw, to.yaw), pitch: to.pitch, fov: zoom, at: performance.now(), dur: Math.min(2600, duration * (0.6 + from.p.distanceTo(V3(s.position)) / 60)), blend: true, done: () => { settle(); done(); } }; });
    if (mine !== hopToken) return true; drawDims(); dirty = true; if (!state.people) hidePeople(true);
    const put = (tex) => { if (photo.key !== key || state.mode !== 'photo') return false; (hop?.blend ? u.mapB : u.mapA).value = tex; dirty = true; return true; };
    photo.texture(key).then(async (full) => { if (!put(full)) return; emit('sharp', id); if (!roomy || !large.has(key)) return; await new Promise((r) => setTimeout(r, 400)); if (photo.key === key && put(await photo.texture(key, 'large'))) emit('sharper', id); }).catch(() => {});
    for (const n of stations().filter((t) => t.id !== id).sort((a, b) => V3(a.position).distanceTo(V3(s.position)) - V3(b.position).distanceTo(V3(s.position))).slice(0, 3)) photo.texture(shotKey(n.id), false).catch(() => {});
    return true;
  }
  function turnTo(to, zoom = fov) { hop = { from: { p: camera.position.clone(), yaw: walk.yaw, pitch: walk.pitch, fov }, p: camera.position.clone(), yaw: nearestTurn(walk.yaw, to.yaw), pitch: to.pitch, fov: zoom, at: performance.now(), dur: reduced ? 1 : 900, done() {} }; }
  function stepPhoto(now, dt) {
    if (hop) { const h = hop, k = Math.min(1, (now - h.at) / h.dur), e = ease(k); camera.position.lerpVectors(h.from.p, h.p, e); walk.yaw = h.from.yaw + (nearestTurn(h.from.yaw, h.yaw) - h.from.yaw + 0) * e; walk.pitch = h.from.pitch + (h.pitch - h.from.pitch) * e; fov = h.from.fov + (h.fov - h.from.fov) * e; if (h.blend) photo.uniforms.mixAB.value = T.MathUtils.smoothstep(k, 0.12, 0.88); setFov(fov); if (k >= 1) { hop = null; h.done(); } }
    else { const k = walk.keys, tx = (k.has('arrowleft') || k.has('a') ? 1 : 0) - (k.has('arrowright') || k.has('d') ? 1 : 0); if (tx || walk.mx || walk.my) { walk.yaw += (tx - walk.mx) * dt * 1.3; walk.pitch = T.MathUtils.clamp(walk.pitch + walk.my * dt, -1.45, 1.45); dirty = true; } }
    if (camera.rotation.y !== walk.yaw || camera.rotation.x !== walk.pitch) { camera.rotation.set(walk.pitch, walk.yaw, 0, 'YXZ'); dirty = true; emit('camera'); }
  }
  function hopAhead(sign) { // the next standing point in the direction you face
    const f = new T.Vector3(-Math.sin(walk.yaw), 0, -Math.cos(walk.yaw)).multiplyScalar(sign), here = camera.position; let best = null, score = 0.55;
    for (const s of stations()) { if (s.id === state.station || (s.position[1] > 12) !== (here.y > 12)) continue; const d = V3(s.position).sub(here); d.y = 0; const L = d.length(), c = d.normalize().dot(f) - L / 160; if (c > score) { score = c; best = s; } }
    if (best) goStation(best.id, { look: V3(best.position).addScaledVector(new T.Vector3(-Math.sin(walk.yaw), Math.tan(walk.pitch), -Math.cos(walk.yaw)), 10).toArray() });
  }
  // ---- People ----
  const poseNow = new Map(); let talkT = 0;
  const people = () => CAST[state.structure] ?? [], person = (id) => people().find((p) => p.id === id);
  const laid = (id, pose) => { const p = patches[state.station]?.[id]; if (state.mode !== 'photo' || !p) return false; if (!p.poses.includes(pose) || shotKey(state.station) !== state.station) { photo.poses.clear(`${state.station}-${id.slice(4)}`); return false; } photo.poses.show(`${state.station}-${id.slice(4)}~${pose}`, p.box).then(() => (dirty = true)); return true; };
  const hidePeople = (off) => { for (const id of Object.keys(patches[state.station] ?? {})) laid(id, off ? 'none' : 'idle'); };
  function setPose(id, pose) { if (!person(id)) return; poseNow.clear(); if (pose !== 'idle') poseNow.set(id, pose); laid(id, pose); talkT = performance.now() + 700; dirty = true; }
  function stepPeople(now, dt) {
    if (photo.poses.step(dt)) dirty = true;
    for (const [id, pose] of poseNow) {
      if (pose === 'talk' && now > talkT && !reduced) { const p = poseNow.beat = !poseNow.beat; laid(id, p ? 'idle' : 'talk'); talkT = now + (p ? 260 : 620) + Math.random() * 520; }
      const g = root && state.mode !== 'photo' && findComponent(root, id); if (g && !reduced) g.rotation.z = Math.sin(now * (pose === 'talk' ? 0.006 : 0.014)) * (pose === 'talk' ? 0.018 : 0.045);
    }
    if (root && state.mode !== 'photo') for (const p of people()) if (!poseNow.has(p.id)) { const g = findComponent(root, p.id); if (g?.rotation.z) g.rotation.z = 0; }
  }
  const HEADROOM = 0.64; // cubits from the eyes to the top of the picture: the cord on the Porter's head cloth is 0.56 up, and some air
  async function focusPerson(id, { duration = 1200 } = {}) {
    const p = person(id); if (!p) return false; const face = [p.at[0], p.at[1] + HEAD - 0.32, p.at[2]], s = station(p.station);
    if (s && state.mode === 'photo') { // above a tall sheet only a strip of the picture shows: it must still hold the head, so look higher and wider
      const h = canvas.clientHeight || innerHeight, open = T.MathUtils.clamp(1 - (insets.top + insets.bottom) / h, 0.15, 1), d = V3(face).distanceTo(V3(s.position)), usual = 2 * Math.atan(1.15 / d) / Math.min(1, camera.aspect * 1.3);
      const half = Math.max(HEADROOM + 0.12, d * Math.tan(usual / 2) * open), zoom = T.MathUtils.clamp(T.MathUtils.radToDeg(2 * Math.atan(half / open / d)), 16, 75); face[1] = p.at[1] + HEAD - Math.min(0.32, half - HEADROOM);
      return goStation(p.station, { look: face, zoom, duration });
    }
    const from = STATIONS[state.structure].find((q) => q.id === p.station).position, dir = V3(from).sub(V3(face)).normalize(); await goTo({ position: V3(face).addScaledVector(dir, 3.4), target: face }, duration); return true;
  }
  const wideShot = () => { const s = station(); return s ? goStation(s.id, {}) : null; };

  // ---- The cloud that fills the house (Exodus 40:34, 1 Kings 8:10) ----
  const veil = new T.Mesh(new T.PlaneGeometry(2, 2), new T.ShaderMaterial({ transparent: true, depthTest: false, depthWrite: false, toneMapped: false, uniforms: { k: { value: 0 }, t: { value: 0 }, a: { value: 1 } },
    vertexShader: 'varying vec2 u; void main(){ u = uv; gl_Position = vec4(position.xy, 0., 1.); }',
    fragmentShader: `varying vec2 u; uniform float k, t, a; float h(vec2 p){ return fract(sin(dot(p, vec2(41.3, 289.1))) * 43758.5453); }
      float n(vec2 p){ vec2 i = floor(p), f = fract(p); f = f*f*(3.-2.*f); return mix(mix(h(i), h(i+vec2(1,0)), f.x), mix(h(i+vec2(0,1)), h(i+vec2(1,1)), f.x), f.y); }
      float fbm(vec2 p){ float v = 0., q = .5; for (int i = 0; i < 5; i++) { v += q * n(p); p = p * 2.03 + 7.1; q *= .5; } return v; }
      void main(){ vec2 p = vec2(u.x * a, u.y) * 2.4; float w = fbm(p + vec2(t * .05, -t * .035) + fbm(p * 1.3 - t * .03) * 1.4);
        float o = smoothstep(1. - k * 1.25, 1.35 - k * 1.1, w * .75 + (1. - abs(u.y - .45)) * .45); vec3 c = mix(vec3(.80, .77, .73), vec3(1., .985, .95), w); gl_FragColor = vec4(c, max(o * min(1., k * 1.6), smoothstep(.8, 1., k))); }` }));
  veil.frustumCulled = false; veil.renderOrder = 60; veil.visible = false; over.add(veil);
  let cloudTo = 0;

  function photoOf(id, duration) {
    if (id === 'overview') return goStation(stations().find((s) => s.position[1] > 12 && !s.removed)?.id ?? stations()[0]?.id, { duration });
    let sid = STATIONS.best[id]; if (!station(sid)) sid = stations().map((s) => [boundsOf(id).distanceToPoint(V3(s.position)), s.id]).sort((a, b) => a[0] - b[0])[0]?.[1];
    const s = station(sid); if (!s) return false;
    const g = findComponent(root, id), eyeAt = V3(s.position), units = g.children.filter((c) => c.userData.unit); let b = boundsOf(id);
    if (units.length) b = units.map((u) => new T.Box3().setFromObject(u)).sort((x, y) => x.distanceToPoint(eyeAt) - y.distanceToPoint(eyeAt))[0];
    if (b.containsPoint(eyeAt) || b.distanceToPoint(eyeAt) < 0.4) return goStation(sid, { duration });
    const c = b.getCenter(new T.Vector3()), r = b.getSize(new T.Vector3()).length() / 2, angle = 2 * Math.atan(r / Math.max(0.5, c.distanceTo(eyeAt)));
    return goStation(sid, { look: c.toArray(), zoom: T.MathUtils.clamp(T.MathUtils.radToDeg(angle) * 1.25 / Math.min(1, camera.aspect), 26, 72), duration });
  }

  // ---- Input ----------------------------------------------------------------------------------
  const ray = new T.Raycaster(), ptr = new T.Vector2(); let down = null, hoverT = 0;
  function pick(x, y) {
    if (!root) return null; const r = canvas.getBoundingClientRect(); ptr.set(((x - r.left) / r.width) * 2 - 1, -((y - r.top) / r.height) * 2 + 1); ray.setFromCamera(ptr, camera);
    const hits = ray.intersectObject(root, true), mark = state.mode === 'photo' ? ray.intersectObjects(marks.children)[0] : null;
    const hit = hits.find((h) => { for (let o = h.object; o; o = o.parent) if (!o.visible) return false; return !(h.object.userData.clipped && h.point.x < 0); });
    if (mark && (!hit || mark.distance < hit.distance + 0.5)) return { station: mark.object.userData.station };
    return hit ? componentOf(hit.object).userData.component : null;
  }
  canvas.style.touchAction = 'none';
  canvas.addEventListener('pointerdown', (e) => { down = { x: e.clientX, y: e.clientY, id: e.pointerId, t: performance.now(), moved: false }; if (fly) { fly.done(); fly = null; controls.enabled = state.mode === 'orbit'; } if (state.mode !== 'orbit') canvas.setPointerCapture?.(e.pointerId); if (hop && !hop.blend) hop = null; clearTimeout(hoverT); emit('hover', null); });
  canvas.addEventListener('pointermove', (e) => {
    if (down && down.id === e.pointerId) { if (Math.hypot(e.clientX - down.x, e.clientY - down.y) > 6) down.moved = true; if (state.mode !== 'orbit' && !hop) { const g = state.mode === 'photo' ? T.MathUtils.degToRad(camera.fov) / canvas.clientHeight : 0.0032, mx = e.clientX - (down.lx ?? down.x), my = e.clientY - (down.ly ?? down.y); walk.yaw += mx * g; walk.pitch = T.MathUtils.clamp(walk.pitch + my * g, -1.45, 1.45); } down.lx = e.clientX; down.ly = e.clientY; return; }
    if (e.pointerType !== 'mouse') return; clearTimeout(hoverT); emit('hover', null); const { clientX: x, clientY: y } = e; hoverT = setTimeout(() => { const id = pick(x, y); emit('hover', id?.station ? { station: station(id.station), x, y } : id ? { id, x, y } : null); }, 140);
  });
  canvas.addEventListener('pointerup', (e) => { if (down && !down.moved && performance.now() - down.t < 500) { const id = pick(e.clientX, e.clientY); if (id?.station) goStation(id.station); else emit('pick', id); } down = null; });
  canvas.addEventListener('pointercancel', () => (down = null)); canvas.addEventListener('pointerleave', () => { clearTimeout(hoverT); emit('hover', null); });
  canvas.addEventListener('wheel', (e) => { if (state.mode !== 'photo') return; e.preventDefault(); if (!hop) setFov((fov = T.MathUtils.clamp(fov * Math.exp(e.deltaY * 0.0011), 18, 82))); }, { passive: false });
  let pinch = 0; const span2 = (t) => Math.hypot(t[0].clientX - t[1].clientX, t[0].clientY - t[1].clientY);
  canvas.addEventListener('touchmove', (e) => { if (state.mode !== 'photo' || e.touches.length < 2) { pinch = 0; return; } const d = span2(e.touches); if (pinch && !hop) setFov((fov = T.MathUtils.clamp(fov * pinch / d, 18, 82))); pinch = d; if (down) down.moved = true; }, { passive: true });
  const typing = (e) => e.defaultPrevented || !!e.target?.closest?.('input,select,textarea,button,summary,[role=slider],[role=listbox],[role=option],[contenteditable=true]'), MOVE = ['w', 'a', 's', 'd', 'arrowup', 'arrowdown', 'arrowleft', 'arrowright', 'shift'];
  addEventListener('keydown', (e) => { const k = e.key.toLowerCase(); if (state.mode === 'orbit' || typing(e) || !MOVE.includes(k) || e.ctrlKey || e.metaKey) return; if (state.mode === 'photo' && ['w', 's', 'arrowup', 'arrowdown'].includes(k)) { e.preventDefault(); if (!e.repeat && !hop) hopAhead(k === 'w' || k === 'arrowup' ? 1 : -1); return; } walk.keys.add(k); if (k.startsWith('arrow')) e.preventDefault(); });
  addEventListener('keyup', (e) => walk.keys.delete(e.key.toLowerCase())); addEventListener('blur', () => walk.keys.clear());

  // ---- Frame ----------------------------------------------------------------------------------
  let ratio = Math.min(devicePixelRatio || 1, 2), slow = 0, last = performance.now(), busy = false, calmRatio = ratio;
  function resize() { const w = canvas.clientWidth || innerWidth, h = canvas.clientHeight || innerHeight; renderer.setPixelRatio(ratio); renderer.setSize(w, h, false); camera.aspect = w / h; if (state.mode !== 'photo') camera.fov = w < h ? 60 : 48; dirty = true; applyInsets(); camera.updateProjectionMatrix(); }
  let insets = { top: 0, right: 0, bottom: 0, left: 0 };
  function applyInsets() { const w = canvas.clientWidth || innerWidth, h = canvas.clientHeight || innerHeight, x = (insets.right - insets.left) / 2, y = (insets.bottom - insets.top) / 2; if (x || y) camera.setViewOffset(w, h, x, y, w, h); else camera.clearViewOffset(); }
  new ResizeObserver(resize).observe(canvas); resize();
  function frame(now) {
    const dt = Math.min(0.1, (now - last) / 1000); last = now;
    const street = state.mode === 'walk' && here().folk.group.visible; // the crowd costs more, so the picture starts a little softer there and gives way sooner
    if (street !== busy) { if (street) calmRatio = ratio; busy = street; ratio = street ? Math.min(ratio, 1.5) : calmRatio; slow = 0; resize(); }
    if (busy) { if (dt > 0.0215 && !document.hidden) { if (++slow > 24 && ratio > 1) { ratio = Math.max(1, ratio * 0.86); slow = 0; resize(); } } else slow = Math.max(0, slow - 0.5); }
    else if (dt > 0.045 && !document.hidden) { if (++slow > 50 && ratio > 0.8) { ratio = Math.max(0.75, ratio * 0.8); slow = 0; resize(); } } else slow = Math.max(0, slow - 1);
    if (fly) { const k = Math.min(1, (now - fly.at) / fly.dur), e = ease(k); camera.position.lerpVectors(fly.p0, fly.p1, e); camera.position.y += Math.sin(k * Math.PI) * fly.lift; controls.target.lerpVectors(fly.t0, fly.t1, e); camera.lookAt(controls.target); if (k >= 1) { const f = fly; fly = null; controls.enabled = true; f.done(); } }
    else if (state.mode === 'photo') stepPhoto(now, dt); else if (state.mode === 'walk') stepWalk(dt); else controls.update();
    const want = insideAmount(); if (Math.abs(want - inside) > 0.002) { inside += (want - inside) * (1 - Math.exp(-dt * 5)); applyInside(); } else if (inside > 0.5 && ROOM[state.structure](camera.position.z) !== envKey) applyInside();
    const fl = reduced ? 1 : 0.92 + 0.06 * Math.sin(now * 0.011) + 0.05 * Math.sin(now * 0.027 + 1.3), open = state.time === 'day' && want < 0.5 ? 0.35 : 1;
    mats.flame.emissiveIntensity = 1.7 * fl; for (const l of lampLights.children) l.intensity = l.userData.i * fl * open;
    for (const s of smokes) { const { o, h, r0, r1, speed, p, a } = s.userData, k = (p + (reduced ? 0 : now * 0.001 * speed)) % 1, r = r0 + (r1 - r0) * k; s.position.set(o[0] + Math.sin(a + k * 5) * r * 0.22, o[1] + k * h, o[2] + Math.cos(a * 1.3 + k * 4) * r * 0.22); s.scale.setScalar(r); }
    cloud.visible = inside < 0.5;
    haloMat.opacity = (state.mode === 'photo' ? 0.0 : 0.05) + 0.24 * Math.max(0, 1 - (now - haloAt) / 1600);
    sky.position.copy(camera.position); stepPeople(now, dt); here().land.step(camera.position, now, reduced); here().folk.step(dt, camera, state.mode === 'walk', reduced); followSun();
    const cv = veil.material.uniforms; if (cv.k.value !== cloudTo) cv.k.value += Math.sign(cloudTo - cv.k.value) * Math.min(Math.abs(cloudTo - cv.k.value), dt / (reduced ? 0.6 : 5)); veil.visible = cv.k.value > 0; if (veil.visible) { cv.t.value = reduced ? 0 : now * 0.001; cv.a.value = camera.aspect; dirty = true; }
    const inPhoto = state.mode === 'photo', glow = now - haloAt < 1700;
    if (inPhoto && !dirty && !hop && !glow) return; dirty = false;
    scene.overrideMaterial = inPhoto ? photo.material : null; if (inPhoto) cloud.visible = false;
    renderer.autoClear = true; renderer.render(scene, camera); renderer.autoClear = false; renderer.render(over, camera);
  }
  renderer.setAnimationLoop(frame);
  controls.addEventListener('change', () => emit('camera'));

  async function exportGLB(id) {
    const { GLTFExporter } = await import('three/addons/exporters/GLTFExporter.js');
    const src = id ? findComponent(root, id) : root, out = new T.Group(), k = CUBITS[state.cubit].m, im = new T.Matrix4();
    src.updateWorldMatrix(true, true); const inv = id ? src.matrixWorld.clone().invert() : new T.Matrix4();
    src.traverse((o) => { // bake instances: many viewers do not read the instancing extension
      if (!o.isMesh || (['tab.camp', 'tab.standards'].includes(componentOf(o).userData.component) && !id) || componentOf(o).userData.component.startsWith('ppl.')) return;
      const base = inv.clone().multiply(o.matrixWorld), mat = o.userData.base ?? o.material;
      for (let i = 0; i < (o.isInstancedMesh ? o.count : 1); i++) { const m = new T.Mesh(o.geometry, mat); m.name = o.name; m.matrixAutoUpdate = false; m.matrix.copy(base); if (o.isInstancedMesh) { o.getMatrixAt(i, im); m.matrix.multiply(im); } m.matrix.decompose(m.position, m.quaternion, m.scale); out.add(m); }
    });
    out.scale.setScalar(k); out.name = id ?? state.structure; const e = entries.get(id); out.userData = { cubitMetres: k, ...(e ? { id: e.id, name: e.name, evidence: e.evidence, refs: e.refs } : {}) };
    return new Blob([await new GLTFExporter().parseAsync(out, { binary: true, maxTextureSize: 1024 })], { type: 'model/gltf-binary' });
  }

  const setter = (k, f) => (v) => { state[k] = v; f(v); };
  return {
    state, load, select, flyTo, goTo, setMode, exportGLB,
    /** For the browser checks: stand at a place and look at another. */
    placeEye(x, z, tx, tz, up = 0) { camera.position.set(x, stand(x, z) + eye(), z); walk.yaw = Math.atan2(x - tx, z - tz); walk.pitch = up; walk.vel.set(0, 0, 0); dirty = true; },
    visitCity, city, camp, get crowd() { return here().folk; }, eye: () => camera,
    setMove(x, y) { walk.mx = x; walk.my = y; },
    setPeel: setter('peel', () => { applyMaterials(); select(state.selected); }),
    setSection: setter('section', (v) => { applyMaterials(); select(state.selected); if (v && state.mode === 'orbit' && !state.selected) flyTo('overview'); }),
    setTime: setter('time', () => { applyTime(); if (state.mode === 'photo') { const s = state.station, d = new T.Vector3(); camera.getWorldDirection(d); if (photo.key !== shotKey(s)) goStation(s, { look: camera.position.clone().add(d).toArray(), zoom: fov, duration: 700 }); } }),
    get stations() { return stations(); }, get people() { return people().map(({ id, name, station: st }) => ({ id, name, station: st })); }, focusPerson, setPose, wideShot, effect(name, k) { if (name === 'cloud') { cloudTo = T.MathUtils.clamp(k, 0, 1); dirty = true; } },
    setPeople: setter('people', (v) => { applyMaterials(); showCity(); hidePeople(!v); }), goStation, photoTimes: (id = state.station) => shots[id] ?? [], hasPhotos: (s) => stations(s).length > 0,
    setCubit: setter('cubit', () => { applyCubit(); drawDims(); }),
    setEvidence: setter('evidence', applyMaterials),
    setDimensions: setter('dimensions', drawDims),
    setCamp: setter('camp', () => { applyMaterials(); showCity(); }),
    on(e, f) { (handlers[e] ??= []).push(f); return () => (handlers[e] = handlers[e].filter((g) => g !== f)); },
    projectPoint(at) { camera.updateMatrixWorld(); const p = V3(at).project(camera), r = canvas.getBoundingClientRect(); return { x: r.left + ((p.x + 1) / 2) * r.width, y: r.top + ((1 - p.y) / 2) * r.height, visible: p.z < 1 && Math.abs(p.x) < 1 && Math.abs(p.y) < 1 }; },
    project(id) { const b = boundsOf(id), p = b.getCenter(new T.Vector3()).project(camera), r = canvas.getBoundingClientRect(); return { x: r.left + ((p.x + 1) / 2) * r.width, y: r.top + ((1 - p.y) / 2) * r.height, visible: p.z < 1 && Math.abs(p.x) < 1 && Math.abs(p.y) < 1 }; },
    get camera() { return { position: camera.position.toArray(), target: controls.target.toArray() }; },
    get openHeight() { return (canvas.clientHeight || innerHeight) - insets.top - insets.bottom; }, // how much of the picture no bar or panel covers
    setInsets(v) { insets = { top: 0, right: 0, bottom: 0, left: 0, ...v }; applyInsets(); },
    evidenceColors: { stated: '#2f6db3', inferred: '#e9a63a', conjecture: '#ecebe6' },
    renderer,
  };
}
