# Cloth: where it stands and how to go on

State when the first machine was packed up. All paths are relative to the repository. "Python" below means the Python of a virtual environment with `bpy` 5.3.1 and numpy. The simulations also need a C compiler called `cc`; the solver compiles itself into `studio/work/cloth_*.so` on first use. The preview script also needs Pillow. Run the scripts from inside `studio/`.

## What is finished and what is not

| Asset | State | Replaces | Web copy, triangles |
| --- | --- | --- | --- |
| woven maps | Finished | texture maps, not a mesh | `public/assets/tex/woven_*.webp`, all under 700 KB |
| `veils` | Saved and usable. The script has newer settings than the saved file (see below) | `veil` of `tab.veil`, `screen` of `tab.door`, `half` of `tmp.veil` | 6,850 of 30,000 |
| `tent_coverings` | Saved and usable. Seen in quick previews only, never in a path-traced picture | `curtain`, `clasp` of `tab.linen` and `tab.goat`, `cover` of `tab.ram` and `tab.tachash` | 57,214 of 90,000 |
| `court_hangings` | Saved and usable, whole court. Only the south-east corner was looked at closely, and only in quick previews | five hangings of `tab.court`, `screen` of `tab.gate`, `cord` and `pin` of `tab.pins` | 50,336 of 70,000 |
| `camp` | Interim. Tents and household goods only. No standards. The page has its own light copy with standards, see `camp.md` | `tent` of `tab.camp` only | in `public/assets/camp` |

The twelve standards are a part of their own since 1 January 2027: `standards`, cloth blown by the wind, made with `python build_camp.py standards`. They take the place of the simple poles and banners in the rendered views.

## Rebuild commands

Put `nice -n 10` in front of simulations. They use one thread and must not hold the render lock. Run one at a time.

| Command | What it does | Time seen |
| --- | --- | --- |
| `python build_woven_maps.py [names]` | Thread-by-thread maps: linen, goatHair, linenCherub, veil, screen, hide. Needs the scans that `fetch.py` downloads and about 5.5 GB of free memory | about 1 minute for each map, 2 for the veil |
| `python build_veils.py` | Simulates and saves the veils | about 1.5 minutes |
| `python build_coverings.py sim` | Simulates the four layers, one on the other, into `work/cover_*.npz`. Finished layers are kept; `sim fresh` starts again | linen about 4 minutes, goat 23, ram up to 19, skins 7, on a busy machine |
| `python build_coverings.py` | Dresses and saves the coverings from those files. No simulation | 14 seconds |
| `python build_court.py` | Simulates and saves the whole court | about 5 minutes |
| `python build_camp.py` | Full camp with the twelve standards and the web copy. Never run to the end yet | not known, a few minutes expected |
| `python build_camp.py place` | The interim camp, from the file that `python build_camp.py test` writes. No simulation of its own | 2 seconds |

Every build script except the maps also takes `test`, which writes `work/<name>_test.blend` and saves no asset. The court test builds only the south-east corner.

Looking at the result: `cloth_preview.py` gives a rough picture in seconds without the render lock. Do not give it the whole camp, it is too many triangles. `cloth_look.py` makes a path-traced picture; it waits for the render lock before it loads the scene. The usage is at the top of each file.

## Measured sizes against the stated sizes (cubits)

- Linen curtains, along the cloth: 28.155 long (stated 28), widths 4.001 to 4.013 (stated 4).
- Goat hair curtains: 30.125 long (stated 30). Ten of the eleven are 4.004 to 4.103 wide. The last one, which lies in a heap behind the tent, is 3.85, which is 3.8% short, because creases in the heap are smoothed when the layer is dressed.
- Veil: 10.03 wide, 9.99 high (inferred size 10 by 10). Door screen: 10.01 wide, 9.59 high (measured model 9.5).
- Temple veil halves: 1.95 and 1.97 wide, where the measured model has 1.7. They are 9.00 high.
- Court: north 99.60 and south 99.63 long (stated 100), west 49.84 (stated 50), the two east flanks 15.00 and 14.97 (stated 15), gate screen 20.04 (stated 20). All hang 4.96 to 4.97 high (stated 5). The cloth itself is 3 to 6% longer than the run, because of the folds.
- Camp: 433 tents, none overlapping. Scale 0.72 to 1.09, so a few are smaller than the 0.85 of the measured model; that was needed to keep neighbours apart.

