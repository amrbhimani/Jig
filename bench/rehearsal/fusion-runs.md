# The plugin's Fusion runs in the sandbox (2026-12-17)

These are the first runs of `/jig:import-robot` and `/jig:send-to-fusion` against a live Autodesk Fusion. The steps were written and hook-checked offline beforehand. The director held Fusion for the other sessions and opened the robot document. The sandbox hub was active throughout, and nothing outside the sandbox was touched.

Each script was the exact file the engine generated. It went through the plugin's Fusion hook (`jig_guard.py fusion-pre`), fed the same input as a live call. To avoid retyping files of up to 54 KB into each call, the call sent a short loader that runs that file. The loader refuses to run if the file's sha256 differs from the one checked. A read-only state check ran before and after the steps. It reports the active hub, the open documents, and whether any is modified.

## Run A: /jig:import-robot, read-only

The robot was the sandbox test robot, revision 1: the root document at version 3, linking Turret at version 2.

| Step | Result |
|---|---|
| Hook | `ask` for the import script, as expected: since task 7, reads ask once per document |
| Import (`readOnly: true`) | `remaining 0` in one run. 43 components, 100 occurrences, 22 joints. 34 parts exported, 2 hidden parts as meshes. Scan 0.47 s, 9.6 s in all |
| `snapshot prepare` | 43 components, 34 meshes, 20 links, 6 rigid groups. 34 of the 34 parts with bodies have geometry, so `without_geometry` is 0 |
| `snapshot verify --source both` | `ok: true`: 68 checked, 0 mismatches, none unchecked |
| `snapshot info` | Documents at the same versions as recorded. One joint without limits (Turret). One part at the default material (turret-cover). The 2 hidden parts are `geometry_mesh_only` |
| Changes against the recorded import | No part or occurrence changed. The data files had been renamed "(rev 1)" and re-saved at the same versions. The change report matches documents by name, so it lists both as new and all 43 parts as added and removed under identical ids (engine point below) |
| Audit against the native revision 1 truth | 1,048 s with pictures (the native run took 41 s without). **Found 12 of 13 faults, 11 with matching numbers.** The stale-note fault was missed: the team notes file is in the native snapshot only, and a Fusion import has no notes. The starting-size numbers disagree, and 4 extra size blockers appear, because the import counts the four field tiles as robot. Starting size is 1219.2 mm along x and y, and the height of 473.9 mm includes a tile's 15.9 mm, where native gives 458.0 mm. Extra unknowns: the 2 mesh-only parts, and no starting pose named |
| Re-import with `--previous` | One run: 0 exported, 34 reused, 0.52 s in Fusion |
| Close | Closed unmodified. The latest versions were unchanged: no new version of either document |

The optional exact hidden pass was not run.

## Run B: /jig:send-to-fusion, stopped at the part compare

The part was the finger rotor from the run-2e brief, version 5.

| Step | Result |
|---|---|
| `check --stage all` | Part 10/10 and fit 10/10 pass. Physics is `review`: R22 passes at a factor of 4.89 on measured sizes. R20 and R21 are borderline on deflection (factors 107.6 and 35.9 against 2). The director accepted those two for the rehearsal |
| `fusion-script` | Document "Jig - Finger rotor A - d1e04af5", folder `parts`, target sandbox, 8 features. Hook: `ask` |
| Export (approved write) | `JIG_SELF_CHECK ok`. Saved in sandbox `parts` and closed. 5.0 s in all, 1.6 s of it the save |
| `fusion-compare` | **`ok: false`, first divergence "Hex bore"** |

Every feature up to the hex bore matched the native build exactly: 20,856 mm³ and 14 faces after Finger 2. The bore cut then removed 2,070.8 mm³, half the native 4,141.7 mm³ (72 mm through a 57.5 mm² hexagon), and gave 21 faces where the native build has 20. The bounding box did not change. The cut's plan holds the full hexagon, centred on the shaft axis, so in Fusion the hexagon must have been sketched half outside the hub. The self-check noted that one hexagon vertex was aligned to another point instead of dimensioned.

`/jig:send-to-fusion` stops on a failed compare, and so did this run. The robot was not copied and nothing was placed. The only write is the part document in sandbox `parts`.

## For the engine

- **E5, hex bore half cut in Fusion.** A `polygon` on the YZ plane, centred off the origin (`center: [0, hub_side / 2]`), solves to a hexagon whose cut removes half the expected volume. To reproduce, run `jig fusion-script` on `runs/run2e/brief/parts/finger-rotor-a.yaml` in Fusion, then `jig fusion-compare`. The likely place is how `dim_coord` in `engine/src/jig/fusion/runtime.py` fixes the polygon's vertices: unsigned distance dimensions, and an aligned point standing in for a dimension.
- **Change report after a rename.** When a robot's data files are renamed without a geometry change, `fusion-import-changes` calls both documents new and every part added and removed. Matching documents by their Fusion id would show "renamed, nothing changed".

