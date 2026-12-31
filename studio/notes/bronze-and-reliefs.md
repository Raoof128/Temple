# Bronze and reliefs: the Sea, the stands, the pillars, the wall carvings

State when work stopped. Nothing is half-written. The four `.blend` files and the four web copies match the scripts.

## Files

| Asset | Script | Replaces | Web triangles (limit) |
|---|---|---|---|
| `sea` | `studio/build_sea.py` | `tmp.sea`: basin, gourd, petal, ox, water | 89,808 (90,000) |
| `stands` | `studio/build_stands.py` | `tmp.stands`: every part, with panel, palm and wreath | 89,270 (110,000) |
| `pillars` | `studio/build_pillars.py` | `tmp.jachin`, `tmp.boaz`: shaft, footing, capital, lily, network, pomegranate, wreath | 87,460 (90,000) |
| `reliefs` | `studio/build_reliefs.py` | `tmp.hekhal`, `tmp.debir`: palm, cherubCarving, openFlower. `tmp.doorsHekhal`, `tmp.doorsDebir`: carving, openFlower | 104,946 (110,000) |

- Shared tools: `studio/sculpt_lib.py`. Quick looks: `studio/preview_sculpts.py`.
- Studio copies: `studio/work/assets/<name>.blend` and `.json`. Together they hold 5.42 million different triangles (limit about 6).
- Web copies: `public/assets/<name>.glb`.
- Saved renders: `studio/notes/renders/`.

## Rebuild

Run from `studio/` with the Python that has Blender's `bpy` 5.3.1 and numpy.

1. `python fetch.py ph-model bull_head` and `python fetch.py ph-model lion_head`. The Sea needs the first, the stands need both. Only the shapes are used.
2. `studio/work/temple.json` and `temple.bin` must exist (`export_scene.mjs` writes them). `studio/work` is ignored by git.
3. Build. Each writes the `.blend`, the `.json` and the web copy, and does not need the render lock:
   - `python build_sea.py` (about 2 to 3 minutes)
   - `python build_stands.py` (about 1 to 2 minutes)
   - `python build_pillars.py` (about 1 minute)
   - `python build_reliefs.py` (about 1 minute)
   - Add `noweb` to skip the web copy.
4. Check: `python check_assets.py <name>` and `python preview_sculpts.py check`.
5. Real renders, two views at a time: `python build_<name>.py shot <folder> <view,view>`
   - sea: wide, oxen, rim, top, head, under
   - stands: wide, panel, wheel, top
   - pillars: capital, net, pair, foot
   - reliefs: wall, near, face, band, door

Fast previews without the renderer are listed at the top of `preview_sculpts.py`.

## Sizes, in cubits

| What | Text | Built |
|---|---|---|
| Sea, brim to brim | 10 | 9.99 |
| Sea, height of the bowl | 5 | 5.00, on a foot ring 0.11 deep that rests on the backs |
| Stand base | 4 by 4 by 3 | 4.00 by 4.00, top at 3.00 |
| Stand wheel | 1.5 | 1.50 |
| Stand basin | 4 | 4.00 |
| Pillar shaft | 18 high, 12 round | 18.00 high; scaled to a mean radius of 12 / 2 pi |
| Capital | 5 | 5.00 (top at 23.00; lily tips reach 23.02) |
| Pomegranates | 200 for each pillar | 200, in two rows of 100 |
| Chain wreaths | 7 | 7 |

## Requests from the coordinator

| Request | State |
|---|---|
| Capital 5 cubits high | Done. The cup inside the lily was raised to the full height, and `check_assets.py` no longer lists the capital. |
| `panel` in the stands | Done. A cast plate behind each side carries the name. |
| Gourd rows | Checked. They run from 6.98 to 7.32, right under the lily. They are lower than in the measured model because the petals now fill the space above. |
| Ox ring | Checked. All heads point out. Rumps are 2.7 to 3.3 from the centre, under the bowl. The ring is 16.4 across against 17.6. |
| Shaft too pale | Changed, not yet seen in a real render. The verdigris mask was above the shader's threshold almost everywhere. It is now kept to a few streaks near the top, with more brown grime. |
| Oxen too smooth and shiny | Changed, seen only in the fast preview. Folds at neck, dewlap, shoulder and flank are about twice as deep, the hump and dewlap have a chased coat, and there are dull patches and darker recesses. |

`check_assets.py` still lists `tmp.sea/petal` because the petals are part of the bowl casting.

## What has been seen in a real render

- Seen, and good: oxen and bowl (`sea_wide`, `sea_oxen`), stands (`stand_wide`, `stand_panel`), capital (`pillar_capital`). All of these show versions from before the last changes.
- `sea_rim.jpg` shows the old, faulty brim: flat petals with a hard crease and small teeth. It has since been remodelled and was checked only in the fast preview.
- Not seen since the change: new brim, new ox surface, new shaft colour, sharper stand panels.
- Never rendered: every relief (walls and doors), stand wheel and top close-ups, pillar foot.
- The web copies of the carvings, the Sea and the pillars have been seen in the web app (2026-12-31), raised as they should be. The page keeps a part's own material when it brings a normal map (`src/app/dress.js`). The stands have not been looked at. If a carving looks pushed in instead of raised, flip the green channel in `bake_normal` and `Atlas.add` in `sculpt_lib.py`.

## Known faults

- Twelve oxen share three castings, and ten stands share one. A long look will find the repeats.
- The lily bowl is still close to a straight-sided drum, because it keeps the measured profile.
- The corner posts of the stands are plain compared with the panels.
- The web Sea has a smooth lip without the gentle scallop, and its petals exist only in the normal map.
- The cherubim on the round band of the stands are tiny and have no faces.
- Fringe on the robes of the wall cherubim reads weakly.
- Door carvings, gem seating in the flower bands and the joins between wall tiles were placed from measurements and have not been inspected.

## Next steps, in order

1. `python build_reliefs.py shot <folder> wall,near`, then `face,door`.
2. `python build_sea.py shot <folder> oxen,rim`.
3. `python build_pillars.py shot <folder> pair,foot`.
4. Open the web app and look at the four web copies.
5. `python build_stands.py shot <folder> panel,wheel`.

## Sources

No freely licensed ox body turned up in the Smithsonian open 3D search, so the ox is sculpted, with a scanned head joined on. Both scans used are from Poly Haven, whose licence page puts all its assets under CC0 1.0: `bull_head` (oxen) and `lion_head` (lions of the stands). `horse_head`, `horse_statue_01` and `food_pomegranate_01` were downloaded and logged but are not used.
