# Figures: the ark cherubim, the great cherubim, the high priest

State on 2026-12-31. The ark cherubim and the great cherubim exist as assets and stand in the published viewpoints. The priest exists as an asset since the same day.

## What is finished and what is not

| Asset | Replaces | State |
|---|---|---|
| `cherub_ark_tab` | `tab.ark` part `cherub` | Saved. The face is sharp now (fault 1). Web copy seen in the browser. |
| `cherub_ark_tmp` | `tmp.ark` part `cherub` | Same figures, placed in the Temple. Seen in `s-debir` and in the browser. |
| `cherubim_debir` | `tmp.cherubim` part `cherub` | Saved and rendered, alone and in `s-debir`. Exactly ten cubits high and ten from tip to tip. The saved copy is slimmed to 454,000 points a figure for a computer with 8 GB; `build` makes the full one again in 15 seconds from the simulation. |
| `priest_tab`, `priest_tmp` | every part of `tab.priest`, `tmp.priest` | Saved: both layers of cloth simulated, face, eyes, hands, breastpiece, hem and back looked at in test renders. The files are older than the eye fix of 2026-12-31 (the cornea faced inwards): run `build` and `web` again. |

## Sizes, in cubits

- Ark pair, measured on the saved assets: x -1.135 to 1.135 (the part it replaces: the same). y 24.703 to 25.297 (part: 24.662 to 25.338). z 1.663 to 3.154 (part: 1.661 to 3.205). In the Temple: y 50.703 to 51.297, z 4.683 to 6.174. They fill the length and are 0.05 lower than the old part. Scripture gives no size for these.
- Great cherubim, required by 1 Kings 6:23-28 and 2 Chronicles 3:10-13: each ten high (z 3 to 13), each ten from tip to tip (x -10 to 0 and 0 to 10), y about 51. `build_cherubim_debir.py` scales to exactly this and prints the bounds: z 3 to 13, x -10 to 0 and 0 to 10.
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
4. Great cherubim: `python studio/build_cherubim_debir.py sim`, then `peek`, `build`, `web`, `shot one face`. The simulation takes 3 minutes on the M2.
5. Priest: `python studio/build_priest.py sim`, then `build`, `web`, `shot front face`. Two layers of cloth: 7 minutes on the M2 for the simulation, half a minute for `build`. Previews: `python studio/figure_tools/priest_garment_test.py` and `priest_head_test.py ab`.

Add `pinned` after `sim` to run it without taking the render lock. The first run of anything downloads the bodies and makes the cached files below.

## Cloth that sinks into the body

A robe that seems to slide off the shoulders may be going through them. Measure it: the share of cloth points inside the body, not only the look.
The priest's tunic began with 1.3% of its points above the chest inside the skin. Contact was two-sided, so they were held inside and pulled the
rest after them: 73% after 140 frames. `collider()` is now one-sided and pushes them out: 0.1%. Sash, stiffness, contact within the cloth, sleeve
length, arm pose and friction were tested one by one and were not the cause. The two pairs of cherubim were simulated before this and look right.
`people_lib.py` has its own solver with a fault of its own, also cured (`people.md`).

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

1. Settled on 2026-12-31: the ark cherub's face melted in gold because the edge softening (Bevel node) was wider than an eyelid. A part saved with `fine=1` now keeps its sharp detail
   (`G.fine` in `materials.py`). Rendered with and without: eyes, lids, lips and hair are clear. Hands, side and back have not been rendered again.
2. The gold is mirror-bright on smooth skin and cloth. Hammered gold needs slightly more roughness and fine tool marks there.
3. The figure scripts were changed after the two ark assets were saved: no hidden robe lining, 28% fewer points along each feather. This makes the file lighter (the saved pair holds about 5 million points) but the new version has been checked for syntax only.
4. Web copies exist for both pairs of cherubim and for the priest (69,348 triangles, 3.3 MB), and were seen in the browser.
5. Wig locks behind the shoulder bunch into loops in places. The fingers are a little stiff.
6. The `face` view is aimed too high and cuts off the chin. `three` cuts off the wing tops.
7. Cured 2026-12-31: the priest's garments are simulated on his own body and fit in the test renders.

## Traps already met

- The body loses everything the robe hides, shins included. On a standing figure that leaves a gap under the hem: pass `shin=` to `cherub()` so the lower legs stay up to that height.
- Do not drive the cloth's collider with Blender's Armature modifier. It ignored the drop into the kneel and wrecked a whole simulation. `moving_body()` writes positions into timed shape keys instead.
- Leave hands and forearms out of the collider (`leave=`) when they cross the lap, or the cloth climbs over them.
- Keep every figure clothed in every saved picture, test pictures included.

## Next steps

1. Render the ark hands and side again. Faces and hands matter most.
2. Rebuild the ark assets, check the bounds, write the web copy (limit 60,000 triangles for the pair) and look at it in the web scene.
3. Great cherubim: look at the hands and the feathers from close by. Web limit 120,000 triangles.
4. Look at the priest from close by in more light than the studio lamps and one court view. Web limit 70,000 triangles.
5. The brief asks for six or more look-and-fix rounds per figure. The ark pair has had several on shape and one in gold; the others have had none in gold or skin.

## From the brief, still to be met

- Web copies: baked normal maps of 1K to 2K, JPEG or WebP, at most 1.5 MB per asset, model axes, no Draco or Meshopt, one node per part with `component` and `part`.
- Great cherubim: carved-wood character under the gold leaf (`tooled()` in `figure_lib.py` is the start of it), robe hem and feathers good from close by.
- Priest: skin with pores and scattering, real hair for beard and brows, checker-woven linen, stones with twelve different looks, a face like no real person.
- The person who commissioned this asked for figures that are hyper realistic, with nothing that looks machine-made.
