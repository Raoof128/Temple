# Guide for agents

Read this file and the newest matching entry in `CHANGELOG.md` before you edit. After a change, add an entry that starts with `Raouf:` to both files.

## Rules

1. **The text decides.** A number is `stated` only if a cited verse gives it. Otherwise mark it `inferred` or `conjecture` and say why.
2. **Facts and geometry stay apart.** `src/data` never imports `src/model`, and the reverse. Tests compare the two, so a mistake in one is caught by the other.
3. **Measure, don't eyeball.** Run `npm test` after every change to a model or a fact. Run `npm run verify:blender` before a release.
4. **Quote exactly.** Verses come only from `data/scripture.json`. Never retype or reword one.
5. **Say what it is.** Path-traced renders are never called photographs. Invented dialogue is never presented as scripture.
6. **Humour stays on the people.** No jokes about God, worship or sacrifice.
7. **Never rely on colour alone.** Every mark also has a shape, a label or a pattern.
8. **CC0 only** for scans and meshes, logged in `studio/CREDITS.json`.

## Space

Units are cubits. Model axes: +X north, +Y up, +Z east. The doors face east. In Blender: x = X, y = -Z, z = Y. One cubit is 0.445 m (common) or 0.525 m (long), applied only for display.

## Change something

| Task | Where |
|---|---|
| Add or correct an item | `src/data/tabernacle.js` or `temple.js`, then the geometry in `src/model`, then `npm test` |
| Move a viewpoint | `studio/stations.json`, then render it again |
| Rebuild a sculpted part | `node studio/export_scene.mjs <structure>`, `studio/build_<name>.py`, then `studio/check_assets.py <name>` and `python3 studio/index_assets.py` |
| Render a viewpoint | `studio/render_world.py`, then `python3 studio/publish_panos.py` |
| Run a heavy job on a Mac | `python studio/tools/guard.py --gb 5.5 -- python <script>`. It stops the job before memory runs out |
| Render all viewpoints with little memory | `studio/tools/render_all.sh <folder> [temple:s-sea ...]`, then `python studio/publish_panos.py <folder> [s-sea,...]` |
| Render on a graphics card | Set `TEMPLE_GPU=METAL` (Mac), `OPTIX` or `CUDA` (NVIDIA). Try `studio/speed_test.py` first |
| Change the story | `src/game`, then `npm test` |
| Change the camp | `studio/build_camp_web.py`, `src/app/camp.js`, `studio/notes/camp.md`, then `npm test` |
| Change the city or its crowd | `studio/build_city.py`, `studio/build_crowd.py`, `studio/build_beasts.py`, `src/app/city.js`, `src/app/crowd.js`, then `npm test` |

Blender scripts need Python 3.13 with `bpy` 5.3.1. Wrap every render in `core.render` so only one runs at a time. `studio/CONTRACT.md` has the rules for sculpted parts.

## Log

