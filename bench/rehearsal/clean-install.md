# Clean install and the plugin's own cost

## Install from the marketplace, clean config

Run on 2026-12-16 with Claude Code 2.1.302, `CLAUDE_CONFIG_DIR` set to a new empty folder (no other plugins, skills, CLAUDE.md or MCP servers), from an empty working folder:

```bash
claude plugin marketplace add amrbhimani/Jig
claude plugin install jig@jig
claude mcp list
```

| Step | Result |
|---|---|
| Marketplace add (clones the public repo) and install | passed, 4 s together |
| `claude plugin list` | `jig@jig` 0.1.0, enabled |
| `claude mcp list` | `plugin:jig:jig` connected in 6 s (`uvx` from the pinned commit; uv's cache was warm, so a first install on a new machine takes longer) |
| Inventory (`claude plugin details`) | 20 skills (15 skills, 5 commands), 4 agents, 2 hooks, 1 MCP server |

**Dropped: a `/jig:new-part` session in the clean config.** A headless `claude` started from this session cannot authenticate (the API key the desktop app passes to child processes returns "Credit balance is too low", and the clean config has no login), and the owner chose not to log one in. The builder-token and "go" to checked-part targets therefore stand as measured on the build machine (`results.md`); the clean-install figure below is an **estimate** only.

## What the plugin itself costs

Measured without a model call, from `claude plugin details` (its estimates) and the engine's own tool schemas (characters / 4):

| Item | Before | After the cuts |
|---|---|---|
| Always-on skill listing, every session | ~3,183 | ~2,627 by the estimator; ~2,420 if the five commands leave the listing as the docs say (the estimator does not model `disable-model-invocation`) |
| Builder start: agent prompt + preloaded skills (stage-build, part-format, ftc-parts) | ~5,900 | ~5,900 |
| Builder start: engine tool schemas | ~2,200 (build, measure, check, render) | ~1,380 (build, measure, check) |
| All 31 engine tool schemas, if a session loads them all | ~9,360 | ~9,360 |
| Planner's hand-over to the builder (run 2, builder 4) | ~170 | ~170 |

The cuts:

- The five commands (`new-part`, `audit`, `show`, `import-robot`, `send-to-fusion`) have `disable-model-invocation: true`. The user types them; the planner skill still triggers on a plain description of a problem. This also stops the model starting an import or a send to Fusion on its own.
- Skills loaded only by an agent's `skills:` (the four stage checklists) or by the planner's own steps (`jig-brief`, `jig-pipeline`, `jig-part-format`) have one-line descriptions. They cannot take `disable-model-invocation`, because the docs say a skill with it cannot be preloaded into a subagent.
- The builder no longer has `render`: its checklist never uses it.

## The builder target, honestly

The rehearsal builders' context ended at 83 to 87k tokens per one-part build loop. About 50k of that was there before the first step: the in-session harness (a general-purpose subagent with every tool of this machine and its long skill list) plus the files the builder was told to read. The plugin's own share of that start, from the table above, is about 8 to 9k (listing, agent prompt, preloaded skills, tool schemas, hand-over). The rest of a build, about 33k, is the work itself: the brief, the part file it writes and the engine's JSON replies.

So in a clean install the builder would end near 8 to 9k (plugin) + Claude Code's own subagent system prompt and five file tools (not measured here) + about 33k of work, plausibly 45 to 55k. That is still **above the ~34k target**. The cuts above take off about 1k. The work share is the lever left: shorter engine replies from `check` (it returns every requirement's detail; the builder needs only the failed ones) and fewer `measure` calls. Both are engine changes and are on the list for integrate-2. These figures are an estimate, not a measurement: the clean run was dropped.

**Re-measured with the short `check` reply (engine 2772633, 2026-12-16).** One builder, same harness as run 2 (in-session general-purpose agent, opus, the run-2e finger rotor brief, loop 1, empty parts folder): it passed all 10 part-stage requirements on its first `check`, in 10 tool calls and 71 s, and ended at **85,116 tokens** (50,372 at its first call; 6,315 written). That is inside the old 83 to 87k: no change. The reply was never the cost. On this part, `check --stage part` prints 558 bytes short against 989 with `--full` when it passes, and 1,174 against 1,387 with three failures: about 100 tokens a call. The builder's tokens are its starting context (about 50k here, mostly the harness) and the remaining 35k of work: its agent file and three skills (26 KB, roughly 7k tokens, `jig-part-format` 16 KB of it), the brief, the engine's help and replies, and its own writing (6.3k). Cutting further means a smaller start or a shorter `jig-part-format`, not shorter engine replies.

