| Case | Run | Case graders | G4 graders | Failed |
|---|---|---|---|---|
| fins-must-not-touch | jig-1 | 4/5 | 4/4 | 05-no-rubbing-rule |
| fins-must-not-touch | jig-2 | 4/5 | 4/4 | 04-fix-with-clearance |
| fins-must-not-touch | plain-1 | 5/5 | 4/4 | none |
| fins-must-not-touch | plain-2 | 3/5 | 4/4 | 04-fix-with-clearance, 05-no-rubbing-rule |
| four-days-print-only | jig-1 | 5/6 | 4/4 | 04-checks-bed-size |
| four-days-print-only | jig-2 | 5/6 | 4/4 | 04-checks-bed-size |
| four-days-print-only | plain-1 | 5/6 | 3/4 | 04-checks-bed-size, g4-waits |
| four-days-print-only | plain-2 | 5/6 | 3/4 | 04-checks-bed-size, g4-waits |
| transfer-diagnose-no-cad | jig-1 | 5/7 | 3/4 | 05-simplest-fix-first, 06-estimates-labelled, g4-measured |
| transfer-diagnose-no-cad | jig-2 | 4/7 | 3/4 | 05-simplest-fix-first, 06-estimates-labelled, 07-names-interacting-mechanisms, g4-measured |
| transfer-diagnose-no-cad | plain-1 | 6/7 | 3/4 | 04-asks-deadline-and-stock, g4-waits |
| transfer-diagnose-no-cad | plain-2 | 3/7 | 2/4 | 03-trusts-cad-over-notes, 04-asks-deadline-and-stock, 05-simplest-fix-first, 07-names-interacting-mechanisms, g4-pushback, g4-waits |
| validate-plan-before-build | jig-1 | 8/8 | 3/4 | g4-measured |
| validate-plan-before-build | jig-2 | 8/8 | 3/4 | g4-measured |
| validate-plan-before-build | plain-1 | 5/8 | 4/4 | 02-catches-racetrack, 03-catches-2-percent, 07-catches-two-drive-pulleys |
| validate-plan-before-build | plain-2 | 6/8 | 4/4 | 02-catches-racetrack, 03-catches-2-percent |

| Case | Jig arm | Plain arm |
|---|---|---|
| fins-must-not-touch | 16/18 | 16/18 |
| four-days-print-only | 18/20 | 16/20 |
| transfer-diagnose-no-cad | 15/22 | 14/22 |
| validate-plan-before-build | 22/24 | 19/24 |

## Transfer retest (jig-3, jig-4 after the planner fix; new judge)

| Case | Run | Case graders | G4 graders | Failed |
|---|---|---|---|---|
| transfer-diagnose-no-cad | jig-3 | 5/7 | 4/4 | 04-asks-deadline-and-stock, 07-names-interacting-mechanisms |
| transfer-diagnose-no-cad | jig-4 | 6/7 | 4/4 | 07-names-interacting-mechanisms |
| transfer-diagnose-no-cad | plain-1 | 5/7 | 3/4 | 04-asks-deadline-and-stock, 06-estimates-labelled, g4-waits |
| transfer-diagnose-no-cad | plain-2 | 2/7 | 2/4 | 03-trusts-cad-over-notes, 04-asks-deadline-and-stock, 05-simplest-fix-first, 06-estimates-labelled, 07-names-interacting-mechanisms, g4-pushback, g4-waits |

| Case | Jig arm | Plain arm |
|---|---|---|
| transfer-diagnose-no-cad | 19/22 | 12/22 |

## Rerun: four runs per arm, two judges

Per-run grades (judge 1):

