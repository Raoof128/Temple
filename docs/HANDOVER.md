# Handover

Written 30 December 2026, when the project moved to another computer. Brought up to date on 1 January 2027, after two nights of work on a MacBook Air M2 with 8 GB. Read this first, then `AGENT.md`, then the note for the part you work on.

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
| Explorer page | Works in Chromium, on Linux and on a Mac. Safari, Firefox and screen readers untested | `docs/GAME.md` |
| Game | Every job works in the test run. Nobody has played it through by hand | `docs/GAME.md` |
| Bronze Sea, stands, pillars, wall carvings | Built, and seen in small panoramas | `studio/notes/bronze-and-reliefs.md` |
| Stonework, Sinai, Jerusalem hills, skies | Built, and seen in small panoramas | `studio/notes/landscape.md` |
| Gold, bronze, furniture, altars | Built. Gold stays gold in lamplight. Few pieces seen from close by | `studio/notes/materials-and-furniture.md` |
| Veils, coverings, court hangings, camp | First versions. The twelve cloth standards are in the views rendered since 1 January 2027 (`t-gate` by day first) | `studio/notes/textiles.md` |
| Ark cherubim | The faces are sharp now. Hands and sides not seen from close by | `studio/notes/figures.md` |
| Great cherubim | Built, and seen in the inner room and from close by | `studio/notes/figures.md` |
| The city from above | Streets, houses and about 490 people and animals in the views `s-air` and `s-open`, by day, dusk and night, at 8192 x 4096. A reconstruction | `studio/notes/city-from-above.md` |
| High priest | Built, and in the model and the viewpoints. His sizes differ from the plain figure he replaces; no verse gives them | `studio/notes/figures.md` |
| The nine people of the game | All nine saved, in the browser model and in the viewpoints where they stand, each in three poses | `studio/notes/people.md` |
| The living city | A street with houses, stalls, a walking crowd of fourteen different bodies, donkeys, sheep and goats, by day, dusk and night, in the browser model only. Not tried on a real phone | `studio/notes/city.md` |
| The living camp | All 433 tents with ways, hearths, standards, a walking crowd and flocks, in the browser model only. Not tried on a real phone | `studio/notes/camp.md` |
| Photoreal viewpoints | All 20 rendered by day, looked at and in the page: 19 at 8192 x 4096, and `s-debir` (the Holy of Holies) still at 4096 x 2048. The 14 that show people were rendered again with the finished ones. The 15 that see the sky also have dusk and night, with people in their resting pose only; the five closed rooms look the same at any hour | below |

The published viewpoints are in `public/photo`. The first full test is `studio/notes/renders/temple_first_test.png`.

## Next steps, in order

1. Most items have been looked at in the browser model (2026-12-31), at one angle each. Not yet: the inner coverings and boards with the layers peeled back, the upper rooms, and the plain figures.
2. Render what is left of the viewpoints. `public/photo/large.json` lists the large ones that are done, and `studio/notes/city-from-above.md` has the settings.
   - `s-debir` by day at 8192 x 4096, the last of the 20. It was stopped after the first of six strips. On the computer that began it this command goes on from there, elsewhere it starts from the beginning (about 90 minutes): `GB=7.9 WIDTHS="8192 4096" SPP=32 NOISE=.02 POSES=none studio/tools/render_all.sh studio/work/pano_day2 temple:s-debir`. Look at it, then `python studio/publish_panos.py studio/work/pano_day2 s-debir`. It has no door to the court, so it needs no `outlook.sh`.
   - Dusk and night of `s-gate`, `s-steps`, `s-sea` and `s-stands`, which do not show the city yet.
   - Dusk and night of `s-porch`, which lack the altar, the Sea and the city. `outlook.sh` renders day only and needs a setting for the time first.
   - `s-air` and `s-open` again at all three times: their bushes are from before the leaf masks. Dusk and night of the Tabernacle still have flat flags and dark bushes.
3. Play both chapters by hand, on a computer and on a phone.
4. Ask someone who did not build it for a hard review of the look.

## What we learned the hard way

- **Memory runs out before time does.** With 16 GB, several Blender jobs at once were killed four times. `core.py` waits for free memory on Linux and lets one render run at a time. On a Mac, start every heavy job through `studio/tools/guard.py`, which stops it before the computer chokes, and render viewpoints with `--lean`. With both, all 20 viewpoints fit in 8 GB.
- **A process that has built the full scene keeps its memory.** Building takes about 2 GB, but rendering in the same process went past 7. `render_all.sh` now builds and thins the scene once, saves it, and opens it in a new process for every strip and every pose. The busiest views still peak at 7.6 GB for a second: use `GB=7.8` for `s-steps` and quit other apps.
- **Other apps cost more than heat.** The same speed test on the M2 ended at 0.69 million samples a second with a large app open in the background, and at 1.54 million after it was closed.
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