## The builder cut (2026-12-16, engine 2772633)

**What changed.** The builder lost `Glob`, `Grep` and the preloaded `ftc-parts` skill: it takes every size from the brief and reports a missing one instead of looking it up. `jig-part-format` is split into an 8.8 KB core (was 15.8 KB) and three pages it opens only when a feature needs them (`references/features.md`, `selectors.md`, `errors.md`); the pipeline passes their folder as "Format pages". The builder now reads 10.4 KB of plugin text (agent file and two skills) instead of 22.8 KB.

**The format trial still passes.** Six of the ten trial parts, one Sonnet run each, chosen to cover every feature that moved to the pages (patterns, chamfer, revolve, combine, fillet, mirror, shell, holes): 6 of 6 correct on the first build, as in the original 30 of 30. 63 to 65k tokens and 18 to 23 s each, as before. The agents opened `features.md` or `selectors.md` when their part used those features.

**Three builds, same harness as before** (in-session general-purpose agent, opus, the run-2e finger rotor brief, loop 1, empty parts folder). Each passed all 10 part-stage requirements on its first `check`:

| Build | Tokens at the end | At the first call | Written | Time |
|---|---|---|---|---|
| before the cut | 85,116 | 50,372 | 6,315 | 71 s |
| 1 | 81,061 | 50,226 | 5,784 | 73 s |
| 2 | 80,548 | 50,230 | 5,685 | 66 s |
| 3 | 79,690 | 50,230 | 5,758 | 71 s |

About 4.5k saved, which is what the shorter reading should save. The rest of this harness's number is not the plugin's.

**The floor the plugin cannot remove, measured with empty agents** (prompt "reply OK", no tool used, context at the first call):

| Agent | Tools | Context |
|---|---|---|
| general-purpose (the rehearsal harness) | every tool of this machine | 49,657 |
| a Read and Write agent | Read, Write | 4,033 |
| a Read, Write, Edit and Bash agent | Read, Write, Edit, Bash | about 8,700 |

The general-purpose agent's 50k is this machine, not Jig: the full tool list, this machine's skill listing (31 KB), its connectors' instructions (12 KB), the agent list (6 KB) and the deferred-tool list (15 KB), part of it arriving after the first call. A `jig:builder` gets only its listed tools and none of those lists, so this floor does not apply to it.

