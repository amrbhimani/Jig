# Dry walk of the five commands, without Fusion (2026-12-17)

Engine 0be10f7, the synthetic test robot (`setup.sh`), the finger rotor brief (run 2e, version 4). Each command's steps were followed with the engine CLI standing in for its MCP tools. Where a step needs Fusion, the walk went as far as writing the script, running the plugin's hook on it, and scoring recorded Fusion outputs (`engine/tests/fusion/recorded`).

## What ran

| Command | Step | Result |
|---|---|---|
| `/jig:import-robot` | candidates script | written; read-only; the hook lets it through |
| | import script (read pass), re-import with `--previous`, hidden pass | written; read passes go through the hook, the hidden pass asks |
| | prepare a recorded Fusion scan (revision 2) | converted: 43 components, 100 occurrences, 22 joints |
| | verify it | `ok: false`, 0 checked: the recording has no STEP files, so every part is "file missing" (expected offline) |
| | `fusion_import_changes` on the recorded scans of versions 2 and 3 | the flywheel change, two document versions, 1 STEP fetched and 33 reused |
| `/jig:audit` | whole robot with pictures | 77 s: 4 blockers, 6 warnings, 2 notes, 3 unknowns, one picture per finding |
| | `--since` the same snapshot | 1.7 s, same counts |
| `/jig:new-part` (engine steps) | `brief_validate`, `brief_show`, `check` part, fit, physics | part 10/10 and fit 10/10 pass; physics 3 unknown (below) |
| `/jig:show` | `check --stage all --pictures`, `view`, `plate` | drawing, in-place and sheet pictures (looked at: correct); viewer 36 KB; plate 3MF |
| `/jig:send-to-fusion` | `fusion_script` for the finger rotor | written into the team's `parts` work subfolder; decided by `jig-team.json` |
| | `fusion_place_script` | written with `place.expect.json`; 1 motion test, 3 clashes from the whips the brief keeps |
| | `fusion_compare` against all 8 recorded Fusion outputs | every one matched the native build, feature by feature |

## Faults found in the plugin, fixed

1. **The Fusion hook refused every script `jig fusion-script` writes** ("renames a file in the hub"): its rename rule matched the comparison `d.dataFile.name == ...`. Now only an assignment matches; a test covers it. Without this fix, `/jig:send-to-fusion` could not have run at all.
2. `/jig:send-to-fusion`:
   - wrote the script into `run/fusion/` without making the folder, which the engine refuses with `output_folder_missing`;
   - named the document from the brief, but `fusion_place_script` expects the engine's own name, so placement would have looked for a document that does not exist;
   - described placement by hand ("a rigid joint") when the engine has `fusion_place_script`, `fusion_place_compare` and `fusion_place_verify`;
   - had no rule for a run whose status is `review`.
3. `/jig:import-robot`:
   - offered the exact hidden pass on the team's own document, which the engine now allows only in a sandbox or on the robot copy. Hidden parts now come in as meshes in the read pass by default.
   - imported into the engine's default folder without saying that `jig.snapshot` still names the old one;
   - trusted `snapshot_info`'s `stage: ready`, which shows even when no geometry came across;
   - still called the candidate and import tools "newer, not rehearsed".
4. `jig-show` named picture files that do not exist (`pictures/in-place.png`, `pictures/parts/...`). The files are now taken from `presentation.json`. The phone-sized sheet is now mentioned.
5. The pipeline, physics-stage and brief skills did not know the engine's new rule that a `load_calc` with sizes typed into the brief is `unknown` (to the reviewer). They now say:
   - to use `measure` or the load kinds that measure the part;
   - how the physics checker reports `unmeasured_sizes`;
   - that a `review` run is not passed.
6. The audit skill gave about 40 s for the test robot (77 s measured), and `/jig:audit` did not use `--since` after a re-import.

## Engine faults, reported to the director (engine not edited)

- **A fin's bending check can never pass.** `load_calc` sizes typed into the brief make the result `unknown`. `Measure` covers only `hex_engagement`, `hole_depth` and `hole_diameter`, so `fin_bending` (length, thickness, width) has no way to be measured: every finned part goes to the reviewer. `docs/brief-format.md` does not describe `measure` or `sizes_from_brief_ok`. Reproduce: the run-2e brief (version 4) with its part, `jig check BRIEF --parts PARTS --stage physics`: R20 and R21 `unknown`, "sizes typed into the brief".
- **`snapshot_prepare` and `snapshot_info` call a snapshot with no geometry ready.** Copy `engine/tests/fusion/recorded/testrobot-import/scan-v2.json` to `X/fusion/scan.json`, run `jig snapshot prepare X`: `ok: true`, 0 meshes; `jig snapshot info X`: `stage: ready`; only `jig snapshot verify X` says `ok: false`.
- **Two names for one exported document.** `fusion-script --doc-name` sets any name, but `fusion-place-script` defaults to `Jig - <part name> - <id>` unless given `--doc`. Even without it the two disagree in a sandbox: `fusion-script` named the finger rotor's document `...d1e04af5` (sandbox target) while `fusion-place-script` expected `...bb435941`. The plugin now leaves `--doc-name` out and passes the export's name to placement with `--doc`. The engine could record the name it used (for example in the script's output) and let placement read it.

## What still needs a person

- Opening the chosen robot document in Fusion, and closing it without saving after a hidden pass.
- Approving each Fusion write (the hook asks).
- Making the robot copy on a team machine (Jig makes one only in a sandbox).
- Pointing `jig.snapshot` at a new import (the command asks).
- Deciding on a `review` result: the reviewer's judgement goes to the user.
