// Path-traced panoramas, projected from the point where each was rendered onto the measured geometry.
// Standing still you see the render itself. Moving between two points, the geometry gives the parallax.
import * as T from 'three';

const vertex = `varying vec3 vW;
#include <common>
#include <clipping_planes_pars_vertex>
void main() {
  vec4 p = vec4(position, 1.0);
  #ifdef USE_INSTANCING
    p = instanceMatrix * p;
  #endif
  vec4 w = modelMatrix * p; vW = w.xyz;
  vec4 mvPosition = viewMatrix * w;
  #include <clipping_planes_vertex>
  gl_Position = projectionMatrix * mvPosition;
}`;
const fragment = `precision highp float;
varying vec3 vW; uniform sampler2D mapA, mapB; uniform vec3 eyeA, eyeB; uniform float mixAB, dim;
uniform sampler2D pose0, pose1, pose2, pose3; uniform vec4 box0, box1, box2, box3, poseMix; // people in other poses, laid over view A
#include <clipping_planes_pars_fragment>
vec2 sphere(vec3 eye) { vec3 d = normalize(vW - eye); return vec2(atan(d.x, -d.z) * 0.15915494 + 0.5, asin(clamp(d.y, -1.0, 1.0)) * 0.31830989 + 0.5); }
vec3 over(vec3 c, sampler2D m, vec4 box, float k, vec2 uv) {
  if (k <= 0.0) return c;
  vec2 q = (uv - box.xy) / (box.zw - box.xy), e = min(q, 1.0 - q);
  float edge = smoothstep(0.0, 0.03, min(e.x, e.y)); // both renders agree at the border, so a soft edge hides the last grain
  return edge <= 0.0 ? c : mix(c, textureLod(m, clamp(q, 0.0, 1.0), 0.0).rgb, k * edge);
}
vec3 look(sampler2D m, vec3 eye) {
  vec2 uv = sphere(eye);
  vec2 dx = dFdx(uv), dy = dFdy(uv); // the seam behind the viewer would otherwise pick the smallest mip
  dx.x -= floor(dx.x + 0.5); dy.x -= floor(dy.x + 0.5);
  return textureGrad(m, uv, dx, dy).rgb;
}
void main() {
  #include <clipping_planes_fragment>
  vec3 a = look(mapA, eyeA);
  if (dot(poseMix, vec4(1.0)) > 0.0) { vec2 uv = sphere(eyeA); a = over(a, pose0, box0, poseMix.x, uv); a = over(a, pose1, box1, poseMix.y, uv); a = over(a, pose2, box2, poseMix.z, uv); a = over(a, pose3, box3, poseMix.w, uv); }
  vec3 b = mixAB > 0.0 ? look(mapB, eyeB) : a;
  gl_FragColor = vec4(mix(a, b, mixAB) * dim, 1.0);
  #include <colorspace_fragment>
}`;

