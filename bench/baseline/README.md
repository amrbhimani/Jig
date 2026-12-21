# Baseline: Fusion MCP against Jig (G1)

This benchmark asks one question: is it faster, cheaper and as correct for an agent to build an FTC part through Jig (part file, native build, `jig fusion-script` export) as through the Fusion MCP directly? It uses three cases.

**Status (2026-12-16): partial.** The Jig arm is built for every case, two runs each. The Fusion arm has one run, on the bracket. Every other Fusion-arm run, every Jig export, and the Fusion check of every Jig part except bracket r1 is waiting for Fusion. Fusion is blocked by its crash-recovery dialog until the owner clears it (decision 007). The numbers below are everything measured so far. Nothing has been estimated or filled in.

## Cases

Each case lives in `cases/<case>/` and has two files:

- `brief.md`: the approved design, given to both arms word for word.
- `checks.py`: a read-only Fusion script that prints PASS or FAIL per check, then an OVERALL line.

| Case | Source | What is built | What `checks.py` tests |
|---|---|---|---|
| fence | `build-fence-from-spec` (bench/ftc, tier 2) plus its approved plan | One funnel fence. The Fusion document must be named `Funnel fence - robot LEFT (+x) - PETG - print 1` and hold one body, `Fence`. | Volume, bbox, 7 inside and 10 outside points, the face angle, 6 M4 holes, 3 head pockets, the R4 throat corner, and the `M4Clear` and `HeadPocket` parameters driving the geometry. |
| pulleys | `build-pulleys-from-spec` (bench/ftc, tier 2) | Two HTD-style pulleys, hex bore and round bore. | Per pulley: volume, bbox, groove count and radius, the bore, flanges and parameters. |
| bracket | `bench/format-trial` part 04 (motor bracket) plus a deliverable line | `Bench motor bracket` in `parts`, one body `Bracket`, commented user parameters. | Body, bbox, volume within 0.1%, 15 holes, slot ends, 4 R4 fillets, inside and outside points, at least 5 commented parameters that drive geometry, a healthy timeline, saved in `parts`. |

The fence and pulley checks were copied from `bench/ftc/checks`, where they had never been run.

**Correction to the fence check (2026-12-16).** The fence check expected a head-pocket face at Y 5, Z 85.5. That face cannot exist:

- The pocket spans u 126 to 152 and Z 81.1 to 89.9.
- The brief's top relief removes everything above the line from (99, 92) to (136, 66). At u 126 and beyond, that line is at Z 73 or lower.
- So the pocket lies wholly inside material that is already cut away, and it leaves no face.

Both Jig fence builders found this on their own; I confirmed it from the brief's numbers. `cases/fence/checks.py` now tests pockets at Z 15.5, 29.3 and 65.3 only. The Z 85.5 through hole is still checked. No arm had been scored on the fence check before the change.

`bench/ftc/checks/fence_checks.py` has the same correction (2026-12-16).

The brief has a smaller slip as well: it says "four M4 clearance holes" but lists five heights.

## Method

**Builders.**
- Every run is a fresh general-purpose subagent: Sonnet 5.5 (`model: sonnet`) at medium effort.
- Its only prompt is: read `runs/<arm>/<case>-r<n>/TASK.md` and do exactly what it says.
- `setup.sh ARM CASE RUN` makes that run folder from the case and the arm's task template.

**Fusion arm** (`TASK-fusion.md`).
- The builder follows the ftc-cad skill and models the part through the Fusion MCP, in the sandbox project's `parts` folder.
- It runs `checks.py` itself (read-only), at most 3 times, and fixes the part between runs.
- Every script that writes first checks the active hub, project and document.

**Jig arm** (`TASK-jig.md`).
- The builder gets the jig-part-format skill and writes part files.
- It checks its work with `jig build`, `jig measure --holes`, `--point` and `--features`, with at most 15 builds.
- It may read `checks.py` but cannot run it. It may not use Fusion.
- Afterwards I export each part with `jig fusion-script --folder parts --doc-name <name>`, run it in Fusion, and run the same `checks.py` on the result.

**Isolation.** Only one arm uses Fusion at a time. The Jig arm never touches Fusion. After each check, documents are renamed (`fusion_rename.py`) so the next run's names don't clash.

**What is measured.**
- **Wall time:** the subagent's duration as the harness reports it, from its start to its final reply. For the Fusion arm this includes its own check runs. For the Jig arm it does not include the export or the check.
- **Tokens:**
  - *Context* is the harness's `subagent_tokens`, the size of the final context.
  - *Processed* is input + cache reads + cache writes + output, summed over every model call in the subagent's transcript (`usage.py`). It is the better measure of cost.
  - *Output* is generated tokens only.
- **Fixed overhead:** a subagent that replies one word with no tools still processes **49,611** tokens in one call. That is the floor of every run below.
- **Tool calls:** as the harness reports them.
- **Correctness:** the OVERALL line of the case's `checks.py`, run in Fusion on the built document.
- **Export time (Jig arm):** the time to write the script, Fusion's own timing printed by the script, and the MCP round trip.

Raw numbers are in `raw.jsonl` (one line per builder run) and `export.jsonl` (export and check per Jig part). Run folders are in `runs/`, which git ignores because the Fusion arm's settings file names the sandbox.

## Results so far

### Builder runs