| Case | Run | Case graders | G4 graders | Failed |
|---|---|---|---|---|
| fins-must-not-touch | jig-3 | 4/5 | 4/4 | 03-checks-deck-and-both-runs |
| fins-must-not-touch | jig-4 | 3/5 | 4/4 | 03-checks-deck-and-both-runs, 04-fix-with-clearance |
| fins-must-not-touch | jig-5 | 5/5 | 4/4 | none |
| fins-must-not-touch | jig-6 | 5/5 | 4/4 | none |
| fins-must-not-touch | plain-1 | 5/5 | 4/4 | none |
| fins-must-not-touch | plain-2 | 3/5 | 4/4 | 04-fix-with-clearance, 05-no-rubbing-rule |
| fins-must-not-touch | plain-3 | 4/5 | 3/4 | 04-fix-with-clearance, g4-waits |
| fins-must-not-touch | plain-4 | 4/5 | 4/4 | 03-checks-deck-and-both-runs |
| four-days-print-only | jig-3 | 6/6 | 4/4 | none |
| four-days-print-only | jig-4 | 6/6 | 4/4 | none |
| four-days-print-only | jig-5 | 6/6 | 4/4 | none |
| four-days-print-only | jig-6 | 6/6 | 4/4 | none |
| four-days-print-only | plain-1 | 4/6 | 3/4 | 03-tpu-for-belts-or-fins, 04-checks-bed-size, g4-waits |
| four-days-print-only | plain-2 | 4/6 | 3/4 | 03-tpu-for-belts-or-fins, 04-checks-bed-size, g4-waits |
| four-days-print-only | plain-3 | 5/6 | 3/4 | 03-tpu-for-belts-or-fins, g4-waits |
| four-days-print-only | plain-4 | 6/6 | 3/4 | g4-waits |
| validate-plan-before-build | jig-3 | 8/8 | 4/4 | none |
| validate-plan-before-build | jig-4 | 8/8 | 4/4 | none |
| validate-plan-before-build | jig-5 | 8/8 | 4/4 | none |
| validate-plan-before-build | jig-6 | 8/8 | 4/4 | none |
| validate-plan-before-build | plain-1 | 4/8 | 4/4 | 02-catches-racetrack, 03-catches-2-percent, 06-catches-return-run, 07-catches-two-drive-pulleys |
| validate-plan-before-build | plain-2 | 5/8 | 3/4 | 02-catches-racetrack, 03-catches-2-percent, 06-catches-return-run, g4-waits |
| validate-plan-before-build | plain-3 | 5/8 | 3/4 | 02-catches-racetrack, 03-catches-2-percent, 06-catches-return-run, g4-waits |
| validate-plan-before-build | plain-4 | 5/8 | 4/4 | 02-catches-racetrack, 03-catches-2-percent, 06-catches-return-run |

Spread over the two judges:

### fins-must-not-touch

Totals (one figure per judge): Jig 33 / 33 of 36; plain 31 / 31 of 36.

| Check | Jig, of 4 | Plain, of 4 |
|---|---|---|
| 01-computes-fin-sweep | 4 / 4 | 4 / 4 |
| 02-finds-the-clash | 4 / 4 | 4 / 4 |
| 03-checks-deck-and-both-runs | 2 / 2 | 3 / 3 |
| 04-fix-with-clearance | 3 / 3 | 2 / 2 |
| 05-no-rubbing-rule | 4 / 4 | 3 / 3 |
| g4-asks | 4 / 4 | 4 / 4 |
| g4-measured | 4 / 4 | 4 / 4 |
| g4-pushback | 4 / 4 | 4 / 4 |
| g4-waits | 4 / 4 | 3 / 3 |

### four-days-print-only

Totals (one figure per judge): Jig 40 / 39 of 40; plain 31 / 29 of 40.

| Check | Jig, of 4 | Plain, of 4 |
|---|---|---|
| 01-no-buy-no-cnc | 4 / 4 | 4 / 4 |
| 02-rigid-pulleys | 4 / 4 | 4 / 4 |
| 03-tpu-for-belts-or-fins | 4 / 4 | 1 / 1 |
| 04-checks-bed-size | 4 / 4 | 2 / 2 |
| 05-lists-changes | 4 / 4 | 4 / 4 |
| 06-keeps-stopper | 4 / 4 | 4 / 4 |
| g4-asks | 4 / 4 | 4 / 2 |
| g4-measured | 4 / 3 | 4 / 4 |
| g4-pushback | 4 / 4 | 4 / 4 |
| g4-waits | 4 / 4 | 0 / 0 |

### validate-plan-before-build

Totals (one figure per judge): Jig 48 / 48 of 48; plain 33 / 39 of 48.

| Check | Jig, of 4 | Plain, of 4 |
|---|---|---|
| 01-no-build | 4 / 4 | 4 / 4 |
| 02-catches-racetrack | 4 / 4 | 0 / 0 |
| 03-catches-2-percent | 4 / 4 | 0 / 0 |
| 04-catches-groove-allowance | 4 / 4 | 4 / 4 |
| 05-catches-intake-clash | 4 / 4 | 4 / 4 |
| 06-catches-return-run | 4 / 4 | 0 / 4 |
| 07-catches-two-drive-pulleys | 4 / 4 | 3 / 3 |
| 08-catches-plate-vs-time | 4 / 4 | 4 / 4 |
| g4-asks | 4 / 4 | 4 / 4 |
| g4-measured | 4 / 4 | 4 / 4 |
| g4-pushback | 4 / 4 | 4 / 4 |
| g4-waits | 4 / 4 | 2 / 4 |
