# Materials, furniture and bronzework

Status when the project moved to another computer.

## Finished

- `studio/materials.py`: all 42 materials of the library. `get(name)` returns the Blender material.
- `public/assets/tex/`: 93 browser maps (31 sets) and `tiles.json`, which gives tile size, base colour, metalness and roughness for 43 names. The extra name is `charred`, for burnt logs. The maps are WebP, each under 450 KB.
- `furniture_tab` and `furniture_tmp`: the Ark without its cherubim, table, lampstand and incense altar.
- `bronzework`: both altars with their vessels, and the laver.
- Each asset has a `.blend` and a `.json` in `studio/work/assets` and a `.glb` in `public/assets`.

| Browser copy | Unique triangles | Drawn triangles | Budget |
|---|---|---|---|
| furniture_tab | 74,752 | 142,554 | 90,000 |
| furniture_tmp | 74,752 | 948,630 | 140,000 |
| bronzework | 88,885 | 142,755 | 90,000 |

The budgets are met when a shared mesh counts once. The drawn count of `furniture_tmp` is high because its tables and lampstands repeat. Use instancing in the browser.

Measured sizes in cubits, all within 1% of the text:

- Ark chest 2.502 x 1.503 x 1.501 (stated 2.5 x 1.5 x 1.5). Mercy seat 2.5 x 1.5.
- Table 2.001 x 1.001 x 1.501 (stated 2 x 1 x 1.5).
- Incense altar 1.001 x 1.002 x 2.002 (stated 1 x 1 x 2).
- Lampstand: 22 cups, 11 buds, 9 flowers, 7 lamps. The script stops if a count changes.
- Bronze altar 5.04 x 5.04 x 3.00 with rivets (stated 5 x 5 x 3).
- Great altar 20.02 x 20.02 (stated 20 x 20). The top is at 10.10 above ground.

The text gives no length for the Ark's poles. They are 9.6 long, so they stay inside a room 10 deep.

## Not finished

Very few final-quality renders were made, because the render queue was long. The request was at least three angles of each piece, looked at and corrected. That was not reached.

- Seen in Blender renders: the lampstand (two views) and eight materials in sunlight (goldWall, gold, goldRelief, silver, bronze, bronzeDark, stone, stoneDark). Those renders are older than some later changes to bronze, stone, stoneDark and goldWall.
- Never seen in a Blender render: Ark, table, incense altar, both bronze altars, laver, all vessels, the fire, and the other 34 materials (woods, cloths, hides, bread, gems, water, ember, ash and so on). They load and compile.
- Furniture and bronzework shapes were checked only in a quick browser preview.
- There is no complete swatch sheet, and the lamplight swatches have not been seen.

Pictures are in `studio/notes/renders`: `materials_sun.jpg`, `lampstand_1.jpg`, `lampstand_2_too_red.jpg`, `bronzework_web_preview.jpg`. The preview shows an earlier, paler bronze.

## Known faults

1. Settled on 2026-12-31: gold looked like copper in lamplight, because a flame of 1900 K holds almost no blue and gold takes away more at each bounce. The lamps now
   burn at 2700 K (a cheat, stated in `sky.py`) and the camera is balanced for 3000 K with a tint of -40. The Temple's rooms are gold all round, floor included, so their
   lamps burn at 4200 K (`LAMP_TEMPLE`) and the camera stands at 3600 K and -50 (`WHITE` in `render_world.py`). Measured in the hall: hue 26 before, 37 after. Pure gold
   is 38, copper 17. Lamps of 2700 K with a camera at 2200 K gave the same gold, but turned daylight at the doors teal.
2. Settled: the dark line across each lamp bowl was the oil cutting through the wall. The flames are hotter and less strong than before.
3. The altar fire was rendered in small panoramas and reads well. It has not been seen from close by.
4. `bronzework.blend` stores the full path of the two fire files. Rebuild it on a new computer, or the fire will be missing.
5. `check_assets.py` says that nothing is named `flame` in the two altars. The flames there are volumes, and the check looks only at meshes. The browser copy has simple flame meshes, which look like flat cones up close.
6. The fire on the great altar is smaller than the marker logs. This is deliberate: about 9.5 by 9 cubits.
7. The browser copy has no worn edges or soot, because those are painted in vertex colours that only the Blender shader reads.
8. No published measurement of bronze was found. Its colour is a mix of published copper and brass values. The sources are in the comment at the top of `materials.py`.

## Rebuild

Python 3.13 with `bpy` 5.3.1, `numpy` and `pillow`. Run from the repository root.

```sh
sh studio/fetch_all.sh python              # scans and skies, about 2 GB
python studio/materials.py bake            # my tool-mark maps, then all browser maps
python studio/build_bronzework.py fire     # the two fires, about 2 and 6 minutes
python studio/build_furniture.py           # furniture_tab and furniture_tmp, under a minute
python studio/build_bronzework.py          # bronzework, under a minute
python studio/check_assets.py furniture_tab furniture_tmp bronzework
```

`python studio/materials.py web bread bronze` remakes only the named browser maps.

Test pictures, written to `studio/work/shots`:

```sh
python studio/swatches.py sheet
python studio/build_furniture.py shot all                      # or: shot ark0 table1 lampstand2 incense0
python studio/build_bronzework.py shot altar0 laver1 vessels2  # also tmp_altar0, tmp_vessels0
node studio/tools/preview_web.cjs furniture_tab '[["table","tab.table",[-0.9,0.7,0.9],30,"loaf"]]'
python studio/tools/check_sizes.py
```

The preview takes seconds and needs no Blender. It shows shape and texture, not final light.

## Textures

Every downloaded texture is listed in `studio/fetch_all.sh` with its resolution. `CREDITS.json` does not record the resolution. On the day of the move each one was confirmed to be still offered at that resolution. The script itself was checked for syntax but not run as a full download.

Made here, not downloaded:

- `studio/work/textures/lib`: `planish.png`, `chisel.png`, `scratch.png` and `means.json`. `materials.py bake` makes them.
- `studio/work/textures/woven_*` and `figure_ephod`: made by the textile and figure scripts, not by mine.

`CREDITS.json` also lists five sources that are not texture folders: `human-base-meshes-bundle-v1.4.1`, `makehuman-base-mesh`, `makehuman-system-assets-skins`, `landsat8_sinai` and `srtm_elevation`. `fetch_all.sh` does not download them. See the notes for figures and terrain.

## Next steps

1. Rebuild, then run `swatches.py sheet` and look at every material in sun and lamplight.
2. Fix the red gold, the flames and the line on the lamps.
3. Render the bronze altar and check the fire.
4. Render three views of every other piece, fix the worst fault each time, and repeat.
5. Replace the browser flame meshes with animated flames.

## Notes received

- Done: Ark poles shortened to 9.6; one waiting render at a time; test pictures at most 800 pixels wide and 32 samples.
- Not reached: the full round of renders and corrections described above.
