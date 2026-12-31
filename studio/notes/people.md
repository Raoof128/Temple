# The nine people: state, rebuild, sources, next steps

## State in one line

**All nine have been path traced in three poses and looked at from close by (2026-12-31). They are saved, and their web copies stand in the browser model.**
They also stand in the rendered viewpoints, in three poses each, and were looked at there and in the page.
For a new light copy alone: `python build_people.py <id> idle web`, about a minute, then `python3 index_assets.py`.

## Per person

| id | three poses rendered and seen | clothes simulated | saved, web copy, in the views |
|---|---|---|---|
| mirror | yes; the talking mouth is a little stiff | yes | saved, web copy, in the views |
| porter, huram, ithamar, bezalel, lamps, oholiab, trumpeter | yes, with all fixes below | yes | saved, web copy, in the views |
| solomon | yes | yes | saved, web copy, in the views |

## Commands (run from `studio/`, with the Python of `requirements.txt` plus scipy 1.18.1; a C compiler named `gcc` must exist)

    python fetch_people.py                      source data into work/people (about 510 MB to download, checksums inside)
    python people_checks.py faces <ids>         bald faces, about 25 s each, no render lock
    python people_checks.py barber <ids>        hair, beard, cap from three sides, about 25 s each
    python people_checks.py stance <ids>        posture, hands, props, about 5 s each
    python build_people.py <id> sim quick       cloth simulation (80 s for the mirror woman, under the shared lock) and a preview
    python build_people.py <id> shot            six views in one render call: three full figures, three close-ups
    python build_people.py <id> save web        writes work/assets/ppl_<id>.blend and public/assets/ppl_<id>.glb
    python build_people.py <id> sim tunic       forget the stored tunic and drape it again

`fetch_people.py` was checked by unpacking the archives already here and comparing them with the folders in use; the download step itself was
not repeated. The scans `caban`, `rough_linen`, `hessian_380`, `wool_boucle` and `Leather029` must be in `work/textures`.
Do not copy `work/people/cache` to another computer: it holds a compiled library for one processor. It is made again by itself.

**Why new cloth slipped (found 2026-12-31).** The solver was compiled with `-ffast-math`. With Apple's compiler every robe then slid about 7 cm to one side
(four runs of four, each with another order of the constraints). Without that flag it stayed in the middle (six of six), 4 to 9 cm on average from the stored cloth,
with a neckline about 1.5 cm lower. Which calculation goes wrong was not traced. Her original cloth is still in use.

**Aprons and the Porter's head cloth (found 2026-12-31).** These are marked `over` and are draped after the tunic, not with it.

- Simulated together with the tunic, an apron's corners were drawn in through it. The Porter's head cloth settled well but was pulled off his head as he moved from pose to pose.
- They are now hung fresh in each pose and left to settle on the finished tunic (`Drape.wear_over`).
- An apron lies on a smooth shell round the outermost folds (`shell()` in `simulate`). On the tunic itself, the leather was caught in a narrow fold when Bezalel crossed his arms.
- The row under the apron string is pinned evenly round the waist.

**White eyes and floating caps (found 2026-12-31).** Three faults that looked like bad poses and were not.

- The faces of the cornea pointed inwards. Seen from behind, a surface with a refractive index mirrors everything beyond about 47 degrees, so eyes seen at a slant turned white. `eye_mesh` now turns them outward. A clear surface that looks too bright is worth this check first.
- `cut()` wrote the poses anew each time a tunic was put on, so heads that `cloth()` had raised sank again in every pose but the first.
- `torso()` and `cut()` left the body in another pose, and a cap made after the sash was fitted to that one. Both now put the pose back. Anything that only measures must do the same.

**The lamp keeper's own light (2026-12-31).** He faces the doors, so only cool daylight reached his front, and a camera balanced for lamps in a room of gold
turned him teal. In `render_world.py` a soft warm light (`FILL`, 95 W at 2700 K) falls on him alone, like the lamp of a portrait photographer. It is a cheat, and the only one of its kind.

