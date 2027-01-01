# Changelog

## 2027-01-01

- Raouf: The view before the inner doors is rendered at 8192 x 4096, with the altar outside the open door. Nineteen of the 20 day views now have this size; the Holy of Holies is left. The repaired stonework, with its paved doorway, is packed in `studio/pack`.
- Raouf: The view among the lampstands is rendered at 8192 x 4096, with the lamp keeper in his three poses and the altar outside the open door.
- Raouf: The great hall is rendered at 8192 x 4096, with the altar and the court outside its open door. The view through a door can now be rendered in one piece across the join of the picture.
- Raouf: The porch of the Temple is new by day at 8192 x 4096. The bronze altar, the Sea, the hills and the city now show through its opening; they had been left out of every picture taken indoors. The dark hole in the floor of the doorway is paved, in the page too. Dusk and night of the porch are still the older pictures.
- Raouf: All nine views of the Tabernacle are new by day at 8192 x 4096. Oholiab, the woman of the mirrors and Bezalel are finer in all three poses, and the camp seen from above has its twelve cloth standards. Dusk and night of the Tabernacle are still the older pictures, with flat flags and dark bushes.
- Raouf: The view before the altar of the Tabernacle is new by day at 8192 x 4096, and Ithamar is finer when he talks and reacts.
- Raouf: The four views in the Temple's court are new by day at 8192 x 4096: the gate, the steps, the bronze Sea and the wheeled stands. The gate opens on the living street and roofs show over the south wall. Solomon, the trumpeter and Huram are finer in all three poses. Dusk and night of these four are still the older pictures without the city.
- Raouf: The gate of the court is new by day at 8192 x 4096. The twelve standards of the camp are cloth in the wind, not flat boards, and Porter is finer in all three poses.
- Raouf: Bushes and trees were drawn as whole cards on black ground in the rendered views under the open sky, because the plant files point at pictures without transparency. `fetch.py` now brings the masks and `terrain_lib.cut_out()` uses them. Views rendered before this still show dark bushes and are being replaced one by one.
- Raouf: The trodden path no longer stops at a line where the court's ground meets the land.
- Raouf: The open Temple view looks over the city too, by day, dusk and night, at 8192 x 4096. A gap in the ground under the gate was found while checking, and closed.
- Raouf: `render_world.py --box` renders one small part of a finished picture again, so a local flaw no longer costs a full render.
- Raouf: The view above the court looks over a living Jerusalem, by day, dusk and night: 160 footprints, about 490 people and animals, neighbours on the roofs, lamps after sunset. A reconstruction, as the page says. See `studio/notes/city-from-above.md`.
- Raouf: Rendered views can be 8192 x 4096. The page shows the small picture first, then 4096, then the large one on computers with room for it. Phones stay with 4096. `tests/photo.test.js` checks the files.
- Raouf: The desert camp is alive in the browser model: **Into the camp** beside the Tabernacle. All 433 tents with ways between them, hearths, twelve standards, people and flocks, by day, dusk and night. Built by `studio/build_camp_web.py`, checked by `tests/camp.test.js`.
- Raouf: Dusk and night for the 15 viewpoints that see the sky, each looked at before it went in. The camp has fires after sunset, gold stays gold in lamplit rooms, and the porch has its own exposure (`EVENING` in `studio/render_world.py`).
- Raouf: The path before the gate of the court runs on into the road. It used to end in a straight line. The day views of the gate, the camp and the open tent are new.
- Raouf: Bezalel stands in the day view from the tent door, where he was missing.
- Raouf: The north-west corners of the Temple had no corner stone in every second course. They are whole now, and hollow wall tops are closed. The view with the roof off is new at all three hours.
- Raouf: Measured the street again with all people and animals: 60 frames a second by day, dusk and night on the MacBook Air. A real phone, Safari and the sound are still to be tried.

## 2026-12-31

