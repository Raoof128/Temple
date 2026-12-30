// Reads the numbers written out in a verse, so a 'stated' claim can be held against the words it cites.
const ONES = 'zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen'.split(' ');
const TENS = { twenty: 20, thirty: 30, forty: 40, fifty: 50, sixty: 60, seventy: 70, eighty: 80, ninety: 90 };
const small = (w) => (ONES.indexOf(w) > 0 ? ONES.indexOf(w) : TENS[w]);

/** 'two and a half cubits ... a cubit and a half ... one hundred' -> Set {2.5, 1.5, 100} */
export function numbersIn(text) {
  const w = text.toLowerCase().replace(/[^a-z]+/g, ' ').trim().split(' '), out = new Set();
  const is = (i, s) => s.split(' ').every((x, k) => w[i + k] === x);
  for (let i = 0; i < w.length;) {
    if (is(i, 'cubit and a half')) { out.add(1.5); i += 4; continue; }
    if (is(i, 'a cubit and half a cubit')) { out.add(1.5); i += 6; continue; }
    if (is(i, 'half a cubit')) { out.add(0.5); i += 3; continue; }
    if (is(i, 'a cubit') && !is(i + 2, 'and a half')) { const hand = is(i + 2, 'and a hand width'); out.add(hand ? 1 + 1 / 6 : 1); i += hand ? 6 : 2; continue; }
    if (w[i] === 'span') out.add(0.5);
    if (is(i, 'hand width') || w[i] === 'handbreadth') out.add(1 / 6);
    if (w[i] === 'both' || w[i] === 'double') out.add(2);
    if (small(w[i]) === undefined && !(w[i] === 'a' && w[i + 1] === 'hundred')) { i++; continue; }
    let total = 0, part = 0, last = Infinity;
    for (; i < w.length; i++) {
      const s = w[i] === 'a' && w[i + 1] === 'hundred' ? 1 : small(w[i]);
      if (s !== undefined) { if (s >= last || (last < 20 && last > 0)) break; part += s; last = s; } // 'three, three' is two numbers, not six
      else if (w[i] === 'hundred') { part *= 100; last = 100; }
      else if (w[i] === 'thousand') { total += part * 1000; part = 0; last = 1000; }
      else break;
    }
    total += part;
    if (is(i, 'and a half')) { total += 0.5; i += 3; }
    out.add(w[i] === 'fingers' ? total / 24 : total); // 24 fingers to the cubit
  }
  return out;
}

/** One item given by an article alone, 'a bronze platform': the article must sit within three words of a word of the label. */
export function singular(text, label) {
  const nouns = label.toLowerCase().match(/[a-z]{4,}/g) ?? [], w = text.toLowerCase().replace(/[^a-z]+/g, ' ').trim().split(' ');
  return w.some((x, i) => (x === 'a' || x === 'an') && w.slice(i + 1, i + 4).some((y) => nouns.includes(y)));
}
