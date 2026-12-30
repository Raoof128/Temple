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
#include <clipping_planes_pars_fragment>
vec3 look(sampler2D m, vec3 eye) {
  vec3 d = normalize(vW - eye);
  vec2 uv = vec2(atan(d.x, -d.z) * 0.15915494 + 0.5, asin(clamp(d.y, -1.0, 1.0)) * 0.31830989 + 0.5);
  vec2 dx = dFdx(uv), dy = dFdy(uv); // the seam behind the viewer would otherwise pick the smallest mip
  dx.x -= floor(dx.x + 0.5); dy.x -= floor(dy.x + 0.5);
  return textureGrad(m, uv, dx, dy).rgb;
}
void main() {
  #include <clipping_planes_fragment>
  vec3 a = look(mapA, eyeA), b = mixAB > 0.0 ? look(mapB, eyeB) : a;
  gl_FragColor = vec4(mix(a, b, mixAB) * dim, 1.0);
  #include <colorspace_fragment>
}`;

export function createPhoto(renderer, base) {
  const blank = new T.DataTexture(new Uint8Array([30, 24, 18, 255]), 1, 1); blank.needsUpdate = true;
  const uniforms = { mapA: { value: blank }, mapB: { value: blank }, eyeA: { value: new T.Vector3() }, eyeB: { value: new T.Vector3() }, mixAB: { value: 0 }, dim: { value: 1 } };
  const make = (side) => new T.ShaderMaterial({ vertexShader: vertex, fragmentShader: fragment, uniforms, side, toneMapped: false, fog: false });
  const material = make(T.DoubleSide), skyMaterial = make(T.BackSide); skyMaterial.depthWrite = false;
  const cache = new Map(), limit = renderer.capabilities.maxTextureSize;

  function texture(id, full = true) {
    const key = `${id}${full ? '' : '@s'}`;
    if (cache.has(key)) { const v = cache.get(key); cache.delete(key); cache.set(key, v); return v; }
    const p = (async () => {
      const r = await fetch(`${base}${key.replace('@s', '-small')}.webp`); if (!r.ok) throw new Error(`panorama ${key}: ${r.status}`);
      let bmp = await createImageBitmap(await r.blob(), { imageOrientation: 'flipY', colorSpaceConversion: 'none' });
      if (bmp.width > limit) { const c = document.createElement('canvas'); c.width = limit; c.height = limit / 2; c.getContext('2d').drawImage(bmp, 0, 0, limit, limit / 2); bmp = c; }
      const t = new T.Texture(bmp); t.flipY = false; t.colorSpace = T.SRGBColorSpace; t.wrapS = T.RepeatWrapping; t.anisotropy = 8; t.generateMipmaps = true; t.minFilter = T.LinearMipmapLinearFilter; t.needsUpdate = true;
      renderer.initTexture(t); return t;
    })();
    cache.set(key, p); p.catch(() => cache.delete(key));
    const max = 5; // full-size panoramas are about 100 MB each on the GPU with mipmaps
    for (const [k, v] of cache) { if ([...cache.keys()].filter((q) => !q.endsWith('@s')).length <= max) break; if (k === key || k.endsWith('@s')) continue; cache.delete(k); v.then((t) => { if (t !== uniforms.mapA.value && t !== uniforms.mapB.value) t.dispose(); }).catch(() => {}); }
    return p;
  }
  return { uniforms, material, skyMaterial, texture, drop() { for (const v of cache.values()) v.then((t) => t.dispose()).catch(() => {}); cache.clear(); uniforms.mapA.value = uniforms.mapB.value = blank; } };
}
