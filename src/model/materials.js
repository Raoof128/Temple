// Physically based materials. Colours are linear-friendly sRGB hex; no textures here so the
// same module runs in Node (tests, GLB export, MCP server) and in the browser.
import * as T from 'three';

export function createMaterials() {
  const m = (name, color, roughness, metalness = 0, extra = {}) => {
    const k = new T.MeshStandardMaterial({ color, roughness, metalness, ...extra });
    k.name = name;
    return k;
  };
  const D = T.DoubleSide;
  return {
    gold: m('gold', 0xf2c14e, 0.27, 1),
    goldWall: m('goldWall', 0xe8b445, 0.4, 1),
    goldRelief: m('goldRelief', 0xffd36b, 0.24, 1),
    silver: m('silver', 0xd9dce0, 0.3, 1),
    bronze: m('bronze', 0xc08f55, 0.36, 1),
    bronzeDark: m('bronzeDark', 0x86643f, 0.5, 1),
    acacia: m('acacia', 0x9a6236, 0.65),
    cedar: m('cedar', 0x8f4e2b, 0.62),
    cypress: m('cypress', 0xb88a56, 0.6),
    olive: m('olive', 0xa88445, 0.55),
    stone: m('stone', 0xe6d9bd, 0.86),
    stoneDark: m('stoneDark', 0xc9b894, 0.92),
    paving: m('paving', 0xcdbf9f, 0.92),
    earth: m('earth', 0xb08a5c, 1),
    sand: m('sand', 0xcfae7c, 1),
    linen: m('linen', 0xf3eee2, 0.85, 0, { side: D }),
    linenCherub: m('linenCherub', 0xffffff, 0.82, 0, { side: D }),
    veil: m('veil', 0xffffff, 0.8, 0, { side: D }),
    screen: m('screen', 0xffffff, 0.82, 0, { side: D }),
    goatHair: m('goatHair', 0x3d342d, 0.96, 0, { side: D }),
    ramSkin: m('ramSkin', 0x9c3a2a, 0.8, 0, { side: D }),
    tachash: m('tachash', 0x5f6b74, 0.72, 0, { side: D }),
    tent: m('tent', 0x5a4a3c, 0.95, 0, { side: D }),
    blue: m('blue', 0x2c4fa8, 0.8, 0, { side: D }),
    purple: m('purple', 0x6b2d74, 0.8, 0, { side: D }),
    scarlet: m('scarlet', 0xb5202c, 0.8, 0, { side: D }),
    skin: m('skin', 0x9b6b4a, 0.7),
    hair: m('hair', 0x2b211b, 0.9),
    bread: m('bread', 0xd09a55, 0.85),
    incense: m('incense', 0xf3e6c4, 0.8),
    ember: m('ember', 0xff6a1f, 0.9, 0, { emissive: 0xff4a08, emissiveIntensity: 1.6 }),
    ash: m('ash', 0x4a4440, 1),
    flame: m('flame', 0x331100, 1, 0, { emissive: 0xff8a26, emissiveIntensity: 1.7, transparent: true, opacity: 0.82 }),
    water: m('water', 0x3f6f86, 0.08, 0.1, { transparent: true, opacity: 0.86 }),
    onyx: m('onyx', 0x2a2622, 0.2),
    gemRed: m('gemRed', 0xb3122b, 0.12), gemBlue: m('gemBlue', 0x1f49b8, 0.12), gemGreen: m('gemGreen', 0x178a5b, 0.12),
    gemYellow: m('gemYellow', 0xe0b030, 0.12), gemPale: m('gemPale', 0x9fd3e0, 0.12), gemViolet: m('gemViolet', 0x7c4bb0, 0.12),
    dark: m('dark', 0x14100c, 1),
  };
}
