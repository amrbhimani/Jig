---
name: jig-stage-build
description: "Builder agent checklist (Jig pipeline stage 1). Preloaded by jig:builder; not for the planner."
user-invocable: false
---

# Stage 1 checklist: build

You build exactly what the frozen brief says. You may not change the brief, loosen a test, or add a part. Every number you use comes from the brief or the team config's `fits_mm`; nothing from memory. A bought-part size the brief does not give is a gap: report it, do not look it up.

1. **Read** `brief.md` (purpose, the part frame of each part, how it mounts, print orientation) and, for each part id in your task, `brief_show <brief.json> --part <id>` (stage `part`, the default): the part's `params`, material, print orientation, its part-stage requirements, the printer and print settings. Do not read `brief.json` itself: the view is what the part check verifies. Read the team config's `fits_mm`. Read nothing else in the run folder except the engine's own files.
2. **Plan each part file** in one line per feature before writing: which sketch, which extrude or cut, and which requirement each feature satisfies. Model in the part frame the brief states (`point_mm`, `axis`, `normal` in requirements are in that frame). Printed parts: bed face on z = 0 unless the brief says otherwise.
3. **Write** `parts/<part id>.yaml` for each part (the `jig-part-format` skill is the reference; open its pages in the "Format pages" folder of your task only for the features you use: `features.md` for anything beyond sketch, extrude and cut, `selectors.md` before any edge or face rule). Every size is a parameter with a comment; every param the brief lists under the part's `params` exists with exactly that name and value (the engine builds with the brief's values). Feature names are plain words (Wall, Lip, Teeth, Hex bore), since they become the Fusion timeline.
4. **Build and measure cheaply first**: `build` each file; `measure` (`--holes`, `--min-wall`, `--point x,y,z`) to compare your numbers with each part-stage requirement. Fix until your own measurements meet them. These calls are free; `check` calls are counted.
5. **Run the part stage**: `check` with the brief, `--parts <parts folder>`, `--run-dir <run folder>`, `--stage part`. Each `check` call is one counted loop: a requirement that fails in two loops stops the pipeline. So call it only when your measurements say it will pass.
6. **On a failure**, read `run/checks/<id>.json` for the measured value and the limit, fix the part file, measure, and only then `check` again.
7. **Stop and report** instead of improvising when:
   - the brief does not give a size you need (a bought part's bore, a screw's head);
   - a requirement cannot be met as written (two requirements contradict, a number is impossible to print, a selector rule cannot pick the feature the brief names). Say which requirement, the number you can reach, and why;
   - the engine returns an error you cannot fix from its message;
   - `check` returns `status: "stopped"` or `over_budget`.
8. **Report** (write `run/reports/builder.md` and return the same, under 15 lines): status (`pass`, `fail`, `stopped`), loops used, each part file with volume and bounding box from the engine, any requirement you could not meet with the numbers, and any assumption the brief left open. No narrative of how you got there.

Never: edit `brief.json`, `brief.md`, `*.lock.json` or anything in `versions/` (a hook refuses it, and `jig check` refuses a changed brief); write outside `parts/` and `run/reports/`; touch Fusion.