## How it works

- `people_lib.py`: body from base mesh and shape targets; expressions from face units; own rig with reaching arms; painted wrinkles, pores and
  colour for the head; own cloth solver in C; eyes, hair strands, materials; finishing of cloth (thickness, hems, stitches).
- `build_people.py`: `Figure` holds what all share (dressing, belts, head cloths, caps, curls); one class per person holds spec, faces, poses, clothes, props.
- Eyelids follow the gaze (`lids`). `chin` raises a head after the simulation and takes the head cloth along. `P.tuck` keeps a robe below the cloth
  over it, and `P.end_under` ends hairs there.
- Figures are built in metres, facing -Y, left hand at +X, soles on z = 0, then scaled to cubits, turned to the camera and put on the spot in `cast.json`.
- Each object carries `component` = `ppl.<id>`, `part` = `person`, `pose` = `idle`, `talk` or `react`.

## Sources and licences (all entered in CREDITS.json)

| what | address | licence, and where it was read |
|---|---|---|
| base mesh, shape targets, rig, fitted parts | https://extensions.blender.org/download/sha256:c075b3e9b94b8e5556a5f03f4653602d02ea306de08126e8f55ed6dee28a2dad/add-on-mpfb-v2.0.18.zip | data CC0, header of `base.obj` and of the material and fit files; the add-on's program code is GPL v3 and is neither run nor copied |
| skins, eyes, teeth, tongue, lashes | https://files.makehumancommunity.org/asset_packs/makehuman_system_assets/makehuman_system_assets_cc0.zip | CC0 for all 94 entries, `packs/makehuman_system_assets.json` |
| face expressions | https://files.makehumancommunity.org/functional/faceunits01.zip | CC0, `packs/faceunits01.json` |
| skins, pack 1 | https://files.makehumancommunity.org/asset_packs/skins01/skins01_cc0.zip | CC0, `packs/skins01.json` |
| skins, pack 2 | https://files.makehumancommunity.org/asset_packs/skins02/skins02_cc0.zip | CC0, `packs/skins02.json` |

The asset site asks programs not to download again and again, so keep the archives. No ready-made clothing files are used: every garment is a flat
pattern in the code, draped by the solver. The Human Base Meshes bundle is not used for these people.

## Known faults

- The fine linen of Ithamar, Solomon, the lamp keeper and the trumpeter was written for the scan `woven_linen`. That scan has no entry in CREDITS.json, so its source is
  not established and the code now uses `rough_linen` instead. A finer weave with a known CC0 source would suit them better.
- The stand-in garment of the `stance` check is too close-fitting on the chest. Use those pictures for hands and balance only and do not publish them.
- A few stray hairs hang free below the nape and behind the jaw, where the head mesh ends.
- The mirror woman's laugh: a small piece of sleeve still shows in front of the scarf behind her fingers. Leaving out hidden parts of the robe cured it but tore a hole at her
  chest, so only the belt is trimmed that way.
- Browser copies: a face that uses one corner twice makes Blender hang in edit mode. `quads()` writes triangles that way, so `F.mesh` now turns them back into real triangles.
- In the browser copy the hair on top is a few hundred flat ribbons over painted hair. It holds from a step away, not from close by. She also stands still: the copy holds the idle pose only.
- Ithamar's inscriptions are short words and tally strokes in the old script. Nobody has checked them.
- Test renders in `shots` use a plain sand ground and sun, not the building.

## Next steps

1. Rendered again after a change: `POSES=only studio/tools/render_all.sh <folder> temple:s-sea` gives the talking and reacting poses, `PATCH=1` with it also lays the idle pose over the finished picture. Then `publish_panos.py <folder> s-sea`.
2. The trumpeter's tunic is hitched up on one side while he talks.

## Not checked

- Whether all three poses of a person stay under about 400 MB when loaded.
- Whether any face resembles a real person.
