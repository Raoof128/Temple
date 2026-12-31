# The living camp: Israel in the wilderness of Sinai

The tents round the Tabernacle with a walking crowd, flocks, hearths and standards. It exists in the browser model, in Walk mode, at `#tabernacle/camp`. The rendered viewpoints show the same tents without people.

## What the text gives, and what it does not

- Given: which tribe camped on which side, by its standard, at some distance from the tent of meeting (Numbers 2). The arrival page quotes Numbers 2:34 from `data/scripture.json`.
- Given: the cloud by day and the fire by night over the tent (Exodus 40:38). The fire lights the camp at night here.
- Not given: the number of tents, the ways between them, the hearths, the look of the standards, the year in our calendar. The people and animals are invented, and the page says "Reconstruction".
- The crowd stays outside the court. `tests/camp.test.js` checks it.

## Pieces

| File | Does |
|---|---|
| `studio/build_camp_web.py` | 14 seconds. Reads the tents and goods of `work/assets/camp.blend`, thins them to three levels of detail, finds ways between them and places people and animals. Writes `public/assets/camp`. `plan <picture>` draws a map only. |
| `src/app/camp.js` | Tents, trodden ways, hearths with flame and smoke, standards in the wind, the light of the pillar. Answers the same questions as `city.js`: height, walls, ways. |
| `src/app/crowd.js` | One crowd for city and camp. Figures and pictures are loaded once and shared. |
| `src/app/arrive.js` | The table `PLACES` holds what differs between the two journeys. |

## Things worth knowing

- **No harvest in the desert.** `dry` in `camp.json` turns fruit baskets into water jars, and donkeys carry wood.
- **A way can have a `share`**: how much of the crowd takes it. The inner way past the Levites is quiet.
- The plain tents and standards of the measured model are hidden while the camp is shown, and all 433 tents stand in the same places.

## Measured on the MacBook Air M2 (Chromium without a window)

1440 x 900, double density, 226 people and 77 animals: 60 frames a second by day and by night, the slowest twentieth of the frames at most 17.6 ms. Nobody walked through a tent and nobody got stuck.

## Not done

- Dusk was looked at but its frame rate was not measured.
- Away from the fires the night is dark.
- Safari, Firefox, a real phone, and the sound by ear.
