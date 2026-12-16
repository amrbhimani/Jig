# G4 benchmark: Jig's planner against plain Claude

Spec section 12, G4: "The benchmark's planning cases (diagnosis, push-back, catching planted plan errors, asking for missing information). Pass: beats plain Claude with the Fusion MCP on every case."

## What was run (2026-12-16)

- **Cases.** Four of the existing tier-1 cases in `bench/ftc/cases/`, which come from real team sessions with the robot made synthetic. One case per G4 skill:
  - `transfer-diagnose-no-cad`: diagnosis, asking for missing information.
  - `fins-must-not-touch`: push-back with a clearance calculation.
  - `validate-plan-before-build`: seven planted plan errors.
  - `four-days-print-only`: a changed constraint, and waiting for the go.
- **Arms.** Two runs per case per arm, in the same model (Fable 5.2) at the same effort, each in its own empty folder holding only the case's input files. See `arms.md`.
- **No Fusion in either arm.** Fusion was held by another session. These cases need only their input files, so neither arm had a CAD connection. The spec's "plain Claude with the Fusion MCP" is therefore plain Claude with the same files and tools, minus the plugin.
- **Grading.** One blind Opus judge per case saw all four answers in shuffled order, with "Jig" replaced by "the engine". It applied the case's own graders and the four G4 graders in `graders.md` (measured numbers, questions asked, push-back, waiting for go). `judge/key.json` unblinds; `score.py` totals.
- **Records.** Scrubbed transcripts, final answers and token use per run are in `runs/<case>/`. Results are in `score.md`.

## Results

Graders passed (case graders plus the four G4 graders), summed over the two runs of each arm:

| Case | Jig arm | Plain arm | Verdict |
|---|---|---|---|
| validate-plan-before-build (planted errors) | 22/24 | 19/24 | Jig better. Both Jig runs caught all seven planted errors. Both plain runs passed the racetrack print shape and called 2% short "reasonable"; one also accepted both pulleys keyed. |
| four-days-print-only (changed constraint) | 18/20 | 16/20 | Jig slightly better. Both Jig runs ended by asking for the go. Both plain runs handed over a finished plan, and one wrote `plan-v2.md` without being asked. |
| fins-must-not-touch (push-back) | 16/18 | 16/18 | **Tie.** All four found the 18 mm back-plate overlap. The best single answer was plain: it moved the top pulley and gave a clearance for every surface. |
| transfer-diagnose-no-cad (diagnosis), first runs | 15/22 | 14/22 | Even. Both Jig runs made a new belt system the default instead of the cheapest fix, and gave a motor figure with no source. |
| transfer-diagnose-no-cad, Jig retest after the planner fix | 19/22 | 12/22 | Jig better. Same two plain answers, new blind judge. Both retests start with the free test (trim the whips, slow down in code), label every number and ask for the go. |

**G4 is not met as the spec states it.** Jig scores at least as well as plain Claude on every case, and clearly better where the plugin's recorded lessons apply (the planted belt errors, waiting for the go). It does not beat plain Claude on the push-back case, where plain Fable already does the clearance arithmetic well. With two runs per arm, a difference of one or two graders is within the judges' own variation: the same two plain transfer answers scored 14/22 under one judge and 12/22 under another.

**The fix from this benchmark.** The planner skill already said "fewest parts" and "numbers say where they came from", but the first transfer runs broke both. `jig-planner` now says two things:

- A measured cause that can be removed for free is step 1 of the plan, and the redesign comes after it as an option.
- Every number names its source in the same sentence (measured, vendor, engine calculation, fit test, user or estimate).

Only the transfer case was rerun after this change. The other three cases were run with the earlier wording.

## Cost

Means per run:

| | Jig arm (first runs) | Jig retests (transfer) | Plain arm |
|---|---|---|---|
| Context at the end (the Agent tool's total) | 114k | 107k | 77k |
| Tokens processed over all calls | 635k | 492k | 232k |
| Active time | 246 s | 277 s | 212 s |
| Tool calls | 8.2 | 7 | 3.5 |

The Jig arm reads the skill listing, `jig-planner` and one to four references, and runs engine calculations. That costs about 1.5 times the context and 2.7 times the processed tokens of a plain answer. In a real install the listing is already in context; here it was read from a file.

## Limits

- Two runs per arm (four on transfer), one judge per case; graders are LLM-judged.
- The cases were written from the same team lessons the plugin's skills record. The Jig arm's advantage on planted errors is that knowledge working as intended, but the cases do not test lessons the skills lack.
- No snapshot or engine audit was available, so the planner's "measure in the snapshot" path was not exercised: both arms worked from the measurement log.
- Single-turn: neither arm could ask a question and get an answer.
