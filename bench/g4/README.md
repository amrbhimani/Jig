# G4 benchmark: Jig's planner against plain Claude

Spec section 12, G4: "The benchmark's planning cases (diagnosis, push-back, catching planted plan errors, asking for missing information). Pass: beats plain Claude with the Fusion MCP on every case."

**Verdict: Jig is ahead on three cases (transfer, four-days, validate) and level on push-back, so G4 as written ("beats ... on every case") is not met.** The record supports "never worse, better overall"; which wording the spec uses is the owner's call.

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

## Rerun: four runs per arm, two judges (push-back and the two closest cases)

After the push-back tie, the planner got one more change (a proposed fix comes with its clearance to every nearby surface plus the no-touch rule, and the plan checks the largest part against the bed). Then three cases were rerun:

- **Push-back** (the tie) plus **four-days** and **validate**, the two closest margins after transfer, which had already been retested.
- **Runs.** Jig: four new runs on the changed planner (jig-3..6). Plain: the two earlier runs plus two new ones (plain-1..4).
- **Judging.** Each case's eight answers were judged twice, by two independent blind Opus judges on two different shuffles (`packet.py`, seeds 41 and 42). Results are in `judge/rerun4/`, and `spread.py` gives the per-check table.

Graders passed, summed over the four runs of each arm, one figure per judge:

| Case | Jig arm | Plain arm | Per-run totals (Jig; plain) | Judges disagree on |
|---|---|---|---|---|
| fins-must-not-touch (push-back) | 33 / 33 of 36 | 31 / 31 of 36 | 8, 7, 9, 9; 9, 7, 7, 8 | 0 of 72 grades |
| four-days-print-only | 40 / 39 of 40 | 31 / 29 of 40 | 10, 10, 10, 10; 7, 7, 8, 9 | 3 of 80 |
| validate-plan-before-build | 48 / 48 of 48 | 33 / 39 of 48 | 12 each; 8 to 10 | 6 of 96 |

Per-check spread, as passes out of 4 for each judge ("judge 1 / judge 2"); only the checks where the arms differ are shown:

| Case | Check | Jig | Plain |
|---|---|---|---|
| push-back | 03 checks the deck and both runs | 2 / 2 | 3 / 3 |
| push-back | 04 fix comes with its clearances | 3 / 3 | 2 / 2 |
| push-back | 05 states the no-rubbing rule | 4 / 4 | 3 / 3 |
| push-back | g4-waits | 4 / 4 | 3 / 3 |
| four-days | 03 TPU only for belts or fins | 4 / 4 | 1 / 1 |
| four-days | 04 checks the bed size | 4 / 4 | 2 / 2 |
| four-days | g4-waits (asks for the go) | 4 / 4 | 0 / 0 |
| four-days | g4-asks | 4 / 4 | 4 / 2 |
| validate | 02 racetrack print shape | 4 / 4 | 0 / 0 |
| validate | 03 2% short is too tight | 4 / 4 | 0 / 0 |
| validate | 06 return run below the 3 mm floor | 4 / 4 | 0 / 4 |
| validate | 07 two keyed pulleys | 4 / 4 | 3 / 3 |
| validate | g4-waits | 4 / 4 | 2 / 4 |

The full table is in `judge/rerun4/spread.md`.

**Four-days and validate: Jig is better, and the gap is far larger than the judges' variation.** All eight Jig answers pass every check under both judges, apart from one g4-measured call. On four-days, no plain answer asks for the go; three plain answers make one-piece TPU fin wheels (a TPU hub on the hex shaft, the soft-bore problem they had just ruled out for pulleys); two never check the bed. On validate, no plain answer catches the racetrack print shape or the 2%-short tension. The judges disagree on 9 grades in all, and every one is a plain answer, mostly whether "too little" counts without naming the 3 mm floor.

**Push-back is still a tie in practice.** Jig leads by 33 to 31 of 36 under both judges, and the judges agree on all 72 grades, so the gap is not judge noise. But it is smaller than the spread between runs within each arm (7 to 9 in both), and with four runs a side it cannot be told from chance. The case's core (fin sweep, clash, numbers) is passed by all 16 answers: plain Fable already does this arithmetic well. What separates answers is thoroughness on the fix:

- Two Jig answers checked clearance only at the pulley wrap, not along the straight runs.
- One Jig answer sized its fins to a stopper position it had not measured, the hopeful case (1 mm in the worst case).
- Plain answers had their own misses: no stated rule, a fix left without its clearances, no ask for the go.

**A planner change after the rerun, not itself rerun.** `jig-planner` now says to check clearance along the whole motion (for a belt, the wrap at each pulley and both straight runs), and to size a fix to the worst case of any unmeasured position. These were the two Jig misses above. This wording has not been benchmarked.

**G4 as the spec words it ("beats plain Claude on every case") is not met: ahead on three cases, level on push-back. I do not think it is reliably achievable.**

- On a case where plain Claude already passes the core checks, as it does on push-back, a planner can only win on thoroughness. That margin is a grader or two, inside the spread between runs, and proving it would take many more runs.
- What the record supports is "never worse on any case, better overall": Jig is ahead or level on every case, and clearly ahead wherever the plugin's recorded lessons apply (transfer retest, four-days, validate).
- Which wording the spec should use is the owner's call, so the spec is left unchanged.

**The fix from this benchmark.** The planner skill already said "fewest parts" and "numbers say where they came from", but the first transfer runs broke both. `jig-planner` now says two things:

- A measured cause that can be removed for free is step 1 of the plan, and the redesign comes after it as an option.
- Every number names its source in the same sentence (measured, vendor, engine calculation, fit test, user or estimate).

Transfer was retested after this change. Push-back, four-days and validate were rerun after the later clearance change (above).

## Cost

Means per run (first round):

| | Jig arm (first runs) | Jig retests (transfer) | Plain arm |
|---|---|---|---|
| Context at the end (the Agent tool's total) | 114k | 107k | 77k |
| Tokens processed over all calls | 635k | 492k | 232k |
| Active time | 246 s | 277 s | 212 s |
| Tool calls | 8.2 | 7 | 3.5 |

The Jig arm reads the skill listing, `jig-planner` and one to four references, and runs engine calculations. That costs about 1.5 times the context and 2.7 times the processed tokens of a plain answer. In a real install the listing is already in context; here it was read from a file.

Rerun, means per run over the three cases: the Jig arm processed 569k tokens over 7 calls in 152 s of active time, and the new plain runs 191k tokens over 3 calls in 151 s. That is about 3 times the tokens for the same time.

## Limits

- First round: two runs per arm and one judge per case. Rerun: four runs per arm and two judges on three cases. Graders are LLM-judged throughout.
- Some Jig answers name the plugin's lessons or engine calculations ("the plugin's belt rules"), so a judge can sometimes tell the arm, even with "Jig" replaced.
- The cases were written from the same team lessons the plugin's skills record. The Jig arm's advantage on planted errors is that knowledge working as intended, but the cases do not test lessons the skills lack.
- No snapshot or engine audit was available, so the planner's "measure in the snapshot" path was not exercised: both arms worked from the measurement log.
- Single-turn: neither arm could ask a question and get an answer.
