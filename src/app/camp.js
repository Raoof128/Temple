// The camp in the desert: tents, goods, hearths and standards from studio/build_camp_web.py. Its ways and people are invented; Numbers gives the sides.
// It answers the same questions as city.js (where is the ground, what is in the way), so the same crowd can walk in it.
import * as T from 'three';
import { CALM, LAMPLIGHT, SOFTEN, outlines, heights } from './city.js';

const FAR = [34, 105]; // cubits from the eye where the lighter copies take over
const SIDE = { east: [0.125, 0.030, 0.070], south: [0.30, 0.045, 0.030], west: [0.045, 0.075, 0.175], north: [0.16, 0.18, 0.19] }; // as in studio/build_camp.py; Scripture gives no colours

const TENT = `vec3 tone = vec3(1.); relief = vec3(0., 0., 1.); float rough = .95, near = clamp(1.25 - length(fwidth(vPlace)) * 6., 0., 1.);
  if (vTint.a > .8) { vec2 a = vPlace / 2.46; tone = texture2D(map, a).rgb; relief = texture2D(normalMap, a).xyz * 2. - 1.; relief.xy *= 1.6 * near; float strip = floor(vPlace.y / 1.35); tone *= .80 + .40 * fract(sin(strip * 12.98 + vLot * 40.) * 437.5); tone *= .82 + .42 * vLot; }
  else if (vTint.a > .5) { vec2 w = vPlace * 24.; tone = vec3(1. - near * .3 * (.5 + .5 * sin(w.x * 6.283) * sin(w.y * 6.283))); tone = mix(tone, tone * vec3(.45, .8, 1.5), step(.62, fract(vPlace.y * 2.6))); }
  else if (vTint.a > .2) { float n = fract(sin(dot(floor(vSpot * 7.), vec3(12.9, 78.2, 37.7))) * 43758.5); tone = vec3(.86 + .28 * n); }
  else { float n = fract(sin(dot(floor(vSpot * 16.), vec3(12.9, 78.2, 37.7))) * 43758.5); tone = vec3(.7 + .6 * n); rough = 1.; }
  if (!gl_FrontFacing) tone *= .5;`;

