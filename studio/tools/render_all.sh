#!/bin/bash
# Final panoramas on a computer with little memory. Every step is a process of its own under the guard: first the scene is built,
# thinned and saved, then each strip, the join and the poses open that light scene. A view that is stopped is tried again smaller.
# Views already in the folder are skipped, and so are finished strips, so it can be stopped and started again.
#   studio/tools/render_all.sh <folder> [tabernacle:t-gate temple:s-hall ...]
#   WIDTHS="4096" one size only   SPP=24 samples   NOISE=.02 lower is cleaner   GB=6.6 memory limit   POSES=only  just the talking and reacting poses, at the size of the finished picture   POSES=none  only the picture
#   TIMES="dusk night"  other times of day than `day`: one scene serves them all, and people keep their idle pose
#   PATCH=1  with POSES=only: render the idle pose again too and lay it over the finished picture
cd "$(dirname "$0")/.." || exit 1
OUT=$1; shift; mkdir -p "$OUT"; PY=../.venv/bin/python; export TEMPLE_GPU=${TEMPLE_GPU:-METAL} PYTHONUNBUFFERED=1
if [ $# = 0 ]; then set -- $($PY -c "import json; d = json.load(open('stations.json')); print(*[f'{s}:{q[\"id\"]}' for s in ('tabernacle', 'temple') for q in d[s]])"); fi
for x in "$@"; do st=${x%%:*}; id=${x##*:}; SC="$OUT/$id.scene.blend"; T=day; N=$id
  todo=; for T in ${TIMES:-day}; do N=$id; [ $T = day ] || N=$id-$T; [ -f "$OUT/$N.png" ] || todo="$todo $T"; done; [ -z "$todo" ] && [ "$POSES" != only ] && continue
  one() { $PY tools/guard.py --gb "${GB:-6.6}" --min-free 7 --swap 3 --minutes 40 -- $PY render_world.py $st $id --w $w --spp "${SPP:-24}" --noise "${NOISE:-.02}" --lean --lod 1536 --raw --out "$OUT" --scene "$SC" --time $T "$@" >> "$OUT/$id.log" 2>&1; code=$?
    echo "$(date +%H:%M) $N $w $* code $code $(grep '^\[guard' "$OUT/$id.log" | tail -1)"; return $code; }
  clean() { $PY tools/guard.py --gb 6.3 --min-free 7 --minutes 10 -- $PY develop.py "$@" 2>&1 | grep -E '^\[(develop|guard)|Error'; }
  w=4096; rm -f "$SC"
  if [ "$POSES" != only ]; then for T in $todo; do N=$id; [ $T = day ] || N=$id-$T; w=4096; [ -f "$SC" ] || one --no-poses || break
    for w in ${WIDTHS:-4096 3072 2048}; do
      good=1; for i in $($PY -c "import develop; print(*range(len(develop.strips($w))))" 2>/dev/null); do ok="$OUT/$N.$w.$i.ok"; [ -f "$ok" ] || { one --no-poses --strip $i && touch "$ok"; } || { good=0; break; }; done
      if [ $good = 1 ]; then clean "$OUT/$N"; [ -f "$OUT/$N.png" ] || clean "$OUT/$N"; [ -f "$OUT/$N.png" ] || { echo "$N: the strips are finished but could not be joined; they are kept"; break; }; fi
      [ $good = 1 ] && { rm -f "$OUT/$N".*.ok; one --no-poses --seam && clean --seam "$OUT/$N"; break; }; rm -f "$OUT/$N".*exr "$OUT/$N".*view.json "$OUT/$N".*.ok "$OUT/$N.png"
    done
  done; fi
  T=day; N=$id; case " ${TIMES:-day} " in *" day "*) ;; *) rm -f "$SC"; continue;; esac
  rm -f "$SC"; [ -f "$OUT/$id.png" ] && [ "$POSES" != none ] || continue; w=$($PY -c "from PIL import Image; Image.MAX_IMAGE_PIXELS = None; print(Image.open('$OUT/$id.png').width)")  # the poses are laid over the picture, so they come after it
  who=$($PY -c "import json, pathlib; print(*[c['id'][4:] for c in json.load(open('../src/game/cast.json'))['$st'] if c['station'] == '$id' and pathlib.Path('work/assets/ppl_' + c['id'][4:] + '.blend').exists()])")
  if [ -n "$who" ]; then
    one --only-poses && for k in ${PATCH:+idle} talk react; do for n in $who; do one --only-poses --pose $k --who $n; done; done  # the first call builds the scene. One pose per process, because a second one needs 2 GB more
    for f in "$OUT/$id-"*.exr; do [ -f "$f" ] && clean "${f%.exr}"; done
    [ -n "$PATCH" ] && for n in $who; do clean --patch "$OUT/$id-$n~idle"; done
  fi
  rm -f "$SC"
done
