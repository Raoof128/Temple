#!/bin/bash
# The open door of a room in the Temple, rendered with all that stands outside (altar, Sea, land, city) but without the inner rooms, and laid
# over the finished picture of the room. Room and outlook together do not fit in 8 GB. Boxes are left,top,right,bottom in pixels of the whole picture.
#   studio/tools/outlook.sh <folder> <view> <width> name:l,t,r,b [name:l,t,r,b ...] [seam]      SPP=32 NOISE=.02
# The porch: studio/tools/outlook.sh <folder> s-porch 8192 east1:6690,182,8192,2500 east2:0,182,1502,2500 seam
mkdir -p "$1"; O=$(cd "$1" && pwd); V=$2; W=$3; shift 3; cd "$(dirname "$0")/.." || exit 1
PY=../.venv/bin/python; SC=$O/$V-outlook.scene.blend; LOG=$O/$V-outlook.log; export TEMPLE_GPU=${TEMPLE_GPU:-METAL} PYTHONUNBUFFERED=1
one() { $PY tools/guard.py --gb "${GB:-7.9}" --min-free 7 --swap 3 --minutes 40 -- $PY render_world.py temple $V --w $W --spp "${SPP:-32}" --noise "${NOISE:-.02}" --lean --lod 1536 --raw --out "$O" --scene "$SC" --time day --no-poses --outlook "$@" >> "$LOG" 2>&1
  code=$?; echo "$(date +%H:%M) $V $* code $code $(grep '^\[guard' "$LOG" | tail -1)"; return $code; }
[ -f "$SC" ] || one || exit 1
for b in "$@"; do  # first everything is rendered, then laid over, so that a stopped run leaves the picture as it was
  if [ "$b" = seam ]; then one --seam || exit 1; else one --box "$b" && $PY develop.py "$O/$V-${b%%:*}~box" 2>&1 | grep '^\[develop'; [ -f "$O/$V-${b%%:*}~box.png" ] || exit 1; fi
done
for b in "$@"; do if [ "$b" = seam ]; then $PY develop.py --seam "$O/$V"; else $PY develop.py --patch "$O/$V-${b%%:*}~box"; fi 2>&1 | grep '^\[develop'; done
