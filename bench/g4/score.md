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
