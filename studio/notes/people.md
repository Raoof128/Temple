# The nine people: state, rebuild, sources, next steps

## State in one line

**No person is finished.** There is no `ppl_<id>.blend` in `work/assets` and no `ppl_<id>.glb` in `public/assets`, because no figure has
been through a path-traced render yet. What exists is the whole pipeline as code, all nine people described in it, and previews from
a small rasteriser of our own (`notes/people_preview.jpg`: eight faces in three expressions, one
beard test). Those previews have no skin scattering, no real hair shading and no eye colour. They are not renders.

## Per person

| id | face, 3 expressions | stance, hands, props | hair or beard | clothes simulated | rendered, saved, web copy |
|---|---|---|---|---|---|
| mirror | seen as a dressed figure, reads well | seen, good | written, never looked at | yes, all three poses, `work/people/sim/mirror.npz` | no |
| porter | seen, good | seen, good (then made bulkier, seen again) | written, never looked at | no | no |
| huram | seen, good | seen, good | seen from three sides, beard good, bald crown wrong | no | no |
| ithamar | seen, good | seen; the pen behind the ear was moved afterwards, not looked at again | written, never looked at | no | no |
| solomon | seen, good | seen; chin hand and gold band changed afterwards, not looked at again | written, never looked at | no | no |
| bezalel | seen, good | seen, good | written, never looked at | no | no |
| lamps | seen, good | seen, good | beard and wound cap written, never looked at | no | no |
| oholiab | seen, good | seen; head goes back a little too far in the reaction | written, never looked at | no | no |
| trumpeter | seen, good | seen, good; the bell of the trumpet is large | wound cap written, never looked at | no | no |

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

**Never run so far:** the stages `shot`, `save` and `web`; the build of skin, eye, hair, cloth and metal materials; belts, sashes, sandals, stitches,
aprons, skeins of thread; every simulation except the mirror woman's. The simulation code was reorganised after her cloth was made: her stored cloth was
checked to have the right number of points for the new pattern, but the new code has not simulated anything. Expect ordinary bugs.

## How it works

- `people_lib.py`: body from base mesh and shape targets; expressions from face units; own rig with reaching arms; painted wrinkles, pores and
  colour for the head; own cloth solver in C; eyes, hair strands, materials; finishing of cloth (thickness, hems, stitches).
- `build_people.py`: `Figure` holds what all share (dressing, belts, head cloths, caps, curls); one class per person holds spec, faces, poses, clothes, props.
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
- Huram's bald crown still shows painted stubble from the skin photograph. `head_maps` has a `scalp` setting to look at first.
- A few stray hairs hang free below the nape and behind the jaw, where the head mesh ends.
- The mirror woman's scarf slides back in the laugh; the grey hair at her brow has to cover the gap. The sleeve pokes through the scarf in two small places in the
  preview; `wear(..., over="tunic")` is meant to cure it and is untested.
- Her chest showed through the robe in the talk pose. The hidden trunk is now smoothed (`soften_chest`), but her stored cloth is older than that change, so simulate her again.
- Lips were too pink in the face previews. The men's values were lowered afterwards and not looked at again.
- Ithamar's inscriptions are short words and tally strokes in the old script. Nobody has checked them.
- Test renders in `shots` use a plain sand ground and sun, not the building.

## Next steps

1. `python build_people.py mirror sim shot`, fix what breaks, look at the close-up first. She sets the level for the rest.
2. When she holds up: `save web`, then check her on her spot in the building.
3. Then porter, huram, ithamar, solomon, bezalel, lamps, oholiab, trumpeter: `barber`, `sim quick`, `shot`, look, fix, `save web`.
4. Fewer excellent people beat nine poor ones.

## Asked for and not reached

- Path-traced full and close-up pictures of each person, reviewed and corrected.
- The nine `.blend` assets and the nine web copies (idle pose, at most 18,000 triangles and 900 KB, one colour and one normal map of 1K, own material).
- All three poses of a person under about 400 MB when loaded: not measured.
- Checking that faces resemble no real person at render quality, and that each standing point works inside the building.
- Sweat, dust, gold dust, burn marks and dyed hands exist in the code and have never been seen.
