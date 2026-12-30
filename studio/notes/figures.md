# Figures: the ark cherubim, the great cherubim, the high priest

State when work stopped. Only the ark cherubim exist as an asset, and they are a first version, not finished. The great cherubim and the priest exist as scripts only. There are no web copies of any figure, so the web scene must keep the primitive figures for now.

## What is finished and what is not

| Asset | Replaces | State |
|---|---|---|
| `cherub_ark_tab` | `tab.ark` part `cherub` | Saved. Shape good, gold render of the face not acceptable (fault 1). No web copy. |
| `cherub_ark_tmp` | `tmp.ark` part `cherub` | Same figures, placed in the Temple. Bounds checked, never rendered. No web copy. |
| `cherubim_debir` | `tmp.cherubim` part `cherub` | Not saved. Pose, wings, dress, fit and web code written. Robe simulation never completed (stopped twice, so that others could go first). |
| `priest_tab`, `priest_tmp` | every part of `tab.priest`, `tmp.priest` | Not saved. Pose, aged face, turban, beard, garments, stones, plate, hem, materials, assembly and web code written. Robe simulation never started. Skin, eyes, hair and cloth materials have never been rendered. |

## Sizes, in cubits

- Ark pair, measured on the saved assets: x -1.135 to 1.135 (the part it replaces: the same). y 24.703 to 25.297 (part: 24.662 to 25.338). z 1.663 to 3.154 (part: 1.661 to 3.205). In the Temple: y 50.703 to 51.297, z 4.683 to 6.174. They fill the length and are 0.05 lower than the old part. Scripture gives no size for these.
- Great cherubim, required by 1 Kings 6:23-28 and 2 Chronicles 3:10-13: each ten high (z 3 to 13), each ten from tip to tip (x -10 to 0 and 0 to 10), y about 51. `build_cherubim_debir.py` scales to exactly this and prints the bounds. Not yet run, so not yet checked.
- Priest: 1.75 m tall at 0.445 m to the cubit, at (3.4, -13, 0) and (4.0, -40, 0), facing -Y. Breastpiece half a cubit square. Not yet checked.

## Rebuild

Needs a Python with `bpy` 5.3.1, numpy, scipy and pillow. Run from the repository root.

1. `node studio/export_scene.mjs` if `studio/work/tabernacle.json` and `temple.json` are missing, and the textures the shared gold needs (see `materials-and-furniture.md`).
2. `python studio/fetch.py ph-hdri brown_photostudio_02` and `python studio/fetch.py ph-hdri studio_small_08`: light for test renders.
3. Ark cherubim:
   - `python studio/build_cherub_ark.py sim`: robe simulation, about 16 minutes on a shared 4-core machine. Skip it if `studio/work/figcache/cherub_ark_sim.npz` is there.
   - `python studio/build_cherub_ark.py peek`: fast shaded preview, no renderer, about 1 minute. Writes `fig_ark1.png` and `fig_ark2.png` to `studio/work/shots`.
   - `python studio/build_cherub_ark.py build`: writes both assets, under 2 minutes.
   - `python studio/build_cherub_ark.py web`: writes `public/assets/cherub_ark_*.glb`. Never run yet.
   - `python studio/build_cherub_ark.py shot three face`: test renders. Views: side, three, face, hands, back, feather.
4. Great cherubim: `python studio/build_cherubim_debir.py sim`, then `peek`, `build`, `web`, `shot one face`. Only `sim` has been started before.
5. Priest: `python studio/build_priest.py sim`, then `build`, `web`, `shot front face`. Two layers of cloth, so expect a longer simulation. Previews: `python studio/figure_tools/priest_garment_test.py` and `priest_head_test.py ab`.

Add `pinned` after `sim` to run it without taking the render lock. The first run of anything downloads the bodies and makes the cached files below.

## Files

Scripts, in git:

- `studio/figure_lib.py`: bodies, pose, skinning, cloth, feathers, hair, jewellery, letters, web export. `people_lib.py` also imports it, so keep its function names.
- `studio/build_cherub_ark.py`, `build_cherubim_debir.py`, `build_priest.py`: one per figure.
- `studio/figure_tools/peek.py`: the fast previewer. `priest_garment_test.py`, `priest_head_test.py`: the two priest checks.
- `studio/notes/renders/figures_*.jpg`: pictures of the present state.

