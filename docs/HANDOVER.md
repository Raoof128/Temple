# Handover

Written 30 December 2026, when the project moved to another computer. Read this first, then `AGENT.md`, then the note for the part you work on.

## Start

```bash
git clone -b claude/fervent-hopper-fcz337 https://github.com/raoof128/temple.git
cd temple
scripts/setup.sh           # explorer and game only
scripts/setup.sh studio    # also Blender 5.3.1, the working files and the scans (several GB)
npm run dev
```

The full copy takes about 4 GB on disk, and 2 GB more once unpacked. To only run the explorer and the game, leave the working files behind:

```bash
git clone --filter=blob:none --no-checkout -b claude/fervent-hopper-fcz337 https://github.com/raoof128/temple.git
cd temple
git sparse-checkout set --no-cone '/*' '!/studio/pack/'
git checkout
scripts/setup.sh
```

`git sparse-checkout disable` fetches the rest later.

The studio needs Python 3.13 and a C compiler (macOS: `xcode-select --install`). `studio/pack.py unpack` checks every working file and never replaces one you changed.

On a Mac with Apple silicon, measure the graphics card before planning renders:

```bash
source .venv/bin/activate
TEMPLE_GPU=METAL python studio/speed_test.py
```

## Where things stand

| Part | State | Note |
|---|---|---|
| Measured model, verses, search, MCP server | Done and tested | `docs/RECONSTRUCTION.md` |
| Explorer page | Works in Chromium. Safari, Firefox and screen readers untested | `docs/GAME.md` |
| Game | Every job works in the test run. Nobody has played it through by hand | `docs/GAME.md` |
| Bronze Sea, stands, pillars, wall carvings | Built. Carvings never rendered | `studio/notes/bronze-and-reliefs.md` |
| Stonework, Sinai, Jerusalem hills, skies | Built. The two landscapes have never been seen in a render | `studio/notes/landscape.md` |
| Gold, bronze, furniture, altars | Built. Gold looks like copper in lamplight. Most pieces never rendered | `studio/notes/materials-and-furniture.md` |
| Veils, coverings, court hangings, camp | First versions. The camp has no standards yet | `studio/notes/textiles.md` |
| Ark cherubim | First version. The faces blur in gold | `studio/notes/figures.md` |
| Great cherubim, high priest | Scripts only | `studio/notes/figures.md` |
| The nine people of the game | Scripts only. The game uses plain stand-ins | `studio/notes/people.md` |
| Photoreal viewpoints | None finished out of 20 | below |

The only full scene render so far is `studio/notes/renders/temple_first_test.png` (800 pixels, 16 samples).

## Next steps, in order

1. Run the speed test and choose where to render. A view of the Temple needs several GB of memory.
2. Correct the gold in lamplight. It affects every indoor view. The holy place first came out badly overexposed; `render_world.py` now meters the light, which has not been checked on a finished picture.
3. Correct the faces of the Ark cherubim. The likely cause is the edge softening in the shared gold, which is too wide for a figure one cubit tall.
4. Finish one person, the woman of the mirrors, before starting the others. A few excellent people beat nine poor ones.
5. Run `web` for `build_env_sinai.py`, `build_env_moriah.py` and `build_masonry.py`. Their browser copies are older than the studio files.
6. Render one small view of each viewpoint, look at every one, correct, then render the final panoramas: `studio/render_world.py`, then `studio/publish_panos.py`.
7. Play both chapters by hand, on a computer and on a phone.
8. Ask someone who did not build it for a hard review of the look.

## What we learned the hard way

- **Memory runs out before time does.** With 16 GB, several Blender jobs at once were killed four times. `core.py` now waits for free memory (on Linux only) and lets one render run at a time. On a smaller computer, run one Blender job at a time.
- **A small test took 50 seconds** at 800 x 500 and 16 samples, on four shared processor cores. By that measure 20 panoramas at 4096 x 2048 and 32 samples need roughly 12 hours there. This is an estimate, not a measurement.
- **Path guiding does not run on a graphics card.** Dark gold rooms may need more samples there.
- **Check sizes after every rebuild:** `python studio/check_assets.py <name>`.
- **Image generators are not used**, because they change counts and sizes. The reasons are in `docs/RESEARCH.md`.

## What is not in the repository

| Missing | How to get it back |
|---|---|
| Scans, skies, scanned props | `sh studio/fetch_all.sh .venv/bin/python` |
| Elevation and satellite pictures | `sh studio/fetch_landscape.sh` (only to rebuild the landscapes) |
| Base bodies and skins | `python studio/fetch_people.py`, about 510 MB. The site asks not to be downloaded from repeatedly, so keep the archives |

Four cloth files (`veils`, `tent_coverings`, `court_hangings`, `camp`) share the woven maps in `studio/work/textures/woven_*`, so keep those with them. `core.load_asset` finds them.

The download scripts were checked, but none has been run from start to finish on a new computer.
