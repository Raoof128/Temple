# The game

Notes for whoever picks this up next. Written 30 December 2026.

You are the newest apprentice. Chapter 1, "The first day", is the day the Tabernacle was set up (Exodus 40:17). Chapter 2, "Before the feast", is the last days before the Temple was dedicated (2 Chronicles 5). People have small jobs for you. You enter with "Play" in the top bar or from the first welcome panel, and "Leave" puts you back in the explorer.

## What can be played

Everything in the story is in place from start to finish: 13 jobs and two quiet endings.

| Chapter 1 | With | Kind |
| --- | --- | --- |
| What goes up first | Porter of Merari | put eight sticks in order |
| Four wagons, eight oxen | Porter of Merari | load wagons to a weight limit |
| Ithamar's tally | Ithamar | choose three numbers that add up |
| By eye | Woman of the mirrors | guess sizes in cubits |
| Four layers | Oholiab | find each covering |
| The missing hook | Ithamar | ask three people, then answer |
| The holy place | Bezalel | turn the lamps, lay the loaves |

| Chapter 2 | With | Kind |
| --- | --- | --- |
| Twelve oxen | Huram of Tyre | place twelve oxen, facing out |
| Whose right hand | Huram of Tyre | find his bronze |
| Opinions about wicks | Keeper of the lamps | order seven wicks by four rules |
| Short answers | Solomon | match real proverbs to troubles |
| Something dull | Priest with a trumpet | guess heights in cubits |
| As one | Priest with a trumpet | nod at the right moment, with or without a clock |

Around the jobs: three hints each, then "Show me the next step"; every job can be skipped; a list of work that jumps to any job; a list of verses found; joke titles in place of a score; progress saved in the browser; sound off until you turn it on.

## What was tested, and how

`node scripts/check_game.mjs` plays both chapters from the first line to the last, at 1440x900 and 390x844, in Chromium. That run has no 3D view, and it solves the jobs with the hints and "Show me the next step". It also checks saving, keyboard focus, page overflow and overlapping panels, dragging sticks and crates, the trumpet job without a clock, and the main keys.

In the 3D view (software rendering, with stand-in figures):

- Every job was opened at 1440 and at 390 wide and looked at once, without textures. "Twelve oxen" was checked separately, with textures, at 1440 only.
- With textures at 1440: three conversations, the wagons, the first cubit guess, the oxen, the lamps job, the view of the Ark, and the first ending with its cloud.
- Clicking the scene to move a conversation on, clicking a covering in the picture, the reader, the work list and the verse list were tried at 1440.

`npm test` includes `tests/game.test.js`: references exist, quotations match the scripture file exactly, all nine people are used, no job can get stuck, both chapters can be finished by help or by skipping, and nobody speaks in the endings.

## Not played or not tested

- Nobody has played a whole chapter in the 3D view, or solved every job by hand. A person should do both before it is shown to anyone.
- The second ending (the cloud in the Temple) has not been seen in the 3D view, only without it.
- The later cubit guesses in both chapters. The one-cubit rod was seen only for the first guess in each.
- Finding Huram's pillar, cart and pots by clicking them in the picture. The list works.
- The trumpet job with the clock was started, and the mark moves. It has not been played to the end.
- Sound was switched on with no errors, but nobody has heard it.
- Phones and tablets: only Chromium set to those sizes. Safari, Firefox, screen readers and real touch are untested.
- Photoreal mode with people in it. No such renders exist yet.
- After the last changes, the phone framing that moves back when the panel is tall has not been looked at in 3D.

## How the files fit together

All in `src/game/` unless another folder is given.

- `cast.json`: the nine people, where they stand, whether they are invented, and the verse behind each. `src/model/people.js` builds the stand-in figures from it.
- `story-tabernacle.js`, `story-temple.js`: every line, choice, hint and note, and what each job contains. To change words, change only these.
- `jobs.js`: the rules for each kind of job. No screen code.
- `engine.js`: where the player is, what comes next, hints, skipping, titles, saving. No screen code.
- `index.js`: joins the chapters to the measurements in the registry, so a job never carries its own copy of a size.
- `ui-game.js`: the panel, the camera, the top bar, and the person panel used in the explorer.
- `ui-jobs.js`: how each kind of job looks, and dragging.
- `sound.js`: all sounds, made in the browser. No audio files.
- `game.css`: all styles for the game.

The explorer meets the game in `src/app/main.js` (`app.game`, `app.play`) and `src/app/ui.js`. The camera, people, poses and cloud come from `src/app/world.js`.

A story is a list of steps. `{ by, say }` is an invented line. `{ quote }` is scripture and is filled in from the scripture file. `{ you: [...] }` is a choice. `{ go }` moves the camera. `{ cloud }` and `{ hush }` are for the endings.

Rules the writing keeps to: scripture is quoted exactly and shown apart; everything else is invented and the game says so; no jokes about God, worship or holiness; Solomon answers in real proverbs and very short plain lines; no job and no person in the Most Holy Place.

## Known faults

- If `public/photo/poses.json` does not list a person for a viewpoint, the game shows that person in the 3D model instead. All nine are listed since 2026-12-31.
- On a phone held sideways, the larger jobs need scrolling.
- Loaves and oxen are placed with buttons only. Sticks, crates and wicks can also be dragged, with a mouse or pen but not by touch.

## Next steps

1. Play both chapters through in the 3D view on a computer with a graphics card, and fix what feels slow or unclear.
2. Run `node scripts/check_game.mjs --3d`. It opens every job at both sizes and saves pictures. Last run on 2026-12-31 on a MacBook Air M2, with the new viewpoints: everything passed.
3. Read the script aloud: `node scripts/game_script.mjs` writes every line to `game-script.txt`.
4. Try Safari, Firefox, a real phone, and VoiceOver.
5. After rendering a person again, check that no panel covers the face. Tall panels used to push heads out of the picture on phones; `focusPerson` in `src/app/world.js` now makes room. Looked at for every job at desktop and phone size on 2026-12-31.

The browser checks need a build first (`npm run build`) and Playwright, which is not in `package.json`: `npm install --no-save playwright && npx playwright install chromium`.
