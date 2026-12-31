# The living city: Jerusalem at the feast

A street with houses, stalls and a walking crowd, south of the Temple court. It exists only in the browser model, in Walk mode: the rendered viewpoints are still pictures.

## What the text gives, and what it does not

- Given: "All the men of Israel assembled themselves to King Solomon at the feast in the month Ethanim, which is the seventh month" (1 Kings 8:2). The arrival page quotes it from `data/scripture.json`.
- Not given: any plan of the city, any house, any person in this crowd, the year in our calendar. All of it is a reconstruction, and the page says so. "About 950 BC" is the usual dating of Solomon, not a statement of the text.
- The crowd keeps to the streets and the outer edge of the court. `tests/city.test.js` checks that no path comes near the altar.

## Pieces

| File | Does |
|---|---|
| `studio/build_city.py` | `build [plan <picture>]`, 17 seconds. Streets, 160 footprints, stalls, lamps, leaf booths on roofs, heights to walk on. Writes `public/assets/city`. |
| `studio/crowd_walk.py` | How a body walks (planted feet, leg solved from the foot) and how it stands and talks. |
| `studio/build_crowd.py` | `<id> sim`, `<id> look <folder>`, `<id> web`. Fourteen figures: twelve walk, two stand. Clothes are simulated, then stored as 24 frames in three levels of detail. Writes `public/assets/crowd`. |
| `studio/build_beasts.py` | `<id> look <folder>`, `<id> web` for donkey, sheep and goat. Sculpted from distance fields, coloured, given bones, then stored like a person: walking (`<id>.bin`) and standing (`<id>_rest.bin`), with one picture of the hide for both. No downloads. |
| `src/app/city.js` | Loads the city, tells height, walls and lamps. |
| `src/app/crowd.js` | Draws the crowd, dyes the clothes, steers people round each other and round the visitor. |
| `src/app/arrive.js` | The years running back, the street bar (time of day, sound, way back). |

Address of the street: `#temple/city`.

## Things worth knowing

- **A walk is a picture.** Every point of every frame is stored in a texture and read in the vertex shader, so one draw call moves a whole group. The phase follows the ground covered, so feet do not slide.
- **Cloth order is fixed twice.** `tuck()` in `build_crowd.py` keeps skin under cloth and sashes on top in every stored frame. The shader then lifts each layer by a few millimetres.
- **Animals follow a trail.** A leader notes where it has walked, and a donkey or sheep takes the place where the leader was some cubits ago (`follow()` in `crowd.js`). So nothing cuts a corner through a house. Leaders keep to the main street and turn back before the court.
- **Standing animals** have fixed places in `city.json` (`tethers`). `python studio/build_city.py tethers` makes them again without touching the streets.
- **The hide picture** is made of flat views from five sides, body and head apart. Only the outermost points count, or a hoof shows on the back.
- **Children** use the child shapes of the body data. Below the age .4 `people_lib.py` blends from young adult to child to baby. Before that every child was a small adult.
- **Jars and baskets** sit on the highest point of the head, read from the stored walk frame by frame (`burdens()` in `crowd.js`). Two more draw calls carry them all.
- **Reveals of doors and windows** must be wound to face outwards, or the houses are see-through.
- **The old ground sinks** under the streets by `cover`, stored with the heights. Without it the hill comes up through the paving in grey patches.
- **Sharpness gives way first.** In the street the picture starts at 1.5 times and drops, down to 1, while frames take longer than 21 ms.

## Measured on the MacBook Air M2 (Chromium without a window)

Street at 1440 x 900, double density screen, drawn at 1.3 to 1.5 times. Two runs, 3.5 seconds for each line.

| Light | 79 people | 109 | 159 | 209 |
|---|---|---|---|---|
| Day | 61 | 61 | 61 | 54 to 61 |
| Dusk | | | | 55 |
| Night | 42 to 51 | 50 | 44 | 44 to 61 |

The number of people made no clear difference, and neither did the light: whatever was measured first was fastest. A night frame takes about 2 ms longer to draw than one by day (11.5 against 9.4).

The table is from before the animals. Measured again on 2027-01-01 with everything in the street (219 people and 47 animals), same screen, the two busiest places, each light three times in changing order: 60 frames a second every time, the slowest twentieth of the frames at most 19 ms, and the sharpness stayed at 1.5. More memory was free than for the table, which may be why it is faster.

Phones load about 120 people instead of 219, fewer animals, and leave out three of the figures (`extra` in `index.json`). That number has not been tried on a real phone.

## Not done

- Everybody in the crowd has one of fourteen bodies. Faces repeat from close by, and the picture is stretched behind the ears.
- From very close, a robe can come through the head cloth of a woman who walks.
- Animals make no sound and never stop to eat while they are led.
- Safari, Firefox and a real phone.
- The desert camp round the Tabernacle has no crowd.
