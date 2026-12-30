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
  return {
    get on() { return enabled; },
    set(v) { enabled = v; if (v) { start(); this.wind(true); } else this.wind(false); },
    play(name) { if (!enabled) return; try { start(); if (ctx) sounds[name]?.(); } catch { /* sound is never needed */ } },
    wind(v) {
      if (!v || !enabled) { if (wind) { const w = wind; wind = null; w.g.gain.setTargetAtTime(0, ctx.currentTime, 0.8); setTimeout(() => w.stop(), 4000); } return; }
      try { start(); if (!ctx || wind) return; const n = noise(6), f = filter('lowpass', 320), g = ctx.createGain(), o = ctx.createOscillator(), d = ctx.createGain(); n.loop = true; g.gain.value = 0; g.gain.setTargetAtTime(0.06, ctx.currentTime, 1.5); o.frequency.value = 0.09; d.gain.value = 0.025; o.connect(d).connect(g.gain); n.connect(f).connect(g).connect(out); n.start(); o.start(); wind = { g, stop() { n.stop(); o.stop(); } }; } catch { /* sound is never needed */ }
    },
  };
}
