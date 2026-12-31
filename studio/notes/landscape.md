# Landscape, sky and masonry: hand-over, 30 December 2026

Covers `sky.py`, `terrain_lib.py`, `build_env_sinai.py`, `build_env_moriah.py`, `build_masonry.py`, `fetch_landscape.sh` and `preview_glb.py`.

## State

Both settings have been seen in the 20 rendered views and in the browser model (2026-12-31). Nobody has rendered them on their own
from close by. In the browser the ground is toned towards the renders by `LAND` in `src/app/dress.js`.

| Piece | State |
| --- | --- |
| Skies | Finished and baked: day, dusk, night. The day sky is in the outdoor views. Dusk and night are used for the rendered views too. At dusk the sun stands lower than in the page (`dir` in `TIMES`), a band of afterglow is added (`glow`), and the camera sees the sky darker than it lights the ground (`seen`), as with a grey filter in front of a lens. After sunset the hearths of the camp burn (`hearths()`), which is an inference. Most hearths stand behind tent cloth, so `_open_fires()` adds fourteen in the open. Flames need the vertex colour `flame` and at least 32 transparent bounces, or they turn invisible or black. |
| `masonry.blend` | Rebuilt 2026-12-31 with the wear changes below, and again that night with whole corners. In the Temple views; the wear has not been judged from close by. |
| `masonry.glb` | Rebuilt 2026-12-31 from the current .blend, 94,706 triangles, 5.2 MB. |
| `env_sinai.blend` | Built 12:08 UTC, 1.99 million stored faces. In the Tabernacle views. |
| `env_sinai.glb` | Rebuilt 2026-12-31, land 88,116 triangles, 2.3 MB. Plants are back as repeated copies. |
| `env_moriah.blend` | Built 12:08 UTC, 2.39 million stored faces. In the Temple views. |
| `env_moriah.glb` | Rebuilt 2026-12-31, land 83,580 triangles, 2.7 MB. Plants are back as repeated copies. |

`web` needs the elevation files in `studio/work/dem` (43 MB, public domain, see below). `web draft` leaves out the plant pictures.

## Rebuild

Run from the repository root with a Python that has `bpy` 5.x, `numpy` and `pillow`. `studio/work/temple.json`, `temple.bin`,
`tabernacle.json` and `tabernacle.bin` must exist first (`export_scene.mjs`).

    sh studio/fetch_landscape.sh
    python studio/sky.py                          # or: python studio/sky.py day
    python studio/build_masonry.py build web
    python studio/build_env_moriah.py build web
    python studio/build_env_sinai.py build web
    python studio/check_assets.py masonry
    python studio/build_env_sinai.py shots eye    # one view at a time; names are in SHOTS in each script

Each `build` took one to two minutes here, each `web` of a setting two to five. `web draft` is for trying a layout only: it uses
blank plant pictures, so never ship its result. `preview_glb.py` draws a .glb in seconds without a GPU.

In a scene, call `sky.apply(time, structure)` after loading assets, then `sky.lamps(structure)`. `sky.apply` raises the camera's
far limit to 80,000 cubits. `terrain_lib.turn()` takes the render lock before loading, so a waiting job holds no scene in memory.

## Sources

All downloaded on 30 December 2026. Licences are recorded in `studio/CREDITS.json`.

- Elevation: NASA/USGS SRTM, 1 arc-second, public domain, from the Terrain Tiles dataset on AWS:
  `https://s3.amazonaws.com/elevation-tiles-prod/skadi/N28/N28E033.hgt.gz`, `N28/N28E034.hgt.gz`, `N31/N31E034.hgt.gz`,
  `N31/N31E035.hgt.gz`. Requested credit: "SRTM terrain data courtesy of the U.S. Geological Survey".
