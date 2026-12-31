"""People of the city: light walking figures, drawn many times over in the browser.

  python build_crowd.py <id> sim        dress the figure and walk it until the cloth repeats (cached)
  python build_crowd.py <id> look OUT   contact sheet of the dressed walk, no render lock
  python build_crowd.py <id> web        light copy for the page: public/assets/crowd/<id>.bin and .jpg, and its line in crowd/index.json

A figure is not a skeleton in the page: every point has a row of positions, one for each of the FRAMES moments of the walk, kept in a
texture. The graphics card looks them up, so one draw call can show hundreds of people, each at a moment of their own.

They are invented, unnamed people. Nothing here comes from a verse, and none of them belongs inside the holy rooms.
"""
import json, math, pathlib, sys, time
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import numpy as np
import people_lib as P, figure_lib as F, build_people as B
from people_lib import unit
from crowd_walk import Gait, Stand, report

SIM = P.HERE / "crowd"; SIM.mkdir(exist_ok=True); FRAMES = 24


class Walker(B.Figure):
    """A figure without a station: it stands, is dressed, and walks on the spot."""
    walk = {}; wrap = False; bearded = 0.0; grey = 0.0; faces = {k: ({}, {}) for k in B.POSES}; settle_cycles = 2; drag = 3.2; belted = True; stands = False; extra = False; ease = 1.06; settle = .22; stiff = 7e-6; blouse = .02; chin = {}; belt_h = .050
    def __init__(self): self.p = P.Person({"warp": P.soften_chest, **self.spec}); self.st = {}; self.gait = (Stand if self.stands else Gait)(self.p, **self.walk); self.rng = np.random.default_rng(self.seed); self.poses()
    def poses(self):
        self.st = {"dress": P.arms_out(self.p)}; self.set(self.stand("L", 0, 2, 0, 0), 3)
        for s, k in (("R", -1), ("L", 1)): self.hand(s, (.27 * k, -.06, .86 * self.spec["metres"] / 1.7), (0, -.2, -1), (-k, .2, 0), self.SOFT, (.8 * k, .5, 0))
        self.st["wrap"] = self.p.state(); return self.st

    def simulate(self, force=False):
        """Cloth positions over one repeating cycle: name -> (FRAMES, points, 3)."""
        keep = SIM / f"{self.id}.npz"
        if keep.exists() and not force: return dict(np.load(keep))
        p, s, g = self.p, self.st, self.gait; X0, flat, f, uv, _ = self.cut(); row = self.belt_row(flat); band = np.full(len(X0), -1.0); full = 2 * np.ptp(flat[row][:, 0]); girth = self.girth(); t0 = time.time()
        if self.belted: band[row] = .008
        d = P.Drape(p, gap=.0045, mu=self.settle); d.add("tunic", X0, flat, f, bend=self.stiff); d.ready(); d.go(s["dress"], s["dress"], .5, grav=7); d.mu = .3; d.go(s["dress"], s["wrap"], .9)
        if self.belted: d.tie("tunic", row, s["wrap"], girth, lift=self.blouse)
        d.go(s["wrap"], s["wrap"], .3); R = d.get("tunic"); self.worn = R; print(f"dressed, {len(R)} points, {time.time() - t0:.0f} s", flush=True)
        e = P.Drape(p, gap=.0045, mu=.4); e.add("tunic", R, flat, f, bend=self.stiff, band=band); L = self.layers()
        for l in L: e.add(l["name"], l["X"], l["flat"], l["f"], **{k: v for k, v in l.items() if k in ("bend", "gap", "mass", "noarms", "band", "stretch", "shear")})
        e.ready()
        if self.belted: m = np.zeros(e.n, bool); m[:len(row)] = row; q = m[e.i[:, 0]] & m[e.i[:, 1]] & (np.abs(e.u[e.i[:, 0], 2] - e.u[e.i[:, 1], 2]) < .004); e.r[q] *= min(1, girth / full)
        clock = [0]; p.set_state(s["wrap"])
        def follow(x0, i, loc): return lambda: x0 * (1 - min(1, clock[0] / 24)) + (p.h[i] + p.R[i] @ loc) * min(1, clock[0] / 24)
        for l in L:
            a, _ = e.span[l["name"]]
            for k, (bone, to) in l["pins"].items(): i = p.ix[bone]; e.w[a + k] = 0; e.pin[a + k] = follow(l["X"][k], i, p.R[i].T @ (np.asarray(to) - p.h[i]))
        step = e.step
        def tick(*x, **kw): clock[0] += 1; step(*x, **kw)
        e.step = tick
        if L: e.go(s["wrap"], s["wrap"], .9, damp=2.0)
        n = int(round(g.period * 60)); start = g.set(0.0); e.go(s["wrap"], start, .5); a = e.body(); rec = []
        for k in range(1, n * (self.settle_cycles + 1) + n // 4 + 1):
            g.set(k / n); b = e.body(); e.step(a, b, sub=9, damp=self.drag); a = b
            if k > n * self.settle_cycles - 1: rec.append(e.x.copy())
        assert np.isfinite(e.x).all(), "cloth blew up"
        rec = np.array(rec, float); m = n // 4; cyc = rec[:n].copy(); w = np.linspace(0, 1, m + 1)[:m, None, None]; gap = np.linalg.norm(rec[n:n + m] - rec[:m], axis=2); cyc[:m] = rec[n:n + m] * (1 - w) + rec[:m] * w  # the start of the cycle takes over from its own end, so the loop has no jump
        print(f"walked, {time.time() - t0:.0f} s; before the join the cycle missed itself by {np.median(gap) * 1000:.0f} mm (worst twentieth {np.percentile(gap, 95) * 1000:.0f} mm)", flush=True)
        at = np.arange(FRAMES) / FRAMES * n; i = at.astype(int); u = (at - i)[:, None, None]; cyc = cyc[i % n] * (1 - u) + cyc[(i + 1) % n] * u; out = {k: cyc[:, a:b].astype(np.float32) for k, (a, b) in e.span.items()}; np.savez(keep, **out); return out

    def belt(self, X):
        """The sash round the tunic at one frame: a short tube laid over the drawn-in row."""
        fl = self.cut()[1]; row = self.belt_row(fl); q = X[row]; c = (q[:, :2].max(0) + q[:, :2].min(0)) / 2; t = np.linspace(-np.pi, np.pi, 24, endpoint=False); r0 = np.hypot(*(q[:, :2] - c).T); body = X[(np.abs(fl[:, 0]) < self.tunic.get("half", .335) * .9) & (np.abs(fl[:, 2] - self.belt_z) < .10)]; body = body[np.hypot(*(body[:, :2] - c).T) < np.percentile(r0, 98) + .03]
        ang = lambda p_: np.arctan2(p_[:, 0] - c[0], p_[:, 1] - c[1]); A = t; far = lambda a, b: np.abs(np.angle(np.exp(1j * (a[None] - b[:, None])))); Z = np.array([np.median(q[k, 2]) if k.any() else np.median(q[:, 2]) for k in far(ang(q), A) < .3]); an = ang(body); r = np.hypot(*(body[:, :2] - c).T); d = far(an, A)
        R = np.array([r[(d[i] < .17) & (np.abs(body[:, 2] - Z[i]) < self.belt_h * .55)].max(initial=np.median(r[:1])) for i in range(24)]); w = np.array([1, 2, 1]) / 4; R, Z = (np.convolve(np.r_[a[-1], a, a[0]], w, "valid") for a in (R, Z)); h = self.belt_h / 2
        V = np.concatenate([np.stack([c[0] + (R + o) * np.sin(A), c[1] + (R + o) * np.cos(A), Z + z], 1) for o, z in ((.004, h), (.013, h * .6), (.013, -h * .6), (.004, -h))]); i = np.arange(24 * 3); j = (i % 24 + 1) % 24 + i // 24 * 24; return V, np.stack([i, i + 24, j + 24, j], 1)


CAST = {}
def person(c): CAST[c.id] = c; return c


MEN = dict(cell=.023, half=.335, hem=.385, sleeve=.50, cuff=.13)


@person
class Man1(Walker):
    """A man of about forty on an errand."""
    id = "man1"; seed = 11; tone = (.33, .19, .115); belt_z = 1.0; tunic = dict(MEN, bottom=.13, hem=.41); wrap = True; bearded = .9; paint = str(B.MID)
    spec = dict(sex=1, age=.62, muscle=.5, weight=.48, height=.5, metres=1.70, race=(.6, .2, .2), shape={"nose/nose-hump-incr": .4, "nose/nose-scale-vert-incr": .3}); walk = dict(speed=1.10, period=1.12)


@person
class Man2(Walker):
    """A young labourer, bareheaded, tunic to the knee, quick on his feet."""
    id = "man2"; seed = 12; tone = (.27, .15, .088); belt_z = 1.03; tunic = dict(MEN, bottom=.42, sleeve=.44, half=.345); thatch = .9; bearded = .45; paint = str(B.YOUNG)
    spec = dict(sex=1, age=.50, muscle=.72, weight=.42, height=.6, metres=1.75, race=(.5, .35, .15), shape={"nose/nose-scale-vert-incr": .2, "chin/chin-prominent-incr": .3}); walk = dict(speed=1.28, period=1.06, arm=1.1)


@person
class Elder(Walker):
    """An old man in a long robe, in no hurry at all."""
    id = "elder"; seed = 13; tone = (.36, .22, .14); belt_z = .95; tunic = dict(MEN, bottom=.06, hem=.44, sleeve=.58, cuff=.15); wrap = True; bearded = 1.5; grey = .8; paint = str(B.OLD)
    spec = dict(sex=1, age=.90, muscle=.35, weight=.55, height=.4, metres=1.64, race=(.6, .15, .25), shape={"nose/nose-hump-incr": .7, "head/head-fat-decr": .3}); walk = dict(speed=.74, period=1.28, lean=8, arm=.55, crouch=.035)


@person
class Woman1(Walker):
    """A woman going to market under a long head cloth."""
    id = "woman1"; seed = 14; paint = str(P.SK / "onlytheghosts_young_eurasian_female/young_eurasian_female_diffuse.png"); tone = (.34, .20, .125); belt_z = 1.0; tunic = dict(cell=.023, half=.335, hem=.46, bottom=.05, sleeve=.56, cuff=.14); belt_h = .035
    spec = dict(sex=0, age=.55, muscle=.42, weight=.50, height=.5, metres=1.58, race=(.65, .15, .2)); walk = dict(speed=.96, period=1.10, width=.065, arm=.7)
    def layers(self): return [self.headcloth("shawl", -.60, .60, .86, cell=.023, bend=1.2e-5)]


@person
class Woman2(Walker):
    """A mother of grown children, broad and unhurried."""
    id = "woman2"; seed = 15; paint = str(P.SK / "onlytheghosts_middle_aged_eurasian_female/middleage_eurasian_female_diffuse.png"); tone = (.29, .165, .10); belt_z = .96; tunic = dict(cell=.023, half=.37, hem=.48, bottom=.05, sleeve=.56, cuff=.15); belt_h = .035
    spec = dict(sex=0, age=.72, muscle=.45, weight=.74, height=.45, metres=1.56, race=(.55, .3, .15)); walk = dict(speed=.86, period=1.16, width=.075, arm=.6, sway=.026)
    def layers(self): return [self.headcloth("shawl", -.66, .78, .74, cell=.023, bend=1.2e-5)]


@person
class Boy(Walker):
    """A boy of about ten who has been told not to run."""
    id = "boy"; seed = 16; paint = str(P.SYS / "skins/young_caucasian_male2/young_lightskinned_male_diffuse2.png"); tone = (.34, .195, .12); belt_z = .81; tunic = dict(cell=.020, half=.26, hem=.32, bottom=.19, sleeve=.38, cuff=.115, neck=.066); thatch = .9; belt_h = .035
    spec = dict(sex=1, age=.20, muscle=.45, weight=.45, height=.5, metres=1.36, race=(.6, .2, .2)); walk = dict(speed=1.12, period=.90, arm=1.25, bob=.020, width=.065)


@person
class Man3(Walker):
    """A porter of the market, dark and strong, with a cloth round his head."""
    id = "man3"; seed = 17; tone = (.17, .088, .050); belt_z = 1.04; tunic = dict(MEN, bottom=.36, half=.36, sleeve=.40, cuff=.14); wrap = True; bearded = .7; paint = str(P.SYS / "skins/middleage_african_male/middleage_darkskinned_male_diffuse.png")
    spec = dict(sex=1, age=.58, muscle=.80, weight=.58, height=.65, metres=1.77, race=(.2, .7, .1), shape={"nose/nose-scale-horiz-incr": .2}); walk = dict(speed=1.14, period=1.12, sway=.03)


@person
class Man4(Walker):
    """A thin young scribe's boy grown tall, always a little late."""
    id = "man4"; seed = 18; extra = True; tone = (.37, .225, .14); belt_z = 1.03; tunic = dict(MEN, bottom=.20, half=.325); thatch = .9; bearded = .25; paint = str(P.SYS / "skins/young_asian_male/young_lightskinned_male_diffuse3.png")
    spec = dict(sex=1, age=.44, muscle=.42, weight=.34, height=.65, metres=1.76, race=(.6, .1, .3), shape={"nose/nose-hump-incr": .2, "head/head-fat-decr": .4}); walk = dict(speed=1.36, period=1.04, arm=1.0)


@person
class Woman3(Walker):
    """A young woman who knows everybody in the street."""
    id = "woman3"; seed = 19; paint = str(P.SYS / "skins/young_african_female/young_darkskinned_female_diffuse.png"); tone = (.205, .108, .062); belt_z = 1.02; tunic = dict(cell=.023, half=.33, hem=.46, bottom=.06, sleeve=.52, cuff=.14); belt_h = .035
    spec = dict(sex=0, age=.48, muscle=.46, weight=.45, height=.55, metres=1.63, race=(.3, .6, .1)); walk = dict(speed=1.04, period=1.08, width=.062, arm=.75, sway=.022)
    def layers(self): return [self.headcloth("shawl", -.58, .62, .70, cell=.023, bend=1.2e-5)]


@person
class Woman4(Walker):
    """A grandmother. The street makes room."""
    id = "woman4"; seed = 20; extra = True; paint = str(P.SYS / "skins/old_caucasian_female/old_lightskinned_female_diffuse.png"); tone = (.36, .22, .145); belt_z = .93; tunic = dict(cell=.023, half=.35, hem=.47, bottom=.05, sleeve=.55, cuff=.15); belt_h = .035
    spec = dict(sex=0, age=.92, muscle=.35, weight=.60, height=.35, metres=1.51, race=(.6, .15, .25), shape={"nose/nose-hump-incr": .4}); walk = dict(speed=.66, period=1.24, width=.075, lean=9, arm=.45, crouch=.03)
    def layers(self): return [self.headcloth("shawl", -.62, .68, .82, cell=.023, bend=1.2e-5)]


@person
class Girl(Walker):
    """A girl of about eight, sent for bread."""
    id = "girl"; seed = 23; paint = str(P.SYS / "skins/young_caucasian_female2/young_lightskinned_female_diffuse2.png"); tone = (.33, .19, .118); belt_z = .745; tunic = dict(cell=.020, half=.26, hem=.32, bottom=.12, sleeve=.36, cuff=.11, neck=.064); belt_h = .030
    spec = dict(sex=0, age=.16, muscle=.42, weight=.46, height=.5, metres=1.27, race=(.6, .2, .2)); walk = dict(speed=1.02, period=.86, arm=1.1, bob=.020, width=.058)
    def layers(self): return [self.headcloth("shawl", -.42, .42, .46, cell=.021, bend=1.0e-5)]


@person
class Small(Walker):
    """A child of about six who keeps up, mostly."""
    id = "small"; seed = 24; extra = True; paint = str(P.SYS / "skins/young_caucasian_male/young_lightskinned_male_diffuse.png"); tone = (.30, .168, .102); belt_z = .66; tunic = dict(cell=.019, half=.245, hem=.30, bottom=.16, sleeve=.31, cuff=.105, neck=.062); thatch = .9; belt_h = .028
    spec = dict(sex=1, age=.115, muscle=.42, weight=.50, height=.5, metres=1.13, race=(.5, .3, .2)); walk = dict(speed=.98, period=.78, arm=1.2, bob=.020, width=.056)


@person
class Trader(Man1):
    """A trader who stands and explains, with one hand, why the price is fair."""
    id = "trader"; seed = 21; stands = True; settle_cycles = 1; tone = (.31, .18, .108); bearded = 1.1; walk = dict(period=6.0, talk=1.0)
    spec = dict(Man1.spec, age=.70, weight=.64, metres=1.68)


@person
class Listener(Woman1):
    """A woman who has heard that price before."""
    id = "listener"; seed = 22; stands = True; settle_cycles = 1; walk = dict(period=7.0, talk=0.0, side="L", turn=9)
    spec = dict(Woman1.spec, age=.62, weight=.58)


COL = dict(tunic=(.50, .42, .30), shawl=(.66, .60, .50), belt=(.24, .09, .06))
for c_ in CAST.values(): c_.colours = COL


def look(w, out, n=8):
    from PIL import Image
    c = w.simulate(); p = w.p; fb = P.base()["f"]; ft = w.cut()[2]; lay = {l["name"]: l["f"] for l in w.layers()}; ims = []
    for i in range(n):
        k = i * FRAMES // n; w.gait.set(k / FRAMES); v = p.deform(p.v0)[:P.NBODY]; X = c["tunic"][k].astype(float); items = [(v, fb, np.array(w.tone) * 1.6), (X, ft, w.colours["tunic"])] + [(c[q][k].astype(float), f, w.colours[q]) for q, f in lay.items()] + ([(*w.belt(X), w.colours["belt"])] if w.belted else [])
        for j, pos in enumerate(((3.6, -.6, 1.2), (-.9, -3.5, 1.2))): q = f"{out}_{j}_{i}.png"; P.quick(q, items, pos, (0, 0, .87), fov=31, w=340, h=500); ims.append((j, i, q))
    W = Image.new("RGB", (340 * n, 1000)); [W.paste(Image.open(q).convert("RGB").resize((340, 500)), (340 * i, 500 * j)) for j, i, q in ims]; W.save(out + ".jpg", quality=88)


# ================================================================ light copy
AW, AH = 1024, 512; HEAD, HAND, FOOT, EYE, LIMB = (0, 0, 680, 358), (684, 0, 1024, 164), (684, 166, 1024, 328), (684, 332, 748, 396), (752, 332, 1020, 508)  # patches of the sheet in pixels from the top left
SKIN, TUNIC, SHAWL, BELT, WRAP, HAIR, SOLE = range(7)  # what a point belongs to; the page colours each by itself
SCALE, LIFT = 1.25 / 32767, .85  # metres for one step of a stored number; heights are stored from LIFT


def in_box(uv, box, px):
    """Skin picture coordinates to a patch of the sheet."""
    u = (uv - box[:2]) / (np.array(box[2:]) - box[:2]); return np.stack([(px[0] + 1 + u[..., 0] * (px[2] - px[0] - 2)) / AW, (px[3] - 1 - u[..., 1] * (px[3] - px[1] - 2)) / AH], -1)


def sheet(w):
    """Colours of the skin: face with its beard or scalp, hands, feet, an eye."""
    from PIL import Image
    w.hair_kw = dict(grey=w.grey); w.maps(); rg = np.random.default_rng(w.seed); C, _ = P.headpos(); q = C.reshape(-1, 3); col = np.asarray(w.col, np.float32); hair = np.array([.038, .024, .016]) * (1 - w.grey) + np.array([.46, .42, .37]) * w.grey; streak = np.exp(P.field(col.shape[:2], 1.5, 14, w.seed + 5) * .45)[..., None]
    if w.bearded: m = np.clip(B.beard(q, 1.0, -.002), 0, 1).reshape(col.shape[:2]).astype(np.float32); m = P.blur(m, 5)[..., None] * min(1, .55 + .45 * w.bearded); col = col * (1 - m) + m * hair * streak
    if w.thatch or w.spec["sex"] == 0: m = P.blur(np.clip(B.scalp(q), 0, 1).reshape(col.shape[:2]).astype(np.float32), 5)[..., None] * .95; col = col * (1 - m) + m * hair * streak
    out = np.zeros((AH, AW, 3), np.float32) + np.asarray(w.tone, np.float32); srgb = lambda a: np.where(a <= .0031308, a * 12.92, 1.055 * np.clip(a, 1e-6, None) ** (1 / 2.4) - .055)
    def paste(a, px): a = np.asarray(Image.fromarray((np.clip(srgb(a[::-1]), 0, 1) * 255).astype(np.uint8)).resize((px[2] - px[0], px[3] - px[1]), Image.LANCZOS), np.float32) / 255; out[px[1]:px[3], px[0]:px[2]] = a
    out[:] = srgb(out); paste(col, HEAD)
    for n, px in (("hand", HAND), ("foot", FOOT)): im = Image.open(B.PACK / f"{w.id}_{n}.jpg").convert("RGB").resize((px[2] - px[0], px[3] - px[1]), Image.LANCZOS); out[px[1]:px[3], px[0]:px[2]] = np.asarray(im, np.float32) / 255
    n = EYE[2] - EYE[0]; g = (np.arange(n) + .5) / n * 2 - 1; r = np.hypot(*np.meshgrid(g, g))[..., None]; iris = np.asarray(w.iris) * 1.2; e = np.where(r < .20, .01, np.where(r < .46, iris * (.6 + r), np.array([.50, .45, .40]) * (1.1 - .5 * r))); out[EYE[1]:EYE[3], EYE[0]:EYE[2]] = srgb(e)
    out[LIMB[1]:LIMB[3], LIMB[0]:LIMB[2]] *= np.exp(P.field((LIMB[3] - LIMB[1], LIMB[2] - LIMB[0]), 2, 30, w.seed + 9) * .06)[..., None]
    return np.clip(out, 0, 1)


def body_parts(w):
    """What shows of the body, in rest pose: points, quads, corner coordinates on the sheet, nearest skin point of each. Hair and beard stand off the skin."""
    p = w.p; v = p.v0[:P.NBODY].copy(); f, ft, vt = p.f, p.ft, p.vt; W = p.W[:P.NBODY]; on = lambda *n: W[:, [i for k, i in p.ix.items() if k.startswith(n)]].sum(1); q = vt[ft]; n = F.vnormals(v, f); hf = P.head_faces()
    vu = np.zeros((P.NBODY, 2)); vu[f[hf].ravel()] = P.huv(vt[ft[hf]].reshape(-1, 2)); C, _ = P.headpos(); h = C.shape[:2]; ishead = np.zeros(P.NBODY, bool); ishead[f[hf].ravel()] = True; c = C[np.clip((vu[:, 1] * h[0]).astype(int), 0, h[0] - 1), np.clip((vu[:, 0] * h[1]).astype(int), 0, h[1] - 1)]
    grow = np.zeros(P.NBODY); rg = np.random.default_rng(w.seed)
    if w.bearded: grow = np.maximum(grow, np.clip(B.beard(c, 1.0, 0), 0, 1) * (.004 + .016 * w.bearded * P.smoothstep(-.055, -.10, c[:, 2])))
    if w.thatch or w.spec["sex"] == 0: grow = np.maximum(grow, np.clip(B.scalp(c), 0, 1) * (.016 if w.thatch else .006))
    grow = np.where(ishead, grow, 0); grow = grow * (1 + .10 * rg.normal(0, 1, len(grow))) if w.thatch else grow; v = v + n * grow[:, None] + np.outer(grow, [0, -.2, -.35]) * (c[:, 2] < -.04)[:, None]
    hide = np.clip(on("upperarm", "upperleg", "clavicle", "shoulder", "spine", "lowerleg01") - .2, 0, 1) * ~ishead; v = v - n * (hide * .006)[:, None]  # covered limbs draw back a little, so that they stay under the light cloth
    zn = p.H[p.ix["neck01"]][2]; limb = on("lowerarm", "upperarm02", "lowerleg", "upperleg02", "wrist", "finger", "metacarpal", "foot", "toe") > .5; bust = (v[:, 2] > zn - .13) & (np.abs(v[:, 0]) < .16); keep = hf | limb[f].all(1) | bust[f].all(1); box = lambda b: ((q[:, :, 0] > b[0]) & (q[:, :, 0] < b[2]) & (q[:, :, 1] > b[1]) & (q[:, :, 1] < b[3])).all(1)
    uv = np.empty(f.shape + (2,)); t = v[f]; uv[..., 0] = (LIMB[0] + 20 + 220 * np.abs((t[..., 0] * 3) % 2 - 1)) / AW; uv[..., 1] = (LIMB[1] + 10 + 150 * np.abs((t[..., 2] * 3) % 2 - 1)) / AH; out = []
    for m, b, px, share in ((hf, P.BOX, HEAD, .50), (box(P.HANDS), P.HANDS, HAND, .24), (box(P.FEET), P.FEET, FOOT, .10)): uv[m] = in_box(q[m], b, px); out.append((m & keep, share))
    rest = keep & ~np.logical_or.reduce([m for m, _ in out]); out.append((rest, .16)); return v, f, uv, out


def thin(v, f, uv, n, weight=None):
    """Edge collapse that keeps the picture coordinates. Returns points, triangles and corner coordinates."""
    import bpy
    use, inv = np.unique(f, return_inverse=True); o = F.obj("thin", F.mesh("thin", v[use], inv.reshape(f.shape), uv.reshape(-1, 2))); m = o.modifiers.new("d", "DECIMATE"); o.data.calc_loop_triangles(); m.ratio = min(1, n / len(o.data.loop_triangles)); m.use_collapse_triangulate = True; e = F.baked(o); me = e.data; me.calc_loop_triangles(); k = len(me.loop_triangles); a, b = np.empty(k * 3, np.int32), np.empty(k * 3, np.int32); me.loop_triangles.foreach_get("vertices", a); me.loop_triangles.foreach_get("loops", b); u = np.empty(len(me.loops) * 2, np.float32); me.uv_layers[0].data.foreach_get("uv", u); r = F.co(me), a.reshape(-1, 3), u.reshape(-1, 2)[b].reshape(-1, 3, 2)
    for x in (e, o): bpy.data.objects.remove(x)
    return r


def snapped(X, f, uv, n):
    """Thin a cloth, then move every point left to the nearest point of the full cloth: its path through the walk is then known exactly."""
    v, t, u = thin(X, f, uv, n); _, j = F.cKDTree(X).query(v); t = j[t]; ok = (t[:, 0] != t[:, 1]) & (t[:, 1] != t[:, 2]) & (t[:, 0] != t[:, 2]); return t[ok], u[ok]


def head_wrap(w):
    """A long strip wound three times round the head, its fringed end hanging by the ear, as Judean men wear it on the Lachish reliefs. Rest pose."""
    p = w.p; v = p.v0[:P.NBODY]; H = v[p.W[:P.NBODY, p.ix["head"]] > .9]; top = H[:, 2].max(); c = np.array([H[:, 0].mean(), (H[:, 1].max() + H[H[:, 2] > top - .08][:, 1].min()) / 2]); n = 28; A = np.linspace(0, 2 * np.pi, n, endpoint=False); V, Q, S_ = [], [], []; b = 0
    def rad(a, z): d = np.stack([np.sin(a), np.cos(a)], 1); e = H[:, :2] - c; return np.array([(lambda m: np.hypot(*e[m].T).max() if m.any() else .06)((np.abs(H[:, 2] - k) < .012) & (e @ g > np.hypot(*e.T) * .96)) for g, k in zip(d, z)])
    for k, (z0, wide, tx, ty, off) in enumerate(((top - .092, .050, .10, .22, .004), (top - .072, .052, -.14, .20, .009), (top - .050, .050, .05, .10, .010))):
        rows = []
        for s_, o in ((-.5, 0), (-.36, .009), (0, .013), (.36, .009), (.5, -.002)): z = z0 + s_ * wide + ty * .09 * np.cos(A) * -1 + tx * .08 * np.sin(A); r = rad(A, np.minimum(z, top - .012)); r = np.convolve(np.r_[r[-2:], r, r[:2]], np.ones(5) / 5, "valid") + off + o; rows.append(np.stack([c[0] + r * np.sin(A), c[1] + r * np.cos(A), z], 1)); S_.append(np.stack([A * .1, np.full(n, s_ * wide)], 1))
        V.append(np.concatenate(rows)); i = np.arange(4 * n); j = (i % n + 1) % n + i // n * n; Q.append(np.stack([i, j, j + n, i + n], 1) + b); b += 5 * n
    r = np.linspace(0, 1, 5); G = [np.array([[c[0], c[1], top + .014]])]; dome = []  # cloth over the crown
    for t in r[1:]: R = rad(A, np.full(n, top - .012 - .05 * t ** 2)) * t + .008; dome.append(np.stack([c[0] + R * np.sin(A), c[1] + R * np.cos(A), np.full(n, top + .014 - .055 * t ** 2.2)], 1))
    D = np.concatenate([np.repeat(G[0], n, 0)] + dome); i = np.arange(4 * n); j = (i % n + 1) % n + i // n * n; V.append(D); S_.append(D[:, :2] - c); Q.append(np.stack([i, i + n, j + n, j], 1) + b); b += len(D)
    y = np.linspace(-.018, .022, 4); z = np.linspace(top - .085, top - .27, 6); x = c[0] + rad(np.array([np.pi / 2]), np.array([top - .10]))[0] + .012; Y, Z = np.meshgrid(y, z); V.append(np.stack([x + .012 * np.sin((Z.ravel() - top) * 22) - .02 * np.clip((top - .16 - Z.ravel()) / .1, 0, 1), c[1] - .005 + Y.ravel() * (1 + 2 * (top - .085 - Z.ravel())), Z.ravel()], 1)); S_.append(np.stack([Y.ravel(), Z.ravel()], 1)); i = np.arange(24).reshape(6, 4)[:-1, :-1].ravel(); Q.append(np.stack([i, i + 1, i + 5, i + 4], 1) + b)
    return np.concatenate(V), np.concatenate(Q), np.concatenate(S_)


def octa(n):
    """A direction in two bytes, packed in one 16 bit number."""
    n = n / np.maximum(np.abs(n).sum(-1, keepdims=True), 1e-9); e = np.where(n[..., 2:3] < 0, (1 - np.abs(n[..., [1, 0]])) * np.where(n[..., :2] >= 0, 1, -1), n[..., :2]); k = np.clip(np.round((e * .5 + .5) * 255), 0, 255).astype(np.int32); return (k[..., 0] * 256 + k[..., 1] - 32768).astype(np.int16)


def web(w):
    """Three light copies (near, middle, far) with every point's path through the walk."""
    from PIL import Image; from mathutils.bvhtree import BVHTree; from mathutils import Vector
    p, c, g = w.p, w.simulate(), w.gait; v0, f, uv, parts = body_parts(w); fl, tf, tuv = w.cut()[1:4]; lays = {l["name"]: l for l in w.layers()}; W = p.W[:P.NBODY]; wv = head_wrap(w) if w.wrap else None; hi = p.ix["head"]; ek = {}
    A, E = np.meshgrid(np.linspace(0, 2 * np.pi, 10, endpoint=False), np.linspace(0, 1.35, 4)); eye0 = np.stack([np.sin(E) * np.cos(A), -np.cos(E), np.sin(E) * np.sin(A)], -1).reshape(-1, 3); ei = np.arange(30); ej = (ei % 10 + 1) % 10 + ei // 10 * 10; ef = np.stack([ei, ei + 10, ej + 10, ej], 1); er = {s: np.linalg.norm(p.v0[a:b] - p.eye[s], axis=1).max() for s, a, b in (("L", 14598, 14670), ("R", 14670, 14742))}
    path = {k: [] for k in ("body", "tunic", "belt", "wrap", "eyes", *lays)}; nor = {k: [] for k in path}; faces = {"body": f, "tunic": tf, "eyes": np.concatenate([ef, ef + 40]), **{k: l["f"] for k, l in lays.items()}}
    if w.wrap: faces["wrap"] = wv[1]
    for k in range(FRAMES):
        g.set(k / FRAMES); M = p.mats(); now = {"body": F.deform(v0, W, M), "tunic": c["tunic"][k].astype(float), **{n: c[n][k].astype(float) for n in lays}, "eyes": np.concatenate([p.eye[s] + eye0 * er[s] * 1.0 for s in "LR"]) @ M[hi, :3, :3].T + M[hi, :3, 3]}
        if w.belted: now["belt"], faces["belt"] = w.belt(now["tunic"])
        if w.wrap: now["wrap"] = wv[0] @ M[hi, :3, :3].T + M[hi, :3, 3]
        for n, x in now.items(): path[n].append(x); nor[n].append(F.vnormals(x, faces[n]))
    names = [n for n in path if path[n]]; path = {n: np.array(path[n]) for n in names}; nor = {n: np.array(nor[n]) for n in names}
    c0 = path["body"][0].mean(0)[:2]
    for n in names:  # normals look outward
        x, m = path[n][0], nor[n][0]; o = (m[:, :2] * (x[:, :2] - (x[:, :2].max(0) + x[:, :2].min(0)) / 2)).sum()
        if o < 0: nor[n] = -nor[n]; faces[n] = faces[n][:, ::-1]; uv = uv[:, ::-1] if n == "body" else uv; tuv = tuv.reshape(-1, 4, 2)[:, ::-1].reshape(-1, 2) if n == "tunic" else tuv; lays.get(n, {}).update(uv=lays[n]["uv"].reshape(-1, 4, 2)[:, ::-1].reshape(-1, 2)) if n in lays else None
    if n_flip := (faces["body"] is not f): f = faces["body"]
    edge = {n: np.unique((lambda e: e[np.isin(np.sort(e, 1) @ [1, 10 ** 6], (lambda k, c: k[c == 1])(*np.unique(np.sort(e, 1) @ [1, 10 ** 6], return_counts=True)))].ravel())(np.concatenate([faces[n][:, [i, (i + 1) % 4]] for i in range(4)]))) for n in names if n in ("tunic", *lays)}
    def tuck(inner, outer, gap, out=False):  # what lies under a cloth stays under it, and a sash stays on top; the cloth's own edges are left alone
        for k in range(FRAMES):
            x, S_, N_ = path[inner][k], path[outer][k], nor[outer][k]; d, j = F.cKDTree(S_).query(x); o = ((x - S_[j]) * N_[j]).sum(1); m = (d < .075) & ~np.isin(j, edge[outer]) & ((o < gap) if out else (o > -gap)); x[m] += N_[j[m]] * ((gap if out else -gap) - o[m])[:, None]
    if w.belted: tuck("belt", "tunic", .004, True)
    tuck("body", "tunic", .008)
    for l in lays: [tuck(n, l, g_) for n, g_ in (("tunic", .012), ("belt", .008), ("body", .016)) if n in path]
    shade = {}; rays = np.random.default_rng(1).normal(size=(20, 3)); rays /= np.linalg.norm(rays, axis=1)[:, None]; rays[:, 2] = np.abs(rays[:, 2]) * .9 + .1  # how much open sky a point sees, over two moments of the walk
    for k in (0, FRAMES // 4):
        allv = np.concatenate([path[n][k] for n in names if n != "eyes"]); of = np.cumsum([0] + [len(path[n][k]) for n in names if n != "eyes"]); tree = BVHTree.FromPolygons(allv.tolist(), np.concatenate([faces[n] + a for n, a in zip([n for n in names if n != "eyes"], of)]).tolist())
        for n in names:
            x, m = path[n][k], nor[n][k]; s = np.zeros(len(x))
            for i in range(len(x)):
                a = Vector(x[i] + m[i] * .004); see = 0; tot = 0
                for r in rays:
                    d = r @ m[i]
                    if d > .05: tot += d; see += d * (tree.ray_cast(a, Vector(r), .5)[0] is None)
                s[i] = see / tot if tot else 1
            shade[n] = shade.get(n, 0) + s / 2
    def level(total):
        T, U_, vid, part, ao, rows, norm = [], [], [], [], [], [], []; b = 0; share = {"body": .42, "tunic": .36, "shawl": .22}
        def add(n, t, u, kind):
            nonlocal b
            key = np.concatenate([t.reshape(-1, 1), np.round(u.reshape(-1, 2) * 8192).astype(np.int64)], 1); _, a, inv = np.unique(key, axis=0, return_index=True, return_inverse=True); i = t.ravel()[a]; T.append(inv.ravel().reshape(-1, 3) + b); U_.append(u.reshape(-1, 2)[a]); part.append(np.full(len(a), kind) if np.isscalar(kind) else kind[i]); ao.append(shade[n][i]); rows.append(path[n][:, i]); norm.append(nor[n][:, i]); b += len(a)
        tri = lambda q: np.concatenate([q[:, [0, 1, 2]], q[:, [0, 2, 3]]]); foot = np.where((v0[:, 2] < .013) & (W[:, [i for k, i in p.ix.items() if k.startswith(("foot", "toe"))]].sum(1) > .5), SOLE, SKIN); tree = F.cKDTree(v0); lost = 0 if "shawl" in lays else share["shawl"] / 2
        for m, sh in parts: x, t, u = thin(v0, f[m], uv[m], total * (share["body"] + lost) * sh); _, j = tree.query(x); t = j[t]; ok = (t[:, 0] != t[:, 1]) & (t[:, 1] != t[:, 2]) & (t[:, 0] != t[:, 2]); add("body", t[ok], u[ok], foot)
        add("tunic", *snapped(path["tunic"][0], tf if not n_flip else faces["tunic"], tuv, total * (share["tunic"] + lost)), TUNIC)
        for n, l in lays.items(): add(n, *snapped(path[n][0], faces[n], l["uv"], total * share["shawl"]), SHAWL)
        flat = lambda q: np.stack([np.arange(len(q)) * 0., np.arange(len(q)) * 0.], 1)
        if w.belted: q = tri(faces["belt"]); A = np.arange(len(path["belt"][0])); add("belt", q, np.stack([A % 24 * .035, A // 24 * .02], 1)[q], BELT)
        if w.wrap: q = tri(faces["wrap"]); q, u = (q, wv[2][q]) if total > 3000 else snapped(path["wrap"][0], faces["wrap"], wv[2][faces["wrap"]], 160 if total > 900 else 50); add("wrap", q, u, WRAP)
        if total > 900: q = tri(faces["eyes"]); e = np.concatenate([eye0, eye0]); u = np.stack([(EYE[0] + 32 + e[:, 0] * 30) / AW, (EYE[1] + 32 - e[:, 2] * 30) / AH], 1); add("eyes", q, u[q], SKIN)
        X = np.concatenate(rows, 1); N = np.concatenate(norm, 1); to = lambda a: np.stack([a[..., 0], a[..., 2], -a[..., 1]], -1); Y = to(X) - [0, LIFT, 0]; assert np.abs(Y).max() < SCALE * 32767, "a point lies outside the stored range"
        data = np.concatenate([np.round(Y / SCALE).astype(np.int16), octa(to(N))[..., None]], -1); return dict(T=np.concatenate(T).astype(np.uint16), uv=np.concatenate(U_).astype(np.float32), part=np.concatenate(part).astype(np.uint8), ao=np.clip(np.round(np.concatenate(ao) * 255), 0, 255).astype(np.uint8), data=data)
    out = P.core.ROOT.parent / "public/assets/crowd"; out.mkdir(exist_ok=True); blob = bytearray(); lods = []
    def put(a): at = len(blob); blob.extend(np.ascontiguousarray(a).tobytes()); blob.extend(b"\0" * (-len(blob) % 4)); return at
    for total in (6400, 1900, 480): l = level(total); n = len(l["uv"]); lods.append(dict(points=n, triangles=len(l["T"]), index=put(l["T"]), uv=put(l["uv"]), part=put(l["part"]), shade=put(l["ao"]), path=put(l["data"])))
    (out / f"{w.id}.bin").write_bytes(blob); Image.fromarray((sheet(w) * 255).astype(np.uint8)).save(out / f"{w.id}.jpg", quality=86, optimize=True); ix = out / "index.json"; d = json.loads(ix.read_text()) if ix.exists() else {"frames": FRAMES, "scale": SCALE, "lift": LIFT, "people": []}
    d["people"] = sorted([q for q in d["people"] if q["id"] != w.id] + [dict(id=w.id, stands=w.stands, speed=g.speed, period=g.period, height=w.spec["metres"], **({"extra": True} if w.extra else {}), lods=lods)], key=lambda q: q["id"]); ix.write_text(json.dumps(d, indent=1)); print(w.id, len(blob) // 1024, "KB,", [(l["points"], l["triangles"]) for l in lods], flush=True)


if __name__ == "__main__":
    w = CAST[sys.argv[1]](); jobs = sys.argv[2:]
    if "sim" in jobs: report(w.gait); w.poses(); w.simulate(force=True)
    if "look" in jobs: look(w, jobs[jobs.index("look") + 1])
    if "web" in jobs: web(w)