Data, in `studio/work`, not in git:

- `figcache/cherub_ark_sim.npz` (1.9 MB): the draped robe of the ark cherubim. The only file here that takes long to remake.
- `figcache/scan0.npz` to `scan3.npz`, `mhbase.npz`, `head_uv_0.06.npz`, `w*.npz`: bodies, head map and bone weights. Made again by the scripts in a few minutes.
- `assets/cherub_ark_tab.blend`, `cherub_ark_tmp.blend` with their `.json`: made again by `build`.
- `dl_basemesh`, `dl_mh`: downloads, fetched again when missing.
- `textures/figure_ephod`: the woven pattern, made by `brocade()` in `build_priest.py`.

## Sources

Recorded in `studio/CREDITS.json`; licences read in the files themselves.

- Human Base Meshes v1.4.1, Blender Studio. Its README text block says "All provided assets are public domain under the CC0 license". A stray licence block in the same file covers a stylised rig (CC BY 4.0) that is not used. The body is a blend of the male and female scans with changed features, so it is neither person.
- MakeHuman base mesh and the skin pictures in the system asset pack: CC0, stated in the file headers. Only skin colour is used, for the priest.
- Poly Haven light pictures, CC0.

## Known faults

1. **The ark cherub's face melts in gold.** The shape is crisp (`figures_ark_shape_close.jpg`), but in the render eyes, nose and mouth blur (`figures_ark_gold_face_fault.jpg`). Likely cause: the edge softening (Bevel node) in the shared gold is about 0.009 cubits, wider than an eyelid on a figure one cubit tall. It also dulls feather barbs and hair. To test: render once with that node off. Then either lower the radius for small work in `materials.py` or give the figures their own gold.
2. The gold is mirror-bright on smooth skin and cloth. Hammered gold needs slightly more roughness and fine tool marks there.
3. The figure scripts were changed after the two ark assets were saved: no hidden robe lining, 28% fewer points along each feather. This makes the file lighter (the saved pair holds about 5 million points) but the new version has been checked for syntax only.
4. All web export code, and `build` for the great cherubim and the priest, is written but has never been run. Expect errors.
5. Wig locks behind the shoulder bunch into loops in places. The fingers are a little stiff.
6. The `face` view is aimed too high and cuts off the chin. `three` cuts off the wing tops.
7. The priest's cloth fit is untested: the pictures of him use an uncut robe pattern as a stand-in, so the sleeves miss the arms.

## Traps already met

- Do not drive the cloth's collider with Blender's Armature modifier. It ignored the drop into the kneel and wrecked a whole simulation. `moving_body()` writes positions into timed shape keys instead.
- Leave hands and forearms out of the collider (`leave=`) when they cross the lap, or the cloth climbs over them.
- Keep every figure clothed in every saved picture, test pictures included.

## Next steps

1. Settle fault 1, then render the ark face, hands and side again. Faces and hands matter most.
2. Rebuild the ark assets, check the bounds, write the web copy (limit 60,000 triangles for the pair) and look at it in the web scene.
3. Simulate and build the great cherubim. Look at face, hands, hem and feathers from close by. Check ten by ten cubits. Web limit 120,000 triangles.
4. Simulate and build the priest. Then judge skin, eyes, beard and cloth in real renders. Web limit 70,000 triangles.
5. The brief asks for six or more look-and-fix rounds per figure. The ark pair has had several on shape and one in gold; the others have had none in gold or skin.

## From the brief, still to be met

- Web copies: baked normal maps of 1K to 2K, JPEG or WebP, at most 1.5 MB per asset, model axes, no Draco or Meshopt, one node per part with `component` and `part`.
- Great cherubim: carved-wood character under the gold leaf (`tooled()` in `figure_lib.py` is the start of it), robe hem and feathers good from close by.
- Priest: skin with pores and scattering, real hair for beard and brows, checker-woven linen, stones with twelve different looks, a face like no real person.
- The person who commissioned this asked for figures that are hyper realistic, with nothing that looks machine-made.