- Raouf: 2026-12-30. Built the measured model, search, MCP server, explorer, photoreal pipeline and game. Details in `CHANGELOG.md`.
- Raouf: 2026-12-30. Added `studio/check_assets.py`. Run it after rebuilding any sculpted part.
- Raouf: 2026-12-30. Renders can use a graphics card through `TEMPLE_GPU`.
- Raouf: 2026-12-30. Packed the project to move to another computer. Start from `docs/HANDOVER.md`. Working files travel in `studio/pack`; run `python3 studio/pack.py pack` before pushing changed ones.
- Raouf: 2026-12-30. Added `CLAUDE.md` with the first steps on a Mac and the routine for each session.
- Raouf: 2026-12-31. First night on the Mac: gold, cherub faces, one finished person, memory guard, panoramas in strips. On a Mac start heavy jobs through `studio/tools/guard.py` and render viewpoints with `studio/tools/render_all.sh`. New cloth simulations come out worse than the stored one; read `studio/notes/people.md` before simulating anyone.
- Raouf: 2026-12-31. All 20 viewpoints are in the page at 4096 x 2048, with the great cherubim in place. After moving a wall stone or a gold sheet, check that no stone comes through: the gold is only .05 cubits thick.
- Raouf: 2026-12-31. The page keeps a part's own material when the part brings a normal map (`src/app/dress.js`), so do not strip normal maps from web copies. The ground is toned there by `LAND` to match the renders. Look at day, dusk and night after changing the light in `src/app/world.js`.
- Raouf: 2026-12-31. The high priest is built. Cloth in `studio/figure_lib.py` now meets the body from outside only; anything used with `collider()` needs normals that face outward.
- Raouf: 2026-12-31. Never compile the solver in `studio/people_lib.py` with `-ffast-math`. The page hides a plain part only if the web copy has a part of the same name, so give every replaced part a node.
- Raouf: 2026-12-31. All nine people are rendered; eight still have to be saved. In `studio/build_people.py`, a function that only measures the body must put its pose back. Faces of clear surfaces must point outward, or they mirror. The packed files in `studio/pack` are older than the models of this day: run `studio/pack.py pack` once the priest and the people are saved.
- Raouf: 2026-12-31. The living city stands in the browser model: `src/app/city.js`, `crowd.js`, `arrive.js`, built by `studio/build_city.py` and `build_crowd.py`. Read `studio/notes/city.md` first. The crowd stays out of the holy places, and the label "reconstruction" stays on the arrival page. Check it with motion on (`motion: true` in `scripts/browser.mjs`), because reduced motion stands everybody still.
- Raouf: 2026-12-31. All nine people and the priest are saved. After a change to a person's light copy only, run `build_people.py <id> idle web` (about a minute), then `index_assets.py`.
- Raouf: 2026-12-31. The 14 viewpoints with people are new, with talking and reacting poses. After changing a person, render the pieces again with `POSES=only PATCH=1 studio/tools/render_all.sh <folder> <view>` and publish that view alone. Small bright specks on skin need more samples (`SPP=192 NOISE=.006`). After changing a game panel, look at the pictures of `check_game.mjs --3d` at phone size: the checks do not notice a head that is cut off.
- Raouf: 2026-12-31. The city has animals (`studio/build_beasts.py`, standing places from `build_city.py tethers`) and fourteen bodies. In `people_lib.py` an age below .4 means a child: do not go back to small adults. Dusk and night renders: `TIMES="dusk night" studio/tools/render_all.sh <folder> <view>`, `GB=7.9` for the Temple, then `publish_panos.py <folder> <view>-dusk,<view>-night`. Talking and reacting pictures exist by day only, and the page leaves them out at other hours.
- Raouf: 2027-01-01. Dusk and night are in the page for the 15 viewpoints that see the sky. A dark room that looks out on something bright needs its own exposure: `EVENING` in `studio/render_world.py`. New stones go into `corner_stones()` in `studio/build_masonry.py`, which runs last, so that the dice and every other stone stay as they are. Rendering a whole day view again loses the finer patch on a person's face: lay it over again with `develop.py --patch` before publishing.
- Raouf: 2027-01-01. The camp stands in the browser model (`src/app/camp.js`, `studio/notes/camp.md`). City and camp share `crowd.js`: after changing it, check both. The crowd stays outside the court.
- Raouf: 2027-01-01. New views are rendered with `WIDTHS="8192 4096"` and published in three sizes; `public/photo/large.json` lists the large ones. The city in `s-air` and `s-open` comes from `studio/build_city_asset.py`. Copies in `studio/work/cache/lod` are found by name, number of points and outer size only: change a stored mesh after the thinning, not before.
- Raouf: 2027-01-01. `s-open` published with the city. The street mesh now reaches the gate's sill at z 104; the thinned hill had opened a gap there that the full part did not show. New: `render_world.py --box`, laid over with `develop.py --patch`.
- Raouf: 2027-01-01. Plants need their masks (`*_alpha_1k.png`): run `studio/fetch.py ph-model <id>` again on a computer that has them without. Landscape repairs are made when a view is put together, in `mend()` of `studio/render_world.py`; a stored `.scene.blend` older than a repair does not have it, so use a new folder. The camp's standards are the part `standards` (`python build_camp.py standards`).
- Raouf: 2027-01-01. The Temple's court views load the city too (`STREET` in `studio/render_world.py`). With people they come close to 8 GB: run nothing heavy beside them.
- Raouf: 2027-01-01. `t-altar` is published by day at 8192 x 4096. For a long night of rendering on the MacBook, leave the lid open and the power in, and turn only the screen off with `pmset displaysleepnow`. The Mac stays awake while a guarded job or `caffeinate -is` runs; closing the lid puts it to sleep.
- Raouf: 2027-01-01. All nine Tabernacle views are published by day at 8192 x 4096. The dark upright strips in the back corners before the Ark are recesses, not holes: the corner boards stand doubled behind the end boards (see the disputes of `tab.boards`). If the guard stops a resting pose (`~idle`), render that pose again and lay it over with `develop.py --patch` before publishing.
- Raouf: 2027-01-01. The rooms of the Temple with an open door need a second pass, `studio/tools/outlook.sh`, or the altar, the Sea and the land are missing outside. See the last part of `studio/notes/city-from-above.md`. Paving in the doorway: `threshold()` in `studio/build_masonry.py`.
- Raouf: 2027-01-01. s-hall at 8192 with its outlook (17 of 20 day views). `--box` and `develop.py --patch` take a left below 0 for a piece across the join. In a gold room the box must stay inside the opening: on the stone beside it the outlook was up to 61 of 255 too dark. Joins checked by eye at all four corners.
- Raouf: 2027-01-01. s-mid at 8192 with the lamp keeper and its outlook (18 of 20 day views). `develop.py --patch --door` (`DOOR=1` for outlook.sh) ends a door view sharply at the sides and keeps gold carvings that reach into it. Looked at from six directions, the door and the three poses close by.
- Raouf: 2027-01-01. s-inner at 8192 with its outlook (19 of 20 day views), box 15,1828,169,2172 laid over with `--door`. Rendering was stopped at the user's request after the first of six strips of `s-debir`; step 2 of `docs/HANDOVER.md` has the command that goes on from there. `check_explorer.mjs` and `check_game.mjs --3d` pass with the large pictures. They need Playwright, which `npm ci` removes from `node_modules`: install it again or set `NODE_PATH` to a folder that has it. Not checked: Safari, a real phone, the sound.
