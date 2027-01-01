# Temple

A searchable 3D world of the Tabernacle and Solomon's Temple, cited to scripture, with a small game. The aim is a hyper realistic look and people who are fun to meet. It is not there yet.

The rules for every change are in @AGENT.md. Follow them.

## First time on this computer

The project was built on a cloud Linux machine and now continues on a MacBook Air M2. The explorer, the game and the studio have all run on it since.

1. Read `docs/HANDOVER.md`. It says what is finished, what is not, and what to do next, in order.
2. Look at what is installed before you install anything: `sw_vers`, `sysctl -n hw.memsize`, `df -h .`, `node -v`, `python3.13 --version`, `xcode-select -p`. Say what is missing and ask before you install it.
3. Start the explorer and the game:

   ```bash
   scripts/setup.sh
   npm test
   npm run dev
   ```

   Give the user the address that `npm run dev` prints. Leave it running in the background.
4. Ask the user to play both chapters by hand. Nobody has yet. Check Safari too.

## The 3D studio

Only set this up when the user wants to render or change sculpted parts. It needs Python 3.13, a C compiler (`xcode-select --install`) and at least 10 GB of free disk.

```bash
git sparse-checkout disable      # only if studio/pack is missing (light copy)
scripts/setup.sh studio
source .venv/bin/activate
TEMPLE_GPU=METAL python studio/speed_test.py
```

- Use `TEMPLE_GPU=METAL` in front of every render command. Without it, Blender uses the processor.
- The speed test takes about four minutes and reports the speed after the Mac has warmed up. This Mac has no fan, so trust the last figure, not the first.
- **Watch the memory.** The guard in `studio/core.py` that waits for free memory works on Linux only. On the Mac, start heavy jobs through `studio/tools/guard.py`, run one Blender job at a time and quit other large apps (closing the window is not enough). A Temple view was stopped at 5 GB on the old machine. With 8 GB of memory, start with single parts, not whole scenes.
- Start small: 800 pixels, 16 samples, one view. Look at the picture before you render anything larger.
- Tell the user before a job that will run longer than about ten minutes, and keep the Mac plugged in.

## Every session

1. `git status`, then `git pull`. Work on the branch `claude/fervent-hopper-fcz337` unless the user names another.
2. Read the note for the part you will touch, in `studio/notes/`, and the newest entry in `CHANGELOG.md`.
3. After a change: `npm test`. After a sculpted part: `python studio/check_assets.py <name>`, then `python3 studio/index_assets.py`.
4. Look at the result yourself, in a render or a screenshot, before you say that it works. Say plainly what you did not check.
5. Add an entry to `CHANGELOG.md` and `AGENT.md`, as `AGENT.md` describes.
6. If files in `studio/work` changed and should be kept, run `python3 studio/pack.py pack` before the commit. Git ignores `studio/work` itself. Each new version of a large file stays in the history for good, so pack finished parts, not every try.
7. Commit, push, merge or open a pull request only when the user asks.

## What to do next

The full list is in `docs/HANDOVER.md`. In short: render the Holy of Holies (`s-debir`) at 8192 pixels, then the dusk and night views that lack the city, and play both chapters by hand.