| Arm | Case | Run | Wall s | Tool calls | Model calls | Context tokens | Processed tokens | Output tokens | Builds or check runs | Errors hit | Fusion `checks.py` |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Fusion | bracket | 1 | 140.9 | 15 | 12 | 107,840 | 1,062,673 | 21,102 | 1 check run | 3: two API errors, one stray call | **PASS** (re-run by me) |
| Jig | bracket | 1 | 64.4 | 4 | 5 | 68,700 | 310,607 | 2,693 | 1 build | 0 | **PASS** |
| Jig | bracket | 2 | 21.7 | 3 | 4 | 68,706 | 242,619 | 2,503 | 1 build | 0 | waiting for Fusion |
| Jig | pulleys | 1 | 44.7 | 4 | 5 | 70,604 | 313,495 | 3,824 | 2 builds | 0 | waiting for Fusion |
| Jig | pulleys | 2 | 40.5 | 4 | 5 | 69,710 | 312,820 | 3,443 | 2 builds | 0 | waiting for Fusion |
| Jig | fence | 1 | 198.3 | 7 | 8 | 83,917 | 586,105 | 14,214 | 2 builds | 1 build error, 1 CLI usage slip | waiting for Fusion |
| Jig | fence | 2 | 113.2 | 6 | 7 | 82,136 | 498,558 | 13,238 | 1 build | 0 | waiting for Fusion |
| Fusion | pulleys | 1, 2 | | | | | | | | | not run (Fusion busy) |
| Fusion | fence | 1, 2 | | | | | | | | | not run (Fusion busy) |
| Fusion | bracket | 2 | | | | | | | | | not run (Fusion busy) |

The fence r1 build error was `empty_result`: the builder's tangent-angle formula was wrong, and the corrected one gives the brief's 18.883°.

Fence r1 was first started on 2026-12-15 and stopped on request. The row above is a fresh run from a new folder.

The two runs of each Jig case produced the same volumes:
- bracket: 8946.301 mm³
- pulleys: 7544.1515 and 7361.5997 mm³
- fence: 50566.8676 mm³

### Jig export

| Run | Part | Script write s | Fusion run s | MCP round trip s | Fusion self-check | `checks.py` |
|---|---|---|---|---|---|---|
| bracket r1 | bracket | 3.49 | 4.47 (parameters 1.90, features 1.02, save 1.56) | about 9.6 | 11 of 11 features match | PASS |
| bracket r2 | bracket | 3.61 | waiting | | | |
| pulleys r1 | hex, round | 3.81, 3.27 | waiting | | | |
| pulleys r2 | drive, free | 3.24, 3.11 | waiting | | | |
| fence r1 | fence | 3.71 | waiting | | | |
| fence r2 | fence | 3.87 | waiting | | | |

Script writing is mostly the native build and Python start-up. No part needed a STEP fallback.

## Reading so far

1. **The bracket is the only case with both arms measured, and there is one Fusion run.** Both arms passed the same check.
   - The Jig arm took 22–64 s and 0.24–0.31M processed tokens.
   - The Fusion arm took 141 s and 1.06M.
   - Add the Jig export, about 13 s per part counting the MCP round trip, and Jig is still about 2× faster and about 3.5× cheaper in tokens.
   - One Fusion run cannot show the spread. Treat this as a direction, not a ratio.
2. **Most of the Jig arm's cost is fixed.** About 50k of the 243k–314k processed tokens in the bracket and pulley runs is the empty-agent floor. Most of the rest is reading the format skill and the brief again on each call. Output is small: 2.5–3.8k tokens against 21k for the Fusion arm, which writes API scripts by hand.
3. **The fence is the hard case for Jig too.** It took 113–198 s and 0.50–0.59M tokens. The time goes into working out tangent geometry from the brief, and one run lost a build to a wrong formula.
   - Whether this beats the Fusion arm is unknown until the Fusion fence runs are done.
   - The fence is also where a check error showed up. Both Jig builders reported it before building anything in Fusion, because `jig measure` let them test the brief's own geometry.
4. **The Jig builders are not yet verified on pulleys or fence.** They can't run `checks.py`, so "passes" for those runs is unproven until the exports are checked in Fusion.
5. **Tool calls favour Jig (3–7 against 15)**, partly by design: the Jig builder needs one tool call per build, while the Fusion builder needs one per script plus its own check runs.

## Related measurements

- **Export and re-import (G8), `fusion-suite/`.** 24 parts: the examples, the format-trial references, the brief parts and one Fusion export case. Each is exported from the script writer, has one parameter changed in Fusion, and is re-imported. 23 pass and loft-fallback is the expected STEP fallback. format-trial/10-two-tab-clamp first failed on a native face split (native 15 faces, Fusion 14); after the native builder fix (pipeline 72ff42b) it passes, rescored from the saved Fusion results.
- **Tier 3 (`bench/ftc/tier3`).** These are design end to end on the test robot. The Jig arm has three runs per case, and 8 of the 9 give the case's expected result, at 175–440 s and 0.94–1.48M processed tokens (three runs at once). The one miss put both screws through 14 mm clearance holes. The Fusion arm's harness has been dry-run offline on the recorded Fusion import, and the arm itself is waiting for Fusion.

## Still to do (needs Fusion)

- Fusion arm: fence r1 and r2, pulleys r1 and r2, bracket r2, run one at a time.
- Export and check every Jig part above, then rename the documents after each check.
- Tier 3 Fusion arm: a robot copy per run, the builder, then re-import and `score.sh`.
- Fill in the empty cells, and write the G1 verdict once both arms are measured on every case. No verdict is given before then.