export function createCamp({ base, anisotropy }) {
  const group = new T.Group(); group.name = 'camp'; group.visible = false;
  const light = { lamps: { value: Array.from({ length: 8 }, () => new T.Vector4()) }, calm: { value: new T.Vector3(...CALM.day) } }, clock = { value: 0 }, glow = { value: 0 }, wind = { value: 1 };
  let info = null, high = null, covers = null, started = null, lit = 0, near = null; const kinds = [], seen = new T.Vector3(1e9, 0, 0), eyeAt = new T.Vector3();

  const pillar = new T.PointLight(0xff9448, 0, 0, 1); pillar.position.set(0, 34, -25); group.add(pillar); // the fire in the cloud by night (Exodus 40:38) reaches the whole camp

  const picture = async (n, colour) => { const t = await new T.TextureLoader().loadAsync(`${base}assets/tex/${n}.webp`); t.wrapS = t.wrapT = T.RepeatWrapping; t.anisotropy = anisotropy; if (colour) t.colorSpace = T.SRGBColorSpace; return t; };
  const lamplit = (s) => { s.fragmentShader = s.fragmentShader.replace('#include <lights_fragment_end>', SOFTEN); return s; };
  function tentCloth(diff, nor) {
    const m = new T.MeshStandardMaterial({ name: 'camp_tent', roughness: 0.95, metalness: 0, map: diff, normalMap: nor, side: T.DoubleSide }); m.shadowSide = T.DoubleSide;
    m.onBeforeCompile = (s) => {
      Object.assign(s.uniforms, light);
      s.vertexShader = `attribute vec4 tint; attribute float lot; varying vec4 vTint; varying vec2 vPlace; varying vec3 vSpot; varying float vLot;\n${s.vertexShader}`.replace('#include <begin_vertex>', '#include <begin_vertex>\nvTint = vec4(tint.rgb * tint.rgb, tint.a); vPlace = uv; vLot = lot; vSpot = (modelMatrix * instanceMatrix * vec4(position, 1.)).xyz;');
      s.fragmentShader = `varying vec4 vTint; varying vec2 vPlace; varying vec3 vSpot; varying float vLot; ${LAMPLIGHT} vec3 relief;\n${s.fragmentShader}`
        .replace('#include <map_fragment>', `${TENT} diffuseColor.rgb = vTint.rgb * tone;`).replace('#include <roughnessmap_fragment>', 'float roughnessFactor = rough;').replace('#include <normal_fragment_maps>', 'if (vTint.a > .8) normal = normalize(tbn * relief);')
        .replace('#include <emissivemap_fragment>', 'totalEmissiveRadiance += diffuseColor.rgb * lampGlow(vSpot, inverseTransformDirection(normal, viewMatrix));');
      lamplit(s);
    };
    m.customProgramCacheKey = () => 'camp-tent'; return m;
  }

  /** Dust beaten smooth along the ways and round the tents: a thin sheet just above the ground, soft at its edges. */
  function trodden() {
    const P = [], A = [], I = []; const strip = (pts, half) => { const at = P.length / 3; pts.forEach(([x, z], i) => { const [ax, az] = pts[Math.max(0, i - 1)], [bx, bz] = pts[Math.min(pts.length - 1, i + 1)], L = Math.hypot(bx - ax, bz - az) || 1, w = half + 2.2, end = Math.min(1, Math.min(i, pts.length - 1 - i) / 4); for (const v of [-1, 0, 1]) { const X = x + ((bz - az) / L) * w * v, Z = z - ((bx - ax) / L) * w * v; P.push(X, (api.height(X, Z) ?? 0) + 0.035, Z); A.push(v === 0 ? end : 0); } if (i) { const q = at + i * 3; for (const k of [0, 1]) I.push(q - 3 + k, q + k, q - 2 + k, q - 2 + k, q + k, q + 1 + k); } }); };
    for (const w of info.paths) strip(w.points, w.half);
    for (const q of info.blocks) { const c = [0, 1].map((k) => q.reduce((s, p) => s + p[k], 0) / q.length), at = P.length / 3; for (const [grow, a] of [[1, 0.8], [1.42, 0]]) for (const p of q) { const x = c[0] + (p[0] - c[0]) * grow, z = c[1] + (p[1] - c[1]) * grow; P.push(x, (api.height(x, z) ?? 0) + 0.03, z); A.push(a); } I.push(at, at + 1, at + 2, at, at + 2, at + 3); for (let i = 0; i < 4; i++) { const j = (i + 1) % 4; I.push(at + i, at + 4 + i, at + j, at + j, at + 4 + i, at + 4 + j); } }
    const g = new T.BufferGeometry(); g.setAttribute('position', new T.Float32BufferAttribute(P, 3)); g.setAttribute('worn', new T.Float32BufferAttribute(A, 1)); g.setAttribute('normal', new T.Float32BufferAttribute(P.map((_, i) => (i % 3 === 1 ? 1 : 0)), 3)); g.setIndex(I);
    const m = new T.MeshStandardMaterial({ name: 'camp_dust', color: 0xffffff, roughness: 1, transparent: true, depthWrite: false, side: T.DoubleSide, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -2 });
    m.onBeforeCompile = (s) => { Object.assign(s.uniforms, light); s.vertexShader = `attribute float worn; varying float vWorn; varying vec3 vSpot;\n${s.vertexShader}`.replace('#include <begin_vertex>', '#include <begin_vertex>\nvWorn = worn; vSpot = position;');
      s.fragmentShader = `varying float vWorn; varying vec3 vSpot; ${LAMPLIGHT} float h2(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5); } float soft(vec2 p) { vec2 i = floor(p), f = fract(p); f = f * f * (3. - 2. * f); return mix(mix(h2(i), h2(i + vec2(1., 0.)), f.x), mix(h2(i + vec2(0., 1.)), h2(i + vec2(1., 1.)), f.x), f.y); }\n${s.fragmentShader}`
        .replace('#include <map_fragment>', 'float n = soft(vSpot.xz * .55) * .5 + soft(vSpot.xz * 1.9) * .3 + soft(vSpot.xz * 6.) * .2; diffuseColor.rgb = vec3(.46, .285, .185) * (.80 + .4 * n); diffuseColor.a = smoothstep(.08, .75, vWorn + (n - .5) * .7) * .62 * step(.001, vWorn);').replace('#include <emissivemap_fragment>', 'totalEmissiveRadiance += diffuseColor.rgb * lampGlow(vSpot, vec3(0., 1., 0.));'); lamplit(s); };
    m.customProgramCacheKey = () => 'camp-dust'; const o = new T.Mesh(g, m); o.receiveShadow = true; o.renderOrder = 1; return o;
  }

  /** Flames and smoke over the hearths: flat sheets that turn to the eye. */
  function hearths() {
    const n = info.lamps.length, sheet = (count, per, blending, vertex, fragment) => { const g = new T.InstancedBufferGeometry(), q = new T.PlaneGeometry(1, 1).translate(0, 0.5, 0); g.index = q.index; g.setAttribute('position', q.attributes.position); g.setAttribute('uv', q.attributes.uv); const at = new Float32Array(count * per * 4); for (let i = 0; i < count; i++) for (let k = 0; k < per; k++) at.set([...info.lamps[i], k + ((i * 0.37) % 1)], (i * per + k) * 4); g.setAttribute('at', new T.InstancedBufferAttribute(at, 4)); g.instanceCount = count * per; const m = new T.ShaderMaterial({ transparent: true, depthWrite: false, blending, toneMapped: false, uniforms: { clock, glow, wind }, vertexShader: `attribute vec4 at; uniform float clock, wind; varying vec2 vUv; varying float vSeed; ${vertex}`, fragmentShader: `uniform float clock, glow; varying vec2 vUv; varying float vSeed; float h2(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5); } float soft(vec2 p) { vec2 i = floor(p), f = fract(p); f = f * f * (3. - 2. * f); return mix(mix(h2(i), h2(i + vec2(1., 0.)), f.x), mix(h2(i + vec2(0., 1.)), h2(i + vec2(1., 1.)), f.x), f.y); } ${fragment}` }); const o = new T.Mesh(g, m); o.frustumCulled = false; o.renderOrder = 6; return o; };
    const fire = sheet(n, 3, T.AdditiveBlending, `void main() { vUv = uv; vSeed = at.w; float k = floor(at.w), a = fract(at.w) * 6.28 + k * 2.1; vec4 c = viewMatrix * vec4(at.xyz + vec3(cos(a), 0., sin(a)) * .16 * step(.5, k) - vec3(0., .12, 0.), 1.); vec3 up = normalize((viewMatrix * vec4(0., 1., 0., 0.)).xyz); float tall = (k < .5 ? 1.25 : .85) * (1. + .16 * sin(clock * 7. + at.w * 9.)); c.xyz += vec3(position.x * (k < .5 ? .72 : .52), 0., 0.) + up * position.y * tall; gl_Position = projectionMatrix * c; }`,
      `void main() { float y = vUv.y, sway = (soft(vec2(y * 3. - clock * 2.6, vSeed * 7.)) - .5) * .55 * y, x = (vUv.x - .5 + sway) * 2.; float edge = (1. - y) * sqrt(max(y, 0.) + .12) * 1.55, body = smoothstep(edge, edge * .25, abs(x)); body *= .55 + .9 * soft(vec2(vUv.x * 5. + vSeed, y * 4. - clock * 3.4)); vec3 c = mix(vec3(1.9, .42, .05), vec3(2.6, 1.35, .42), clamp(body * 1.3 - y * .9, 0., 1.)); gl_FragColor = vec4(c * body * glow, body * glow); }`);
    const smoke = sheet(n, 4, T.NormalBlending, `varying float vAge; void main() { vUv = uv; vSeed = at.w; float t = fract(clock * .055 + at.w * .25 + fract(at.w * 1.7)); vAge = t; vec4 c = viewMatrix * vec4(at.xyz + vec3(t * t * 5.2 * wind + sin(at.w * 5. + t * 4.) * .3, .3 + t * 8.5, t * 2.1 * wind), 1.); c.xy += (position.xy - vec2(0., .5)) * (.5 + t * 3.6); gl_Position = projectionMatrix * c; }`,
      `varying float vAge; void main() { vec2 p = vUv - .5; float d = soft(vUv * 3.2 + vSeed * 9. - vec2(0., clock * .12)) * .7 + soft(vUv * 7. + vSeed) * .3; float a = smoothstep(.5, .08, length(p) + (d - .5) * .28) * smoothstep(0., .12, vAge) * pow(1. - vAge, 1.6) * .20; gl_FragColor = vec4(mix(vec3(.62, .60, .58), vec3(.16, .13, .13), clamp(glow, 0., 1.)), a); }`); smoke.renderOrder = 5;
    group.add(fire, smoke); return fire;
  }

  /** Twelve plain standards, one for each tribe, moving in the wind. */
  function standards(linen) {
    const wood = new T.MeshStandardMaterial({ color: new T.Color(0.24, 0.13, 0.065), roughness: 0.8 }), pole = new T.CylinderGeometry(0.11, 0.17, 1, 9).translate(0, 0.5, 0), poles = new T.InstancedMesh(pole, wood, 12), g = new T.PlaneGeometry(1, 1, 26, 10).translate(0.5, 0.5, 0), flags = new T.InstancedMesh(g, new T.MeshStandardMaterial({ name: 'camp_flag', map: linen, side: T.DoubleSide, roughness: 0.92 }), 12), m4 = new T.Matrix4();
    flags.material.onBeforeCompile = (s) => { s.uniforms.clock = clock; Object.assign(s.uniforms, light); const wave = 'float wv(vec2 p, float o) { return p.x * (.34 * sin(p.x * 7.5 - clock * 4.2 + o + p.y * .9) + .13 * sin(p.x * 15. - clock * 7.1 + o * 2. - p.y * 2.)) ; }'; s.vertexShader = `uniform float clock; varying vec2 vPlace; varying vec3 vSpot; ${wave}\n${s.vertexShader}`.replace('#include <beginnormal_vertex>', 'float o_ = instanceMatrix[3].x * .37 + instanceMatrix[3].z * .11; float dx = (wv(position.xy + vec2(.01, 0.), o_) - wv(position.xy, o_)) / .01, dy = (wv(position.xy + vec2(0., .01), o_) - wv(position.xy, o_)) / .01; vec3 objectNormal = normalize(vec3(-dx * .25, -dy * .25, 1.));').replace('#include <begin_vertex>', 'vec3 transformed = vec3(position.x * (.97 + .02 * sin(clock * 3. + o_)), position.y - position.x * position.x * .10, wv(position.xy, o_)); vPlace = position.xy; vSpot = (modelMatrix * instanceMatrix * vec4(transformed, 1.)).xyz;');
      s.fragmentShader = `varying vec2 vPlace; varying vec3 vSpot; ${LAMPLIGHT}${s.fragmentShader}`.replace('#include <map_fragment>', 'vec3 weave = texture2D(map, vPlace * 3.).rgb; float band = max(step(abs(vPlace.y - .10), .035), step(abs(vPlace.y - .90), .035)); diffuseColor.rgb = mix(diffuseColor.rgb * (.55 + weave * .75), vec3(.62, .55, .44) * weave, band);').replace('#include <emissivemap_fragment>', 'totalEmissiveRadiance += diffuseColor.rgb * lampGlow(vSpot, inverseTransformDirection(normal, viewMatrix));'); lamplit(s); }; flags.material.customProgramCacheKey = () => 'camp-flag';
    info.banners.forEach(([x, z, k, side], i) => { const y = api.height(x, z) ?? 0; poles.setMatrixAt(i, m4.makeScale(1, 11 * k, 1).setPosition(x, y, z)); flags.setMatrixAt(i, m4.makeScale(4.5 * k, 3.6 * k, 1).setPosition(x, y + 7 * k, z)); flags.setColorAt(i, new T.Color(...SIDE[side])); });
    for (const o of [poles, flags]) { o.castShadow = o.receiveShadow = true; o.frustumCulled = false; group.add(o); }
  }

  async function load() {
    const [j, b, diff, nor, linen] = await Promise.all([fetch(`${base}assets/camp/camp.json`).then((r) => (r.ok ? r.json() : null)), fetch(`${base}assets/camp/camp.bin`).then((r) => (r.ok ? r.arrayBuffer() : null)), picture('woven_goatHair_diff', true), picture('woven_goatHair_nor'), picture('woven_linen_diff', true)]); if (!j || !b) return null;
    high = new Int16Array(b, j.ground.at, j.ground.nx * j.ground.nz); covers = new Uint8Array(b, j.ground.cover, j.ground.nx * j.ground.nz); info = j; near = outlines(j.blocks); const cloth = tentCloth(diff, nor);
    for (const d of j.kinds) {
      const n = d.places.length, up = new T.Vector3(0, 1, 0), q = new T.Quaternion(), spots = d.places.map(([x, z, a, s], i) => ({ x, z, lot: ((x * 12.9898 + z * 78.233 + i) % 1 + 1) % 1, m: new T.Matrix4().compose(new T.Vector3(x, (api.height(x, z) ?? 0) - 0.02, z), q.setFromAxisAngle(up, a), new T.Vector3(s, s, s)) }));
      const lods = d.lods.map((l) => {
        const g = new T.BufferGeometry(); g.setAttribute('position', new T.BufferAttribute(new Float32Array(b, l.position, l.points * 3), 3)); g.setAttribute('normal', new T.InterleavedBufferAttribute(new T.InterleavedBuffer(new Int8Array(b, l.normal, l.points * 4), 4), 3, 0, true)); g.setAttribute('uv', new T.BufferAttribute(new Float32Array(b, l.uv, l.points * 2), 2)); g.setAttribute('tint', new T.BufferAttribute(new Uint8Array(b, l.colour, l.points * 4), 4, true)); g.setIndex(new T.BufferAttribute(new Uint16Array(b, l.index, l.triangles * 3), 1));
        const lot = new T.InstancedBufferAttribute(new Float32Array(n), 1).setUsage(T.DynamicDrawUsage); g.setAttribute('lot', lot); const m = new T.InstancedMesh(g, cloth, n); m.instanceMatrix.setUsage(T.DynamicDrawUsage); m.count = 0; m.frustumCulled = false; m.castShadow = m.receiveShadow = true; group.add(m); return { m, lot };
      });
      kinds.push({ id: d.id, spots, lods });
    }
    group.add(trodden()); hearths(); standards(linen); api.sort(new T.Vector3(0, 60, 200), true); return j;
  }

  const api = {
    group, light,
    setTime(time) { lit = { day: 0, dusk: 11, night: 23 }[time]; pillar.intensity = { day: 0, dusk: 0, night: 85 }[time]; glow.value = { day: 0.22, dusk: 0.85, night: 1 }[time]; light.calm.value.set(...CALM[time]); },
    /** Put every tent into the copy that suits its distance. Only when the eye has moved, and all tents at once, so shadows stay whole. */
    sort(eye, force) {
      if (!info || (!force && eyeAt.copy(eye).distanceToSquared(seen) < 6)) return; seen.copy(eye);
      for (const k of kinds) { for (const l of k.lods) l.m.count = 0; for (const s of k.spots) { const D = Math.hypot(s.x - eye.x, eye.y, s.z - eye.z), l = k.lods[D < FAR[0] ? 0 : D < FAR[1] ? 1 : 2]; l.lot.setX(l.m.count, s.lot); l.m.setMatrixAt(l.m.count++, s.m); } for (const l of k.lods) { l.m.visible = l.m.count > 0; l.m.instanceMatrix.needsUpdate = l.lot.needsUpdate = true; } }
    },
    /** The eight nearest hearths light the tents and the people; each fades out before it leaves the list. */
    step(eye, now, still) {
      if (!info || !group.visible) return; if (!still) clock.value = (now / 1000) % 3600; api.sort(eye);
      const L = light.lamps.value; if (!lit) { if (L[0].w) L.forEach((v) => (v.w = 0)); return; }
      const near8 = info.lamps.map((p, i) => [Math.hypot(p[0] - eye.x, p[1] - eye.y, p[2] - eye.z), i]).sort((a, c) => a[0] - c[0]).slice(0, 9), edge = near8[8]?.[0] ?? 60;
      for (let i = 0; i < 8; i++) { const [d, k] = near8[i] ?? [1e3, 0], p = info.lamps[k]; L[i].set(p[0], p[1] + 0.45, p[2], lit * Math.min(1, Math.max(0, (edge - d) / (edge * 0.25))) * (still ? 1 : 0.86 + 0.14 * Math.sin(now * 0.011 + k * 2.1) * Math.sin(now * 0.0067 + k))); }
    },
    /** Is this place on a way or by a tent? Used to clear the open country's stones and bushes. */
    holds(x, z) { const g = info.ground, i = Math.round((x - g.x) / g.step), k = Math.round((z - g.z) / g.step); return i >= 0 && k >= 0 && i < g.nx && k < g.nz && covers[i * g.nz + k] > 30; },
    load: () => (started ??= load().catch((e) => { console.warn('camp', e); return null; })),
    get info() { return info; }, get ready() { return !!info; },
    height: (x, z) => (high ? heights(info.ground, high, x, z) : null),
    blocked: (x, z, r = 0.5) => !!near?.(x, z, r),
  };
  return api;
}
