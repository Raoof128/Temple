# The city in the rendered views from above

`s-air` and `s-open` look over the wall of the court. They show the same streets and houses as the page (`city.md`), with people and animals standing where they would walk. All of it is a reconstruction: the text gives no plan of the city.

| Step | Command |
|---|---|
| Build the part | `python studio/build_city_asset.py`, a few seconds. Writes `work/assets/city.blend`, 14 MB |
| Render | `GB=7.9 WIDTHS="8192 4096" SPP=32 TIMES="day dusk night" POSES=none studio/tools/render_all.sh <folder> temple:s-air` |

## Things worth knowing

- Houses come from `build_city.py`, people and animals from the light copies in `public/assets/crowd`, dyes from the lists in `src/app/crowd.js`. So page and pictures show the same city, but not the same person in the same spot.
- `render_world.py` loads the city for the views in `STREET`: the two from above (`CITY`) and the four in the Temple's court, where it shows through the open gate and over the south wall. It costs those views no extra memory worth naming. The street also dims the light on the gate, so a patch of the gate alone leaves a faint edge on the door: render the whole view. After the thinning it calls `settle()`: the hill sinks under the streets, and trees and stones there go. Before the thinning it has no effect, because `slim_asset.py` finds its stored copies by name, number of points and outer size only, and brings the untouched hill back.
- The street runs in under the gate to the paving at 104 cubits. It once stopped at 106, and the thinned hill, whose triangles are larger, was pulled down with the street: a black gap showed in the gateway. Check the ground with rays in the thinned scene, not in the full part.
- One small flaw needs no full render: `render_world.py ... --raw --box name:left,top,right,bottom` renders that part only, and `develop.py` and `develop.py --patch <view>-name~box` clean it and lay it over the finished picture. The gate took half a minute for each time of day.
- `evening()` lights the street lamps and about half of the windows at dusk and at night.
- People stand on some roofs, only where the floor is free for an arm's length all round.
- `GROUND` was measured: it takes the red out of the street picture so that it meets the hill in the same colour.
- A person is about 50 pixels tall from there at 8192 pixels, so light figures are enough.

## Pictures at 8192 x 4096

- A strip takes two to two and a half minutes on the M2 and 6.7 GB. There are six for each picture.
- `develop.py` cleans every strip in a process of its own. In one process it went past 7 GB. If joining fails, the finished strips are kept.
- `publish_panos.py` writes three sizes: `-large` (8192), the usual one (4096) and `-small` (1536). `large.json` lists the large ones. Phones and small computers stay with 4096.

## Rooms with an open door

The porch, the great hall, the lampstands and the inner doors look out through open doors. Until 2027-01-01 every `inside` view left out all that stands outdoors, so the porch looked over a court without the altar and the Sea. Room and outlook together pass 8 GB. So the room is rendered as usual, and then `studio/tools/outlook.sh` renders the opening alone with `--outlook` and lays it over. Inside a gold room, put the edges of a box just inside the far end of the opening, not on the stone beside it: the outlook has no gold room, whose light is missing on that stone (up to 61 of 255 too dark in the great hall, 2027-01-01). For the porch a door post is fine. Keep the top in the sky and the bottom on the paving. The doors lie behind the viewer, across the join of the picture: give the box a left side below 0 and it is rendered in one piece.
