#!/bin/bash
# Final panoramas on a computer with little memory: one viewpoint per process, each under the guard. A view that is stopped
# is tried again smaller. Views already in the folder are skipped, so it can be stopped and started again.
#   studio/tools/render_all.sh <folder> [tabernacle:t-gate temple:s-hall ...]
cd "$(dirname "$0")/.." || exit 1
OUT=$1; shift; mkdir -p "$OUT"; PY=../.venv/bin/python; export TEMPLE_GPU=${TEMPLE_GPU:-METAL} PYTHONUNBUFFERED=1
if [ $# = 0 ]; then set -- $($PY -c "import json; d = json.load(open('stations.json')); print(*[f'{s}:{q[\"id\"]}' for s in ('tabernacle', 'temple') for q in d[s]])"); fi
for x in "$@"; do st=${x%%:*}; id=${x##*:}; [ -f "$OUT/$id.png" ] && continue
  one() { $PY tools/guard.py --gb "${GB:-6.3}" --min-free 7 --swap 3 --minutes 40 -- $PY render_world.py $st $id --w $w --spp "${SPP:-24}" --noise .02 --lean --lod 1536 --raw --out "$OUT" "$@" >> "$OUT/$id.log" 2>&1; code=$?
    echo "$(date +%H:%M) $id $w $* code $code $(grep '^\[guard' "$OUT/$id.log" | tail -1)"; return $code; }
  clean() { $PY tools/guard.py --gb 6.3 --min-free 7 --minutes 10 -- $PY develop.py "$@" 2>&1 | grep -E '^\[(develop|guard)|Error'; }
  for w in ${WIDTHS:-4096 3072 2048}; do
    good=1; for i in $($PY -c "import develop; print(*range(len(develop.strips($w))))" 2>/dev/null); do one --no-poses --strip $i || { good=0; break; }; done
    [ $good = 1 ] && clean "$OUT/$id" && [ -f "$OUT/$id.png" ] && { one --no-poses --seam && clean --seam "$OUT/$id"; break; }; rm -f "$OUT/$id".*exr "$OUT/$id".*view.json "$OUT/$id.png"
  done
  for who in $($PY -c "import json, pathlib; print(*[c['id'][4:] for c in json.load(open('../src/game/cast.json'))['$st'] if c['station'] == '$id' and pathlib.Path('work/assets/ppl_' + c['id'][4:] + '.blend').exists()])"); do
    one --only-poses && for f in "$OUT/$id-"*.exr; do clean "${f%.exr}"; done; break  # the other poses of everyone here, as pieces to lay over the picture
  done
done