- **Field tiles count as robot after a Fusion import.** The test robot's document contains the field tiles. The native snapshot keeps them out of the robot's size, but the imported one does not. That gives 4 false blockers (starting size and expanded size) and adds the tile's 15.9 mm to the starting height. Either the import marks field components, or `/jig:import-robot` asks the user which components are the field. The audit also took 1,048 s against 41 s natively, and the audit file records no per-check times to show where the time went.

## What is left

- Run B from the compare onward (robot copy, placement, re-import and `fusion-place-verify`), once E5 is fixed and the part re-exported.
- The exact hidden pass (optional).

## Run B again, from the export onward (2026-12-20)

This run used the engine at 7d01650, with the hex-bore fix, the export records, field marking and rename matching. Every script was generated again. The `parts` folder already held the bad December 17 export and the placement session's fixed one, "… (2)".

| Step | Result |
|---|---|
| `check --stage all` | Part 10/10 and fit 10/10 pass. Physics is `review` with only R20 and R21 borderline, as accepted before |
| Export (approved write) | Saved as "Jig - Finger rotor A - d1e04af5 (3)", in 12.1 s. Every profile check matched its plan. The Hex bore cut through both sides: 16,714.3 mm³, 20 faces |
| `fusion-compare` | **`ok: true`, no divergence.** The export record's `saved_document` is "… (3)" |
| Robot copy (approved write) | "jig-test-robot (rev 1)" version 3 was copied to "jig-test-robot (rev 1) - Jig copy - send-to-fusion run B" version 1, linking Turret (rev 1), in 8.3 s |
| Import the copy | Opened, imported (remaining 0, 34 parts exported, 2 meshed, 12.6 s), closed unmodified. Prepare proposed exactly the four Field Tile (24 in) occurrences as field. Verify `ok: true`: 68 checked, 0 mismatches |
| Placement script | Without `--doc` it chose "… bb435941", the engine's default name: the export record was not matched (E8 below). Written again with `--doc finger-rotor-a=<the record's saved_document>`. It attaches to the 120 mm REX shaft, tests Transfer A over +90°, has 4 neighbours, and expects 3 clashes (Whip Hub:1 and whips 1 and 2, which this rotor replaces) |
| Place (approved write) | **Failed in Fusion:** `'InterferenceResult' object has no attribute 'isCoincident'` (E9 below). The script closed the copy without saving, so the copy is still version 1 |

The run stopped there. The re-import and `fusion-place-verify` did not run. The writes were the export "… (3)" and the copy at version 1.

- **E8.** `fusion-place-script` finds a part's document by the build's digest. It builds with the brief's params, which are floats, so the Fusion parameter expressions read "72.0" where the part file has "72". The same shape then gets digest bb435941 against the export's d1e04af5, and the record is never matched. `/jig:send-to-fusion` now says: if `document_from` reports no export record while a record of that part exists, stop and report an engine fault, and only then use `--doc` with the record's `saved_document`. The digest fix removes the cause.
- **E9.** The placement runtime reads `InterferenceResult.isCoincident`, which this Fusion does not have. It fails only when the interference check finds a pair, as here.
- **Replaced parts.** `fusion-place-script` does not use the brief's `remove` or `replaces`. A part that replaces robot parts that stay in the copy always clashes with them. The rehearsal brief only names its replaced parts in a note.

## Run B, placement to verify, passed (2026-12-20)

This finished the run above on the same robot copy, which was still version 1. The engine was main 2b6412e, with the placement fixes for E8, E9 and replaced parts. The rehearsal brief was refrozen as version 6 by the director. The finger rotor now names what it replaces in `replaces`: Whip Hub:1 and Surgical Tubing Whips 1 and 2, checked against the import of the copy. A note said this before.

The refreeze reran the 9 keep-out checks. `check --stage all` gave part 10/10 and fit 10/10, with physics in review on R20 and R21 only, as accepted before.

| Step | Result |
|---|---|
| Placement script | Found the export "… (3)" through its export record, without `--doc`. It planned to delete the three replaced occurrences and expected 0 clashes, with 1 neighbour |
| Place (approved write) | **Passed**, 16.1 s. Inserted linked at 0 mm and 0°, jointed to the 120 mm REX shaft. It followed Transfer A through 90° with 0 mm relative to the shaft, and the joint was restored. Fusion's interference check found 0 pairs. All three occurrences are gone, and the Transfer Rotor A rigid group kept its other members. Fusion brought whip 2 back once while deleting; the script deleted it again |
| `fusion-place-compare` | **`ok: true`** on all 6 rows: placement, motion, three removals, and interference against `jig audit` (0 against 0) |
| Re-import (read-only) | Copy version 2: 98 occurrences (100 − 3 + 1), 23 joints, 0 issues, 10.1 s. Closed unmodified |
| `fusion-place-verify` | **`ok: true`**: the rotor at 0 mm and 0°, 16,714.3028 mm³ in Fusion and natively, jointed to its mount; the three occurrences are gone |
| `fusion-import-changes` | Only the expected differences: the rotor added, the three occurrences removed, the copy from version 1 to 2 |
| `snapshot verify` | `ok: true`, 70 checked, 0 mismatches |

The only write was the placement in the copy. One small point: the placement report gives `saved_version: 1`, but the copy is at version 2 when reopened, so the version is read before Fusion moves it on.
