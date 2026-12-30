#!/usr/bin/env bash
# Get a fresh copy ready to work on (macOS or Linux).
#   scripts/setup.sh            the explorer and the game
#   scripts/setup.sh studio     also Blender's Python module, the working files and the scans
set -euo pipefail
cd "$(dirname "$0")/.."

command -v node >/dev/null || { echo "Install Node 22 or newer first: https://nodejs.org"; exit 1; }
[ "$(node -p 'process.versions.node.split(".")[0]')" -ge 22 ] || { echo "Node 22 or newer is needed. You have $(node -v)."; exit 1; }
npm ci
echo; echo "Explorer and game are ready: npm run dev"
[ "${1:-}" = studio ] || exit 0

command -v python3.13 >/dev/null || { echo "Install Python 3.13 first (macOS: brew install python@3.13)."; exit 1; }
[ -d .venv ] || python3.13 -m venv .venv
.venv/bin/pip install -r studio/requirements.txt
python3.13 studio/pack.py unpack
[ -f studio/fetch_all.sh ] && PYTHON=.venv/bin/python bash studio/fetch_all.sh
echo; echo "Studio is ready. Start with: source .venv/bin/activate"
