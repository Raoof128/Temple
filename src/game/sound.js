// Every sound is made here with WebAudio: no files. Off until someone turns it on.
export function createSound(on = false) {
  let ctx = null, out = null, wind = null, enabled = on;
  function start() {
    if (ctx) return ctx.state === 'suspended' && ctx.resume();
    const AC = globalThis.AudioContext ?? globalThis.webkitAudioContext; if (!AC) return;
    ctx = new AC(); out = ctx.createGain(); out.gain.value = 0.5; out.connect(ctx.destination);
  }
  const noise = (secs) => { const b = ctx.createBuffer(1, ctx.sampleRate * secs, ctx.sampleRate), d = b.getChannelData(0); for (let i = 0; i < d.length; i++) d[i] = Math.random() * 2 - 1; const s = ctx.createBufferSource(); s.buffer = b; return s; };
  const env = (peak, attack, hold, release, at = ctx.currentTime) => { const g = ctx.createGain(); g.gain.setValueAtTime(0.0001, at); g.gain.exponentialRampToValueAtTime(peak, at + attack); g.gain.setValueAtTime(peak, at + attack + hold); g.gain.exponentialRampToValueAtTime(0.0001, at + attack + hold + release); g.connect(out); return g; };
  const filter = (type, f, q = 1) => { const x = ctx.createBiquadFilter(); x.type = type; x.frequency.value = f; x.Q.value = q; return x; };
  const sounds = {
    tap() { for (const [f, v] of [[640, 0.25], [1710, 0.09], [2930, 0.04]]) { const o = ctx.createOscillator(), g = env(v, 0.002, 0, 0.16); o.frequency.value = f; o.connect(g); o.start(); o.stop(ctx.currentTime + 0.25); } const n = noise(0.05); n.connect(filter('bandpass', 1800)).connect(env(0.3, 0.001, 0, 0.04)); n.start(); },
    cloth() { const n = noise(0.6), f = filter('bandpass', 900, 0.6); f.frequency.linearRampToValueAtTime(2600, ctx.currentTime + 0.4); n.connect(f).connect(env(0.12, 0.12, 0.05, 0.35)); n.start(); },
    crack() { const n = noise(0.3); n.connect(filter('lowpass', 1400)).connect(env(0.7, 0.002, 0.01, 0.2)); n.start(); const o = ctx.createOscillator(), g = env(0.3, 0.004, 0, 0.3); o.type = 'triangle'; o.frequency.setValueAtTime(170, ctx.currentTime); o.frequency.exponentialRampToValueAtTime(50, ctx.currentTime + 0.25); o.connect(g); o.start(); o.stop(ctx.currentTime + 0.4); },
    horn() { // a long silver trumpet: one note, brightening as it swells
      const t = ctx.currentTime, f = filter('lowpass', 500, 0.8), g = env(0.2, 0.09, 0.9, 0.5); f.frequency.linearRampToValueAtTime(2400, t + 0.25); f.frequency.linearRampToValueAtTime(900, t + 1.4); f.connect(g);
      for (const d of [-5, 0, 4]) { const o = ctx.createOscillator(); o.type = 'sawtooth'; o.frequency.setValueAtTime(286, t); o.frequency.exponentialRampToValueAtTime(293.7, t + 0.07); o.detune.value = d; o.connect(f); o.start(); o.stop(t + 1.7); }
    },
  };
  // A street heard from a little way off: a dozen voices with no words in them, and feet on grit.
  let street = null;
  function crowdLoop() {
    const rate = 16000, secs = 14, n = rate * secs, b = ctx.createBuffer(2, n, rate), rnd = Math.random;
    for (let v = 0; v < 13; v++) {
      const base = v % 3 ? 95 + rnd() * 45 : 180 + rnd() * 60, pan = rnd(), loud = 0.25 + rnd() * 0.75, L = b.getChannelData(0), R = b.getChannelData(1); let i = Math.floor(rnd() * rate), ph = 0, a1 = 0, a2 = 0, b1 = 0, b2 = 0;
      while (i < n) { // one breath of talk, then a pause
        const words = 4 + Math.floor(rnd() * 9);
        for (let w = 0; w < words && i < n; w++) {
          const len = Math.floor(rate * (0.09 + rnd() * 0.13)), f1 = 320 + rnd() * 420, f2 = 900 + rnd() * 1100, p = base * (1.12 - (0.22 * w) / words) * (0.94 + rnd() * 0.12), r1 = Math.exp((-Math.PI * 110) / rate), r2 = Math.exp((-Math.PI * 170) / rate), c1 = 2 * r1 * Math.cos((2 * Math.PI * f1) / rate), c2 = 2 * r2 * Math.cos((2 * Math.PI * f2) / rate);
          for (let k = 0; k < len && i < n; k++, i++) { ph += p / rate; let x = (rnd() - 0.5) * 0.08; if (ph > 1) { ph -= 1; x += 1; } const e = Math.sin((Math.PI * k) / len) ** 0.7, y = x * e + c1 * a1 - r1 * r1 * a2; a2 = a1; a1 = y; const z = x * e + c2 * b1 - r2 * r2 * b2; b2 = b1; b1 = z; const s = (y * 0.030 + z * 0.018) * loud; L[i] += s * (1 - pan); R[i] += s * pan; }
        }
        i += Math.floor(rate * (0.5 + rnd() * 2.6));
      }
    }
    for (let s = 0; s < 75; s++) { const at = Math.floor(rnd() * (n - 2400)), g = 0.02 + rnd() * 0.05, ch = b.getChannelData(s % 2); let y = 0; for (let k = 0; k < 1900; k++) { y += 0.35 * ((rnd() - 0.5) * (rnd() > 0.6 ? 1.6 : 0.4) - y); ch[at + k] += y * g * Math.exp(-k / 420) * Math.min(1, k / 60); } }
    return b;
  }
  return {
    street(v) {
      if (!v || !enabled) { if (street) { const w = street; street = null; w.g.gain.setTargetAtTime(0, ctx.currentTime, 0.4); setTimeout(() => w.s.stop(), 2500); } return; }
      try { start(); if (!ctx || street) return; const s = ctx.createBufferSource(), g = ctx.createGain(); s.buffer = crowdLoop(); s.loop = true; g.gain.value = 0; g.gain.setTargetAtTime(0.9, ctx.currentTime, 1.2); s.connect(filter('lowpass', 2600)).connect(g).connect(out); s.start(); street = { s, g }; } catch { /* sound is never needed */ }
    },
    get on() { return enabled; },
    set(v) { enabled = v; if (v) { start(); this.wind(true); } else this.wind(false); },
    play(name) { if (!enabled) return; try { start(); if (ctx) sounds[name]?.(); } catch { /* sound is never needed */ } },
    wind(v) {
      if (!v || !enabled) { if (wind) { const w = wind; wind = null; w.g.gain.setTargetAtTime(0, ctx.currentTime, 0.8); setTimeout(() => w.stop(), 4000); } return; }
      try { start(); if (!ctx || wind) return; const n = noise(6), f = filter('lowpass', 320), g = ctx.createGain(), o = ctx.createOscillator(), d = ctx.createGain(); n.loop = true; g.gain.value = 0; g.gain.setTargetAtTime(0.06, ctx.currentTime, 1.5); o.frequency.value = 0.09; d.gain.value = 0.025; o.connect(d).connect(g.gain); n.connect(f).connect(g).connect(out); n.start(); o.start(); wind = { g, stop() { n.stop(); o.stop(); } }; } catch { /* sound is never needed */ }
    },
  };
}