**Builds in a narrow agent.** To see a builder without that floor, the same task ran twice in an agent that has only Read, Write, Edit and Bash (another plugin's agent type, told to ignore its own task; it carries that agent's 11 KB system prompt instead of the builder's 1.6 KB):

| Build | Tokens at the end | At the first call | Written | Time |
|---|---|---|---|---|
| narrow A | 30,942 | 9,398 | 3,423 | 44 s |
| narrow B | 33,627 | 9,392 | 3,692 | 50 s |

Both passed all 10 on the first `check`. **That is under the spec's ~34k per part**, measured on the build machine in a stand-in for the real agent, not in a clean install with the real `jig:builder`. The real builder's start differs by its own prompt (about 2.5k smaller than the stand-in's) and the three engine tools' definitions (about 4.2 KB, roughly 1.1k larger); it reads its skills preloaded rather than with Bash. So the real figure should be about the same, near 30k. The work itself is now about 21 to 24k, of which the brief is the largest single read (brief.json 10.9 KB and brief.md 5.9 KB).

**What would cut further** is an engine change: a part-stage view of the brief (`jig brief show --stage part --part ID`, giving only that part's params and part-stage requirements), so the builder does not read the fit and physics requirements it never uses.

**With `brief show` (engine 0be10f7, 2026-12-17).** The builder reads `brief_show --part <id>` (stage part) and `brief.md` instead of `brief.json`; the physics checker reads `--stage physics` per part. The fit checker still reads the whole brief, because the fit view has no placements, motions or interfaces. One build in the same narrow stand-in agent, finger rotor brief, loop 1: passed all 10 part-stage requirements on its first `check`, **27,124 tokens** (9,563 at the first call), 39 s. Recorded, not chased.

## Parallel builders, one per part (spec 6.4, 2026-12-17)

The pipeline now starts one builder per part, all in the same message. Each builder gets only its own part's `brief show` view and its own part file path. A hook lets a builder write only the part it claimed with its first write, plus `run/reports/builder-<part id>.md`, and refuses a part that another running builder owns. A SubagentStop hook releases the claim. Builders no longer run `check`: parts built side by side would see each other half-written, and each call is a counted loop. The planner runs the part stage once, after every builder has returned.

**Proof.** The brief is `runs/two-part/brief`: two new parts derived from the engine's rail-sensor-mount example. A bracket on the right rail and a plate share interface IF1, two M3 holes. Each part's `holes` requirement gives the shared holes in that part's own frame. The robot is the clean synthetic robot, and the brief was frozen by the director. Before the proof, the engine example's reference parts passed all 18 checks (part 11, fit 6, physics 1), which shows the brief can be built.

The two builders were started in parallel, using the narrow stand-in agent described above:

| Builder | Tokens | Time | Report |
|---|---|---|---|
| sensor-bracket | 28,331 | 45 s | ready, all requirements measured except bed contact, bed fit and mass, which it worked out by hand |
| sensor-plate | 24,253 | 27 s | ready |

The planner then ran each stage once:

- Part stage: 11/11 pass, first loop.
- Fit stage: 6/6 pass. IF1 measured 0.0 mm offset and 0.0° on both points in both parts, each hole 3.4 mm. The closest moving clearance was 5.0 mm (floor 3).
- Physics: 1/1 pass.

Both builders' actual writes were replayed through the hook as `jig:builder` calls, in the order they happened: all four were allowed, and each builder writing the other's part file was refused.

The part files and the builders' reports are in `runs/two-part`.

## Builder and fit checker on Sonnet (spec 6.4 model tiers, 2026-12-17)

The builder and the fit checker now default to `sonnet`, the mid tier. The builder keeps medium effort. The physics checker stays on `haiku` and the reviewer stays on `fable`. The part-format trial was 30 of 30 on Sonnet.

One rehearsal build on the new default: the finger rotor brief (version 4), with the same narrow stand-in agent and the current builder instructions (one part, no `check`). It used **31,321 tokens** in 43 s and reported ready. The planner's `check --stage part` then passed 10 of 10 on the first loop. The tightest margin was bed contact: 1,856 mm² against 1,600. This is recorded, not tuned. The Opus build of the same brief earlier today used 27,124 tokens, but that builder also ran `check` itself.

## /jig:new-part on the two-part brief, the full pipeline (2026-12-17)

The pipeline ran from the frozen brief onward with the current plugin text: two builders in parallel, the planner's part check, the fit and physics checkers side by side in fresh contexts, then the presentation set. Each agent was the narrow stand-in described above, given its own agent definition and stage checklist. The models were the new defaults: Sonnet for both builders and the fit checker, Haiku for the physics checker. The fit checker read only `brief show --part <id> --stage fit` for each part, plus `brief.md`. The robot was the clean synthetic one. The planner was this session, so its tokens were not measured.

| Step | Who | Tokens | Time | Result |
|---|---|---|---|---|
| Build sensor-bracket | builder (Sonnet) | 29,694 | 50 s | ready; volume 10,436 mm³ |
| Build sensor-plate | builder (Sonnet), at the same time | 25,431 | 30 s | ready |
| Part stage | planner, one `check` | | 3.4 s | 11/11 pass, first loop |
| Fit stage | fit checker (Sonnet) | 28,642 | 60 s | 6/6 pass |
| Physics stage | physics checker (Haiku), at the same time | 37,016 | 81 s | 1/1 pass |
| Pictures | planner, `check --stage all --pictures` | | | all checks reused; drawing per part, in place, sheet, close-up |
| **All agents** | | **120,783** | | **pass, nothing for the reviewer** |

Fit details:

- IF1 and the four rail holes (R9) line up with 0.0 mm offset against a 0.2 mm limit.
- Tool access passes for all six screws.
- The style difference (M3 against the robot's M4) is covered by `style.accepted`.
- Lift travel stays at least 5.0 mm clear, against a 3 mm floor.

Physics: R18 bearing reached a safety factor of 27.2 against 2. The checker measured the hole and the base thickness on the part.

The checkers' and builders' reports are in `runs/two-part/rehearsal`.

Points for the engine, not faults of this run:

- With two parts, the phone sheet's first panel shows only the first part's drawing, so the plate's drawing is not on the sheet.
- When nothing comes near the parts, the clearance check reports "at least 5.0 mm" with no closest part. The fit checker correctly called that a lower bound.
- `run/summary.json` holds only the last `check` call's stages. Each checker runs its own stage, so the planner must read `stage-fit.json` and `stage-physics.json`, as the pipeline skill says.

## Interface holes from the brief view, not copied requirements (two-part brief v2, 2026-12-20)

Brief v2 drops R3 and R12. Every hole in them was a copy of an interface hole: R9's four rail holes and IF1's two tab holes. Each builder now builds those holes from the `interfaces` entries in its view (`brief show --part`, engine 8af8e04). The entries are already in the part's own frame, and each says that the fit stage checks it. Two Sonnet builders ran in parallel, each with its own `check --part`, then the planner's whole part stage ran, then the fit checker (Sonnet). The robot was the clean synthetic one.

| Step | Tokens | Time | Result |
|---|---|---|---|
| Builder, sensor-bracket | 33,395 | 45 s | ready. Own check 7/7. R9 and IF1 holes measured at their view points |
| Builder, sensor-plate, at the same time | 29,786 | 41 s | ready. Own check 2/2. IF1 holes measured at (0, ±8, 0) |
| Part stage, planner, one call | | | 9/9 pass |
| Fit checker | 35,421 | 76 s | 6/6 pass. R9: 4 holes at 0.0 mm offset. IF1: both points at 0.0 mm offset in both parts. Nothing within 5 mm; the nearest gap is the plate, 27.0 mm from a U-channel |

The bracket's builder noticed that brief.md put the bracket's shared holes at x -14, where the view gives x -16 (the tab's outer face). Both are on the same through axis. brief.md now says -16. brief.json is unchanged, so version 2 stands. The reports are in `runs/two-part/rehearsal-v2`.

## Engine pin 3ae1042 and a check that builds (2026-12-20)

build123d 0.15.0, released 2026-12-18, no longer has the `OCP` module. The plugin's `uvx` install resolved it fresh, so at pin f48b56f every part build failed with `ModuleNotFoundError: No module named 'OCP'`. The December 20 pin check missed this because it only started the server and listed its 47 tools, which does not import the kernel. Engine 3ae1042 caps `build123d>=0.14.0,<0.15`, and the plugin now pins that commit.

`pin-check.py` starts the server exactly as `.mcp.json` does (`JIG_ENGINE_SOURCE` unset), then calls tools that need the kernel:

| Call | Result |
|---|---|
| `initialize` | `jig` 0.1.0 |
| `doctor` | `ok`. Kernel: build123d imports in 3.6 s, and a 10 mm cube measures 1000.0 mm³ |
| `build` on `engine/examples/parts/motor-bracket.yaml` | `ok`: 1 body, 8,946.301 mm³, 41 faces, 11 features, 0.5 s |
| `testrobot_make` | `ok`: 100 occurrences, 35 meshes, 20 links, 0 issues, 2.8 s |
| `snapshot_info` | `ok`: 44 components, 22 joints |
| `snapshot_measure distance` (Whip Hub to Transfer Side Plate) | `ok`: 8.0 mm |

The uv environment holds build123d 0.14.0 and cadquery-ocp-novtk 8.0.1.1.0, and `import OCP` works. The install check in the planner's `engine.md` and in the plugin README now requires `doctor` plus one `build`, not just a tool listing.

## Engine pin d878e6a and a stale-pin check (2026-12-20)

The plugin now pins engine d878e6a: the placement fixes, `replaces` and `remove` acted on in Fusion, and the fit failure for a screw hole on a larger existing hole.

`pin-check.py` has one more call. `fusion_place_script` plans the run2e brief offline against a fresh test robot, and the plan must list the three occurrences in the brief's `replaces`. The check writes its own made-up sandbox settings, so this machine's `jig-local.json` plays no part.

| Pin | Result |
|---|---|
| d878e6a (new) | all six calls `ok`, exit 0; build123d 0.14.0 |
| 3ae1042 (the pin before) | the first five calls `ok`, `fusion_place_script` **fails**: "stale engine: replaces lists [three occurrences], the plan removes []", exit 1 |

The tools the dry walk had skipped were also run offline on the test robot, with the checkout's engine at the same commit: `parts_check` (1 mismatch, 8 unknown, 9 pass, 17 with no part number), `snapshot_poses` set, list and remove, `snapshot_differs`, `render --snapshot` (three close-ups at a pose) and `view --report` (4 findings written into the page; the page was not opened in a browser).
