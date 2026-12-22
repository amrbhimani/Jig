---
name: jig-show
description: "How the Jig planner shows a checked result and handles edits: a short summary with the key numbers (tests passed, tightest clearance, lowest margin, mass, print plates and time), the three pictures (parts alone with labelled features, parts in place among neighbours, close-up of the tightest clearance or highest stress), what changed since the plan, and edits as changes to the brief, checked with numbers before agreeing, rerunning only what they reach, with before and after pictures. Use it after the pipeline passes, when the user asks to see the part, and whenever they ask to change a built part ('make the fins longer', 'move H3'); /jig:show loads it."
---

# Showing results and handling edits (spec 6.5)

## The summary

Lead with the answer, then the numbers that let the user say yes, change it, or stop. From the run folder (`run/summary.json`, `run/presentation.json`, `run/stage-*.json`), never from an agent's words:

```
Built and checked: <n> parts, <p>/<p> part tests, <f>/<f> fit tests, <k>/<k> physics checks.
Tightest moving clearance: <x> mm, <part> to <neighbour> at <pose> (floor <floor> mm).
Lowest margin: <check>: factor <sf> against <required> (<governing>).
Mass: <g> g. Print: <plates> plates, about <time> (<source of the estimate>).
Changed since the plan you approved: <list, or "nothing">.
Risks you accepted: <list with numbers, or "none">.
Not confirmed on the real robot: <dimensions from brief.md to measure before printing, or "none">.
```

Say which checks were reused and which reran, after an edit. Report unknowns as unknowns, and a stage with status `not_run` as "not run" with its `reason`, never left out. Print time: say whether it is a slicer estimate or a rough guess from volume.

## The three pictures

From `check --stage all --pictures`. Take the files from `run/presentation.json` `pictures` (each has `kind`, `files` and `what`), never from a remembered file name:

1. **The parts alone, features labelled** (`kind: part`, `<part>_drawing.png`; holes numbered H1, H2... as in the checks, so "make H3 bigger" means one hole).
2. **In place in the robot**, neighbours shown (`kind: in_place`).
3. **The close-up** of the tightest clearance or the highest-stress spot, whichever matters more, when the set has one. When nothing comes within the clearance search (5 mm), the close-up shows the nearest clearance anyway, and its note names the nearest part that moves against the new one, the distance and the pose (a part fixed to the same body may be nearer: the fit report gives it): say "nothing that moves against it within 5 mm; the nearest such part is <part> at <distance> mm", not "at least 5 mm".

The set also has a `sheet` (`kind: sheet`): every new part's drawing, then the parts in place, then the close-up, on one image small enough for a phone. Send it first when the user follows remotely.

If the close-up is missing because the brief checks moving parts with `keep_out` boxes only (they report overlap, not distance), say so: there is no measured tightest clearance, and any clearance you quote is a calculation. The in-place picture draws the robot as it is in the snapshot: when the new part replaces an occurrence, say which neighbours it does not show (in a rehearsal it left out the whips that clashed).

More pictures and files: `render --snapshot <dir> --near X,Y,Z,R --pose J=V` draws any spot of the robot the set did not cover, such as a calculated clearance; `view <part or snapshot> -o viewer.html` writes a read-only 3D viewer the user can turn in a browser (send the file); `plate <parts> --bed-mm 256 256 256` writes the print plate as one 3MF.

### Sending them (spec 6.5: they reach the user's phone when they follow remotely)

Look at each picture before you send it, and say in one line what it shows. If a picture is missing, say so; never describe a picture you did not look at.

- **If the session has a tool that sends files to the user** (in the Claude desktop app it is `SendUserFile`; in general, any tool whose description says it sends or delivers files to the user), send the pictures with it: one call with all the files of this result, a short caption naming the part and the check run, and the tool's "render" display where it offers one. Send the viewer page and the plate file with the same call when you made them. Then give the same files as absolute paths in your message as well, so the record in the conversation is complete.
- **If it has none**, give each file as an absolute path, one per line, and say once: "These pictures are files on this computer; this session has no way to send them to your phone." Carry on as normal: this is not an error, and nothing is retried.
- **Never** route pictures anywhere else to reach a phone (an upload site, email, a chat app, a public link). The file-sending tool is the only channel, and only to this user.

Send the before and after pictures of an edit the same way.

## Edits

An edit is a change to the brief, never a quiet change to a part file.

1. **Restate it** as a brief change: which part, which param or requirement, from what to what.
2. **Check it with numbers before agreeing.** Find what it reaches: a longer fin changes its clearance, its bending margin, its print fit. Measure or calculate the new value (`snapshot_measure distance` with `--joint` at the tightest pose from `presentation.json`, the audit for a whole motion, `physics_run` for a load). If it breaks a limit in the brief, say so with the number and offer the nearest version that meets it, with its number: "+5 mm leaves 0.8 mm to the deck, under the 3 mm floor; +2 mm leaves 3.1 mm. Do that?"
3. **On the user's yes**: change `brief.json` and `brief.md` (add the change to "Changed from the plan"), `brief_validate`, `brief_diff` (it names the checks the edit reaches), `brief_freeze` with `by: "user"`, and run the pipeline again (`jig-pipeline` skill). Only reached checks rerun.
4. **Show before and after**: the engine keeps the previous build in `run/built/previous/`, and the picture set draws a before/after for parts rebuilt in the last run. Give the changed numbers side by side (old, new, limit).

Never apply an edit the user has not approved, and never apply a different edit than the one approved without asking.
