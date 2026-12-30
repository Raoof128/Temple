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
| Render on a graphics card | Set `TEMPLE_GPU=METAL` (Mac), `OPTIX` or `CUDA` (NVIDIA). Try `studio/speed_test.py` first |
| Change the story | `src/game`, then `npm test` |

Blender scripts need Python 3.13 with `bpy` 5.3.1. Wrap every render in `core.render` so only one runs at a time. `studio/CONTRACT.md` has the rules for sculpted parts.

## Log

- Raouf: 2026-12-30. Built the measured model, search, MCP server, explorer, photoreal pipeline and game. Details in `CHANGELOG.md`.
- Raouf: 2026-12-30. Added `studio/check_assets.py`. Run it after rebuilding any sculpted part.
- Raouf: 2026-12-30. Renders can use a graphics card through `TEMPLE_GPU`. Metal is untested so far.
- Raouf: 2026-12-30. Packed the project to move to another computer. Start from `docs/HANDOVER.md`. Working files travel in `studio/pack`; run `python3 studio/pack.py pack` before pushing changed ones.
- Raouf: 2026-12-30. Added `CLAUDE.md` with the first steps on a Mac and the routine for each session.
