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