- Rock colour of Sinai: NASA/USGS Landsat 8, public domain, taken 17 June 2016:
  `https://storage.googleapis.com/gcp-public-data-landsat/LC08/01/175/040/LC08_L1TP_175040_20160617_20170323_01_T1/`
  files `..._MTL.txt`, `_B2.TIF`, `_B3.TIF`, `_B4.TIF`, `_B8.TIF`. `build_env_sinai.py` fetches them when
  `work/sinai_seen.npz` is missing. Requested credit: "Landsat-8 image courtesy of the U.S. Geological Survey".
- Skies: Poly Haven, CC0, 4K, `https://polyhaven.com/a/<name>`: `kloofendal_48d_partly_cloudy_puresky` (day),
  `qwantani_sunset_puresky` (dusk, clouds laid over Blender's physical sky), `qwantani_moon_noon_puresky` (night),
  `kloppenheim_02_puresky` (stars).
- Stone, ground, rocks and plants: Poly Haven and one ambientCG stone, CC0. The list is in `fetch_landscape.sh`.

## What is measured, what is invented

Measured: the skylines, true north, distances, and the colour of the Sinai rock. Invented: everything finer than about 30 metres,
the plain's gravel, terraces, trees, houses and all colours round Jerusalem. The site of Sinai is unknown; er-Raha is a setting.
Er-Raha's modern town and roads are blurred out of the picture. Jerusalem's modern buildings are softened out of the relief, not
removed exactly.

## Known faults

- Mended on 1 January 2027, at the moment a view is put together (`mend()` in `render_world.py`), so the stored landscapes are unchanged: leaves and twigs were drawn as whole cards on black ground, because the glTF files point at JPG pictures without transparency. `fetch.py` now brings the masks and `terrain_lib.cut_out()` uses them, and lets light through the leaves. Pictures rendered before that day still show dark bushes. Fetch the plants again on a computer that has them without `*_alpha_1k.png`.
- Mended in the same place: the trodden path stopped at a line where the fine ground round the court meets the land (`join_ground()` in `build_env_sinai.py`).

- Memory. A Sinai view with the Tabernacle was killed at 4.8 GB, before the scene was cut from 3.0 to 2.0 million faces. A masonry
  view with `env_moriah` and the Temple was killed at 5.0 GB, after `env_moriah` had been cut. Memory use of Sinai since the cut is not known.
- North and south walls are 72 cubits long, not 66, because their courses bond through the corner with the west wall. The
  building's outline is unchanged. Paving slabs are up to 0.33 thick, not 0.30. Some faces stand up to 0.07 cubits proud.
- Skies: the day clouds are of a temperate summer type, unusual over Sinai. The night stars are a real sky, not Israel's.
- The Landsat picture ends about 10 km east of Sinai; beyond that the colour is an average.
- Straight lines of drifted sand under the hangings may read as painted stripes in `env_sinai.glb`.

## Requests and where they stand

- Stone wear: done in `masonry.blend`, not rendered. Rounder and chipped arrises, face relief, stones up to 0.03 proud or back,
  run-off under cornices and cedar, dust and splash at the foot, trodden ramp and way to the steps.
- Ramp pattern: done in `masonry.blend`, not rendered. Each merged stone carries its own random number (`stone` attribute).
- Sky without clouds: done. The day sky is now a photograph with clouds and a low band of haze.
- Lattice gap: done in `masonry.blend` with a stone rebate; `check_assets.py` reported nothing floating.
- Smaller Sinai scene: cut by a third. The target of 3 GB is not confirmed.
- Chamber corner slots: closed in both files.
- Missing corner stones: where the west walls meet the north walls, every second course had no corner stone, from top to bottom, and the tops of hollow corners were black. `corner_stones()` lays them last, with seeds of their own, so no other stone changes. Looked at from above at three corners, before and after.

## Next steps

1. Done 2026-12-31: `web` for the masonry and both settings.
2. Render one small view of each setting, look at it, fix the most obvious fake thing, repeat. Start with `eye` and `air`.
3. Render `corner` and `ramp` of the masonry and judge whether the wear is too strong for a new building.
4. Measure memory with everything loaded. If it is too high, thin the land mesh first (`naz` and the ring count in each `build()`).