- Raouf: Ran the explorer, the game and the studio on a MacBook Air M2 with 8 GB. Added `studio/tools/guard.py`, which stops a heavy job before memory runs out.
- Raouf: Gold no longer looks like copper in lamplight. Lamps burn whiter than real flames, more so in the Temple, and the camera is balanced for them. `studio/sky.py` says what is not true to life.
- Raouf: The faces of the Ark cherubim are sharp. The edge softening of the gold was wider than an eyelid.
- Raouf: Finished the woman of the mirrors in three poses, with a browser copy that stands in the game. Fixed eyelids that did not follow the eyes, cloth that passed through other cloth, a gap at the wrist and sandals that caught points of the right hand.
- Raouf: Browser copies of people no longer hang. Triangles were stored as faces that use one corner twice, and Blender never came back from those.
- Raouf: `studio/render_world.py --lean` leaves out what a viewpoint cannot see and thins what is far away (`studio/slim_asset.py`). `studio/tools/render_all.sh` renders large panoramas in strips and `studio/develop.py` cleans and joins them. No step holds the whole picture.
- Raouf: `scripts/check_explorer.mjs` now uses the right shortcut on a Mac, and the browser checks draw on its graphics card.
- Raouf: The oil in the lamps no longer cuts through the bowls.
- Raouf: Rendered all 20 viewpoints at 4096 x 2048 and put them in the page. Each was looked at before it went in.
- Raouf: Built the great cherubim of the inner room (1 Kings 6:23-28) in place of plain stand-ins. They measure ten cubits by ten.
- Raouf: Thirteen wall stones came through the gold at the two ends of the house, one as a black patch beside the hall door. They now keep behind it.
- Raouf: Panoramas no longer show a line behind the viewer. `render_world.py --seam` renders a strip across the join and `develop.py --seam` lays it over.
- Raouf: Distant parts are thinned by what a pixel can show, so the view without coverings fits in 5 GB instead of 7.
- Raouf: The carvings on the Temple walls, the bronze Sea, the stands and the pillars show their relief in the browser. The page used to swap their material for a plain one and lose it.
- Raouf: Gold in the browser model reflects the rendered view of the room it stands in, and lamps there are less orange.
- Raouf: Browser copies of the great cherubim and the Ark cherubim, and new ones of the stonework and both landscapes.
- Raouf: Day and dusk in the browser model are lit closer to the rendered views: a brighter sky and sun, shadows that are not black, and ground in the colour it has in the renders.
- Raouf: Built the high priest: face, beard, both layers of cloth, ephod, breastpiece with twelve stones, bells and gold plate. He stands in the model, and the eleven viewpoints that show him were rendered again.
- Raouf: His robes no longer sink into his body. Cloth now meets the body from outside only (`collider()` in `studio/figure_lib.py`).
- Raouf: Found why new robes of the people came out crooked. The cloth solver was compiled with `-ffast-math`, and with Apple's compiler every robe slid 7 cm to one side.
- Raouf: The glow round a chosen item follows its detailed copy. It used to keep the outline of the plain part.
- Raouf: Renders thin people who stand far away, hair included, also when seen from indoors. `guard.py` lets a peak of a second or two pass.
- Raouf: Rendered the other eight people of the game in three poses each. They are not saved yet, so the game still shows plain stand-ins for them.
- Raouf: Aprons and the Porter's head cloth are draped over the finished tunic, fresh in every pose. They used to fall off or get caught in its folds.
- Raouf: Eyes no longer turn white when seen at a slant. The faces of the cornea pointed inwards and mirrored the surroundings. The high priest had the same fault. His script is fixed, but his saved model and the one of the woman of the mirrors are not built again yet.
- Raouf: Heads stay raised in all three poses, and wound caps fit the head they sit on. Measuring the body used to leave it in another pose.
- Raouf: Teeth are ivory instead of grey, legs are no longer missing below short tunics, and the dye on Oholiab's hands is uneven.
- Raouf: Added the living city. "Into the city" beside the Temple counts the years back to about 950 BC and sets you down in a street of Jerusalem at the feast of 1 Kings 8:2, with houses, stalls, oil lamps and 209 people who walk, trade, talk and carry water jars and baskets on their heads. Streets, houses and people are invented, and the page says so. Notes in `studio/notes/city.md`.
- Raouf: The street has day, dusk and night, and street sound that stays off until it is turned on. The address is `#temple/city`.
- Raouf: `tests/city.test.js` checks that no path runs through a house, through the wall of the court or towards the altar, and that every stored walk closes on itself.
- Raouf: The picture gets a little softer in the busy street before it gets slow.
- Raouf: Saved all nine people and the high priest with clear eyes. The people stand in the browser model in place of the plain stand-ins. The rendered viewpoints still show the old state.
- Raouf: Silver, bronze and gold that people carry now shine like metal in the browser. Solomon has more strands of hair there.
- Raouf: `studio/check_assets.py` compares people with the floors of their building. The lamp keeper stands on a raised floor and was reported as floating.
- Raouf: Rendered the 14 viewpoints that show people again, at 4096 x 2048. All nine people and the high priest stand in them as they are now, and the nine talk and react there. Each view was looked at before it went in.
- Raouf: `studio/tools/render_all.sh` builds and thins a scene once, saves it, and opens it in a new process for every strip and pose. Views that needed more than 7 GB before now fit on a Mac with 8 GB. `SPP`, `NOISE`, `GB`, `WIDTHS`, `POSES=only` and `PATCH=1` steer it.
- Raouf: `studio/publish_panos.py <folder> <views>` publishes single views and leaves the others alone.
- Raouf: The lamp keeper has a soft warm light of his own. Only cool daylight reached him, and in a room balanced for gold he looked teal. This is not true to life; the notes say so.
- Raouf: A white speck above the Porter's lip is gone. It was sunlight on skin, drawn with too few samples.
- Raouf: In the game, tall panels no longer cut off the heads of people in the photoreal view, on phones above all. The view looks higher and wider when little of it shows, and aims again when the panel changes.
- Raouf: Animals in the city: donkeys on a halter with firewood or baskets, flocks of fat-tailed sheep and goats behind a shepherd, and tied animals along the street. They are sculpted and coloured in `studio/build_beasts.py` without downloads. Like the people they are invented.
- Raouf: Six more people walk in the city: two men, two women, a girl and a small child. That makes fourteen bodies instead of eight.
- Raouf: Children look like children. `studio/people_lib.py` only knew young and old adults, so the boy was a small man. It now uses the child shapes of the same free body data.
- Raouf: Dusk has an afterglow and a darker sky, and the hearths of the camp burn after sunset, with fourteen more fires in the open between the tents. The camp and its fires are inferred. `studio/tools/render_all.sh` takes `TIMES="dusk night"` and renders both from one scene.
- Raouf: The trodden path before the gate of the court no longer stops in a straight line. It runs on into the road through the camp.