export function createPhoto(renderer, base) {
  const blank = new T.DataTexture(new Uint8Array([30, 24, 18, 255]), 1, 1); blank.needsUpdate = true;
  const uniforms = { mapA: { value: blank }, mapB: { value: blank }, eyeA: { value: new T.Vector3() }, eyeB: { value: new T.Vector3() }, mixAB: { value: 0 }, dim: { value: 1 }, poseMix: { value: new T.Vector4() } };
  for (let i = 0; i < 4; i++) { uniforms[`pose${i}`] = { value: blank }; uniforms[`box${i}`] = { value: new T.Vector4(0, 0, 1, 1) }; }
  const make = (side) => new T.ShaderMaterial({ vertexShader: vertex, fragmentShader: fragment, uniforms, side, toneMapped: false, fog: false });
  const material = make(T.DoubleSide), skyMaterial = make(T.BackSide); skyMaterial.depthWrite = false;
  const cache = new Map(), limit = renderer.capabilities.maxTextureSize;

  /** size: false for the small picture, true for the usual one (4096 wide), 'large' for 8192 where there is one. */
  function texture(id, size = true) {
    const key = `${id}${size === 'large' ? '@l' : size ? '' : '@s'}`;
    if (cache.has(key)) { const v = cache.get(key); cache.delete(key); cache.set(key, v); return v; }
    const p = (async () => {
      const r = await fetch(`${base}${key.replace('@s', '-small').replace('@l', '-large')}.webp`); if (!r.ok) throw new Error(`panorama ${key}: ${r.status}`);
      let bmp = await createImageBitmap(await r.blob(), { imageOrientation: 'flipY', colorSpaceConversion: 'none' });
      if (bmp.width > limit) { const c = document.createElement('canvas'); c.width = limit; c.height = limit / 2; c.getContext('2d').drawImage(bmp, 0, 0, limit, limit / 2); bmp = c; }
      const t = new T.Texture(bmp); t.flipY = false; t.colorSpace = T.SRGBColorSpace; t.wrapS = T.RepeatWrapping; t.anisotropy = 8; t.generateMipmaps = true; t.minFilter = T.LinearMipmapLinearFilter; t.needsUpdate = true;
      renderer.initTexture(t); return t;
    })();
    cache.set(key, p); p.catch(() => cache.delete(key));
    const kind = (q) => (q.endsWith('@s') ? 's' : q.endsWith('@l') ? 'l' : 'm'), max = { s: Infinity, m: 5, l: 2 }[kind(key)]; // with mipmaps the usual picture takes about 45 MB on the GPU, a large one 180
    for (const [k, v] of cache) { if ([...cache.keys()].filter((q) => kind(q) === kind(key)).length <= max) break; if (k === key || kind(k) !== kind(key)) continue; cache.delete(k); v.then((t) => { if (t !== uniforms.mapA.value && t !== uniforms.mapB.value) t.dispose(); }).catch(() => {}); }
    return p;
  }
  // ---- Poses: small renders of one person, cross-faded into the panorama ----
  const slots = Array.from({ length: 4 }, () => ({ key: null, k: 0, to: 0 })), AXIS = ['x', 'y', 'z', 'w'], poseTex = new Map();
  const poses = {
    async show(file, box) { // fades in `file`; whatever covered the same person fades out
      const who = file.split('~')[0]; let i = slots.findIndex((s) => s.key === file);
      if (i < 0) {
        if (!poseTex.has(file)) poseTex.set(file, new T.TextureLoader().loadAsync(`${base}${file}.webp`).then((t) => { t.colorSpace = T.SRGBColorSpace; t.generateMipmaps = false; t.minFilter = T.LinearFilter; return t; }));
        const t = await poseTex.get(file).catch(() => { poseTex.delete(file); return null; }); if (!t) return false;
        i = slots.findIndex((s) => s.key === file); if (i < 0) i = slots.findIndex((s) => !s.key || (s.k <= 0 && s.to === 0)); if (i < 0) i = 0;
        slots[i] = { key: file, k: 0, to: 0 }; uniforms[`pose${i}`].value = t; uniforms[`box${i}`].value.set(...box);
      }
      poses.clear(who); slots[i].to = 1; return true;
    },
    clear(who) { for (const s of slots) if (!who || s.key?.split('~')[0] === who) s.to = 0; },
    reset() { slots.forEach((s, i) => { s.k = s.to = 0; uniforms.poseMix.value[AXIS[i]] = 0; }); },
    step(dt) { let moving = false; slots.forEach((s, i) => { if (s.k === s.to) return; moving = true; s.k = s.to > s.k ? Math.min(s.to, s.k + dt / 0.16) : Math.max(s.to, s.k - dt / 0.16); uniforms.poseMix.value[AXIS[i]] = s.k; }); return moving; },
  };
  return { poses, limit, uniforms, material, skyMaterial, texture, drop() { for (const v of cache.values()) v.then((t) => t.dispose()).catch(() => {}); cache.clear(); uniforms.mapA.value = uniforms.mapB.value = blank; } };
}