## Known faults

Veils
- Seen from a distance the saved veil looks slightly silky and its folds are shallow. `build_veils.py` already has less sheen, a stronger weave and more cloth in the folds, but it has not been run or looked at with those values.
- The door screen repeats its pattern once in its height, and this shows.
- The temple halves are wider than the measured part.

Coverings
- A strip of the linen shows on the ground at the two rear corners, where goat hair should cover it.
- Some skins on the roof show a small comb-like row of notches where two laps cross.
- The goat hair heap behind the tent has a few hard, flat creases.
- Not checked in a path-traced picture: hide shine, goat hair fuzz, clasps from inside.
- The peeling animation has not been tried with the web copy.

Court
- Never seen in a path-traced picture. Light coming through the linen, the dust at the hem and the hook close-up are therefore not judged.

Camp
- No web copy of this part. The page has its own, see `camp.md`. The standards are the part `standards`; their cloth differs by up to 2.5 cubits from the flat stand-ins, because it blows.
- Path-traced pictures of an earlier version showed goat hair that looked like felt, and clay that was too orange and clean. Both were changed (less sheen, a stronger weave, soot and dust on the pots and hearth stones), but the new version has not been looked at.
- Only six tent forms exist, so repeats can be seen from above.
- The flat ends of the rolled rugs and the smooth firewood are the weakest props up close.

Maps
- The web copy of the veil normal map is strongly compressed (quality 10) and may look blocky close up.
- The cherubim were drawn from general knowledge of Levantine ivories. No museum picture could be loaded for comparison.

## Next steps, in order

1. Run `build_veils.py`, look at the whole veil and at a close-up, keep the new version if it is better.
2. Make path-traced pictures of the coverings from the front, the rear corner and above, then fix the linen strip and the notches.
3. Make path-traced pictures of the court from inside, outside and close to a hook.
4. Run `build_camp.py test`, look, then run the full build for the standards and the web copy.
5. Try the web copies in the page: layer peeling, triangle counts, a better veil normal map.

## Requests that were not reached

- Path-traced views from three angles for the coverings and the court. The veils have two path-traced views of the veil and two of the door screen, but none of the temple halves.
- Many rounds of look and fix. The veils had about three, the camp two, the coverings two, the court one.
- The standards in the finished camp asset, and the camp web copy (60,000 triangles, shared meshes).

## Working rules that were given

- Take the render lock only for renders. Run simulations outside it, with `nice -n 10`, one at a time.
- Keep at most one of these jobs waiting for the lock. Load the scene after taking the lock. Put several views in one process, at 800 pixels and 32 samples or less.
- CC0 sources only, through `fetch.py`, which logs them in `CREDITS.json`.
- The outer hide is a choice, not a claim: the animal behind the word tachash is unknown.
- The text gives no emblems for the standards, so they stay plain woven bands.

## What is inferred, not stated

About 5% extra cloth in the folds of the court; the gold rods of the veil and the door screen; fringes, seams and stitches; the shape of the cherubim; the form of the tents and the household goods. The notes inside each asset say so too.

## For whoever joins the parts

- The meshes carry a point colour called `wear`: red is dust, green is soot or damp, blue is a lighter or darker lot of thread.
- Cloth materials carry a custom property `library` with the name used in `materials.py`. Gold, silver and bronze use the shared placeholders.
- `fetch.py` was used to load `fabric_leather_02` again at 4K, over the 2K files that `materials.py` also lists.
- Packed pictures inside the `.blend` files still remember the absolute path they were loaded from. This does no harm, because the packed copy is used.
- The `.blend` assets hold packed copies of the maps in `work/textures/woven_*`. In `veils.blend` that is 258 of 275 MB. Linking the maps by relative path would bring it to about 17 MB with no visible loss, as long as the maps travel with it. In `cloth_lib.py` the packing is done in `image()`. The same holds for the coverings, the court and the camp.
