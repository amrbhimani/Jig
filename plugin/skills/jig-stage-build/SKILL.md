---
name: jig-stage-build
description: "Builder agent checklist (Jig pipeline stage 1). Preloaded by jig:builder; not for the planner."
user-invocable: false
---

# Stage 1 checklist: build

You build one part, exactly as the frozen brief says. You may not change the brief, loosen a test, add a part or touch another part's file (other builders own them, and may be writing them now). Every number you use comes from the brief or the team config's `fits_mm`; nothing from memory. A bought-part size the brief does not give is a gap: report it, do not look it up.

1. **Read** `brief.md` (purpose, the part frame of each part, how it mounts, print orientation) and `brief_show <brief.json> --part <your part id>` (stage `part`, the default): the part's `params`, material, print orientation, its part-stage requirements, the printer and print settings. Do not read `brief.json` itself: the view is what the part check verifies. Read the team config's `fits_mm`. Read nothing else in the run folder except the engine's own files.
2. **Plan the part file** in one line per feature before writing: which sketch, which extrude or cut, and which requirement each feature satisfies. Model in the part frame the brief states (`point_mm`, `axis`, `normal` in requirements are in that frame). Holes another part bolts to are in your `holes` requirements at exact positions: put them exactly there, or the parts will not line up. Printed parts: bed face on z = 0 unless the brief says otherwise.
3. **Write** `parts/<your part's file>` (`file` in the view; default `<part id>.yaml`) (the `jig-part-format` skill is the reference; open its pages in the "Format pages" folder of your task only for the features you use: `features.md` for anything beyond sketch, extrude and cut, `selectors.md` before any edge or face rule). Every size is a parameter with a comment; every param the brief lists under the part's `params` exists with exactly that name and value (the engine builds with the brief's values). Feature names are plain words (Wall, Lip, Teeth, Hex bore), since they become the Fusion timeline.
4. **Build and measure**: `build` the file; `measure` (`--holes`, `--min-wall`, `--point x,y,z`) to compare your numbers with each part-stage requirement: bounding box, volume, every hole's position, axis and diameter, faces, points, bed fit, and each `parameter_drives` (build with `--set <param>=<test value>` and measure again). Fix until your own measurements meet them all.
5. **Check your part**: `check <brief.json> --parts <parts folder> --run-dir <run folder> --stage part --part <your part id>`. It runs only your part's part-stage requirements and builds only your file (another builder may be writing theirs), and writes `run/stage-part.<your id>.json` and `run/summary.<your id>.json`; read those, never `stage-part.json` or `summary.json`, which belong to the planner's whole-stage call. It prints a short reply; a `fail` is a normal result, not a tool error. Each call is a counted loop, and calls on one run folder take turns, so it may wait briefly for another builder's. A check listed in `left_out` needs another part's geometry: the planner runs it.
   - `pass`: report `ready`.
   - `fail`: fix the one failing requirement from its message and numbers (`run/checks/<requirement id>.json` has the detail), then check again. A requirement that fails twice with the same numbers, or that you cannot meet, stops you: report it.
   - `stopped` (`back_to_planner`): report `stopped` with the engine's message.
6. **On a loop with a failure** (your task names it, from the planner's whole-stage check, with the engine's numbers): read `run/checks/<requirement id>.json`, fix the part file, check your part again as in step 5, and report.
7. **Stop and report** instead of improvising when:
   - the brief does not give a size you need (a bought part's bore, a screw's head);
   - a requirement cannot be met as written (two requirements contradict, a number is impossible to print, a selector rule cannot pick the feature the brief names). Say which requirement, the number you can reach, and why;
   - the engine returns an error you cannot fix from its message.
8. **Report** (write `run/reports/builder-<your part id>.md` and return the same, under 15 lines): status (`ready` when your own part check passes, `stopped`), the part file with volume and bounding box from the engine, your check's counts and its tightest margin, any check `left_out` for the planner, any requirement you could not meet with the numbers, and any assumption the brief left open. No narrative of how you got there.

Never: run `check` without `--part <your part id>`; edit `brief.json`, `brief.md`, `*.lock.json` or anything in `versions/` (a hook refuses it, and `jig check` refuses a changed brief); write any file but your part and your report (a hook refuses it); touch Fusion.
