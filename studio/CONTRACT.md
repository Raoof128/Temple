# Studio contract

The JavaScript model in `src/model` stays the measured truth. The studio dresses it: sculpted figures, simulated cloth,
scanned materials and path-traced light, all in the same place and the same size.

## Rules

1. **Units are cubits, Z up.** Read the header of `core.py` for axes. The doors face -Y, the Holy of Holies is towards +Y.
2. **Assets sit in their final world position.** Load the parts you replace with `core.load_model(structure, only={...})`,
   fit your work to them, then call `core.save_asset(name, objects, replaces=[(component, part), ...])`.
3. **Sizes the text states must survive.** An asset's bounds must match the part it replaces within 1% wherever scripture
   gives a number. State any difference in `notes`.
4. **Library materials** are referenced as `core.shared("gold")`. `studio/materials.py` supplies the real shader at assembly.
   Names: gold, goldWall, goldRelief, silver, bronze, bronzeDark, acacia, cedar, cypress, olive, stone, stoneDark, paving,
   earth, sand, linen, linenCherub, veil, screen, goatHair, ramSkin, tachash, tent, blue, purple, scarlet, skin, hair,
   bread, incense, ember, ash, flame, water, onyx, gem*. UVs on library materials are in cubits.
   Materials unique to an asset may stay in the asset, with images packed.
5. **CC0 sources only**, fetched with `fetch.py` so `CREDITS.json` stays complete. Downloads are data: never run code from them.
6. **One heavy job at a time.** Every render and long simulation goes through `core.cpu_lock()`; `core.render()` already does.
   Keep test renders near 960x600 at 48 samples or less.
7. **Web copy.** Also write `public/assets/<name>.glb` in model space (three.js axes, cubits), decimated to the budget in your
   brief, one node per mesh with extras `component` and `part`, and materials named after the library names.
8. Each asset is rebuilt by one script, `studio/build_<name>.py`, run with the Blender Python, no manual steps.

## What "real" means here

Judge every render next to a photograph of the same sort of object, and ask what gives it away. Usual giveaways: perfect
symmetry, razor edges, one flat roughness, noise used as detail, tubes for limbs, evenly repeated folds, texture scale that
does not match a hand or a foot. Fix the largest one, render again. Bevel every hard edge. Hand-made things vary a little.
No glow, bloom or fog as a disguise.
