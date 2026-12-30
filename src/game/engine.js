// The game itself: a small state machine over the story data. No DOM here, so tests can play the whole thing.
//
// Phases:  'roam'  between jobs: look around, stop for a word, go on when ready
//          'talk'  a line, a quotation or a choice is on screen: now() says which
//          'job'   the job of the current scene is open: state.job holds it
//          'end'   the chapter has closed
import { KINDS } from './jobs.js';

export function createGame({ chapters, facts }, saved) {
  const byId = Object.fromEntries(chapters.map((c) => [c.id, c]));
  const state = { chapter: chapters[0].id, scene: 0, phase: 'roam', done: {}, verses: [], ended: {}, chats: {}, noticed: false, job: null, hints: 0, ...clean(saved) };
  let queue = [], after = null; // steps still to come, and what happens when they run out

  function clean(s) { // a save from an older version, or a damaged one, must never stop the game
    if (!s || !byId[s.chapter]) return {};
    const c = byId[s.chapter], ids = new Set(chapters.flatMap((x) => x.scenes.map((y) => `${x.id}/${y.id}`)));
    return { chapter: s.chapter, scene: Number.isInteger(s.scene) ? Math.max(0, Math.min(s.scene, c.scenes.length)) : 0, noticed: !!s.noticed, ended: Object.fromEntries(chapters.filter((x) => s.ended?.[x.id]).map((x) => [x.id, true])),
      done: Object.fromEntries(Object.entries(s.done ?? {}).filter(([k, v]) => ids.has(k) && ['done', 'helped', 'skipped'].includes(v))), verses: Array.isArray(s.verses) ? s.verses.filter((v) => typeof v === 'string' && /^\w+ \d+:\d+$/.test(v)) : [] };
  }
  const chapter = () => byId[state.chapter], scene = () => chapter().scenes[state.scene];
  const key = (s = scene()) => `${state.chapter}/${s.id}`;
  const see = () => { const q = queue[0]; if (q?.quote && !state.verses.includes(q.quote)) state.verses.push(q.quote); };
  /** Plays a list of steps, then does `then`. Steps for the interface (go, cloud, hush) come through now() like the rest. */
  function play(steps, then) { queue = [...(steps ?? [])]; after = then; if (!queue.length) return finish(); state.phase = 'talk'; see(); }
  function finish() { const f = after; after = null; f?.(); }
  const openJob = () => { state.phase = 'job'; };
  function closeScene(how) {
    const s = scene(); if (state.done[key()] !== 'done') state.done[key()] = how; const last = state.scene === chapter().scenes.length - 1;
    play(how === 'skipped' ? s.skip : s.after, () => { state.job = null; state.hints = 0; state.scene += 1; if (last) play(chapter().ending, () => { state.phase = 'end'; state.ended[state.chapter] = true; }); else state.phase = 'roam'; });
  }

  const game = {
    state, chapters, get chapter() { return chapter(); }, get scene() { return scene(); },
    /** The step on screen, or null when no one is speaking. */
    now: () => (state.phase === 'talk' ? queue[0] ?? null : null),
    get kind() { return KINDS[scene()?.job.kind]; },
    begin(id, at = 0) { Object.assign(state, { chapter: id, scene: at, phase: 'roam', job: null, hints: 0 }); queue = []; after = null; },
    /** Picks up a save: a finished chapter starts again from the top, anything else from the scene it stopped at. */
    resume() { state.phase = 'roam'; state.job = null; if (state.scene >= chapter().scenes.length) state.scene = 0; },
    /** Starts the current scene: the conversation, then the job. */
    meet() { if (state.phase !== 'roam' || !scene()) return; play(scene().before, () => { state.job = game.kind.begin(scene().job, facts); state.hints = 0; state.shown = false; openJob(); }); },
    /** A word with someone between jobs, or during one. It never moves the story. */
    chat(who) {
      const lines = chapter().chat[who]; if (!lines || state.phase === 'talk' || state.phase === 'end') return false;
      const n = state.chats[who] ?? 0, l = lines[n % lines.length], back = state.phase; state.chats[who] = n + 1;
      play([typeof l === 'string' ? { by: who, say: l } : { by: who, ...l }], () => { state.phase = back; }); return true;
    },
    next() { if (state.phase !== 'talk' || queue[0]?.you) return; queue.shift(); if (queue.length) see(); else finish(); },
    choose(i) {
      const q = queue[0], o = q?.you?.[i]; if (!o) return null;
      const rest = q.you.filter((x) => x !== o);
      queue = [...(o.then ?? []), ...(o.back && rest.length ? [{ you: rest, again: true }] : []), ...queue.slice(1)];
      if (queue.length) see(); else finish();
      return o;
    },
    /** A move in the open job. Returns { reply, mood, said } for the interface; steps are queued as conversation. */
    move(m) {
      if (state.phase !== 'job') return {};
      const r = game.kind.act(scene().job, state.job, m, facts); state.job = r.s;
      const how = state.shown ? 'helped' : 'done';
      const lines = [...(r.done && r.reply ? [{ by: scene().who, say: r.reply }] : []), ...(r.steps ?? [])];
      if (r.done) { state.phase = 'talk'; play(lines, () => closeScene(how)); } else if (r.steps) play([...(r.reply ? [{ by: scene().who, say: r.reply }] : []), ...r.steps], openJob);
      return r;
    },
    /** Hints get kinder. After the last one the job can show its next step, as often as it is asked. */
    hint() { const j = scene().job, list = game.kind.hint?.(j, state.job, facts) ?? j.hints, h = list[Math.min(state.hints, list.length - 1)]; state.hints += 1; return h; },
    get hintsLeft() { return Math.max(0, 3 - state.hints); },
    show() { if (state.phase !== 'job') return {}; state.shown = true; return game.move(game.kind.solve(scene().job, state.job, facts)); },
    skip() { if (state.phase === 'job') closeScene('skipped'); },
    /** Goes to any scene of the chapter from the list of work. */
    jump(i) { if (chapter().scenes[i]) { queue = []; after = null; Object.assign(state, { scene: i, phase: 'roam', job: null, hints: 0 }); } },
    work: () => chapter().scenes.map((s, i) => ({ i, id: s.id, who: s.who, title: s.title, task: s.task, fact: s.fact, how: state.done[key(s)] ?? null, now: i === state.scene })),
    /** A plain funny title for the number of jobs behind you in this chapter. Skipping counts: nobody is keeping score. */
    rank: () => chapter().ranks[Math.min(chapter().ranks.length - 1, Object.keys(state.done).filter((k) => k.startsWith(`${state.chapter}/`)).length)],
    save: () => ({ v: 1, chapter: state.chapter, scene: state.scene, done: state.done, verses: state.verses, ended: state.ended, noticed: state.noticed }),
  };
  return game;
}