## 2026-12-30

- Raouf: Built the Tabernacle and Solomon's Temple from the text, in cubits, with 50 items that cite their verses.
- Raouf: Added tests that measure the finished geometry, and a separate check in Blender.
- Raouf: Fixed what those checks found. The Ark's poles ran into the veil pillars, the Temple doors had no open flowers (1 Kings 6:32), and the wheeled stands had no palm trees (1 Kings 7:36).
- Raouf: Added search by item or verse, a guided walk, evidence marks, an MCP server and WebMCP tools.
- Raouf: Replaced the first flat look with scanned materials, woven cloth, sculpted parts, photographed skies and path-traced viewpoints.
- Raouf: Added a game with nine people, set on the day the Tabernacle went up and in the days before the Temple's dedication.
- Raouf: Reviewed how people use AI for realistic terrain and assets in 2026 (`docs/RESEARCH.md`), and added a check for wrong sizes and floating parts, `studio/check_assets.py`.
- Raouf: Renders can now use a graphics card, with `studio/speed_test.py` to measure a computer first.
- Raouf: Rebuilt the bronze Sea, stands, pillars, wall carvings, stonework, landscapes, skies, furniture and altars, with browser copies. Fixed the Ark's poles, which were too long, and the pillar tops, which were not five cubits high.
- Raouf: Added first versions of the woven veils, tent coverings, court hangings, camp and Ark cherubim.
- Raouf: Renders now go first, one at a time, and jobs wait for free memory.
- Raouf: Added `docs/HANDOVER.md`, `scripts/setup.sh`, `studio/pack.py` and a note for each part in `studio/notes`, so the project can move between computers.
- Raouf: Added `CLAUDE.md`, so Claude Code knows how to start and carry on after the move to a Mac.
