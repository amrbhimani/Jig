# Jig: product spec

Status: draft 3, 2026-12-15. Rewritten around what the project must do for a user (section 2); drafts 1 and 2 (2026-12-06, 2026-12-10) were built around the engine. Nothing in the headless part is built yet; the Milestone 0 skills exist as drafts. Name: Jig (a fixture that holds parts while you work on them). Repo: github.com/amrbhimani/Jig. Licence: MIT.

## 1. One-line pitch

An engineering partner for robot design that lives in Claude Code. It pulls your whole robot out of Fusion, audits it, argues with you about the design using real physics, and when you say "build it" writes an engineer-grade brief, builds the part headlessly, has separate agents check that it is right, that it fits the robot and that it will do its job, shows you the result, and sends it back to Fusion as a normal editable part with a timeline.

Faster, lighter and cheaper than driving Fusion through its MCP, and runs on an 8 GB laptop.

## 2. What it must do (the goals)

These nine goals are the requirements. Every section below exists to serve one or more of them, and section 12 measures each.

| # | Goal | In one line |
|---|---|---|
| G1 | Faster than working through the Fusion MCP | From "build it" to a checked part in less wall time and fewer tokens than the same work done in Fusion |
| G2 | Full robot context from Fusion | Import the whole robot, with motion, materials and part numbers, and keep it current |
| G3 | Audit the robot | Find every clash, tight clearance, rule violation and modelling error that the CAD can show, and say plainly what it cannot show |
| G4 | Engineering conversation | Talk with the user, push back with physics and numbers, ask when unsure, and turn the agreed design into a detailed brief |
| G5 | Hand-off | The approved brief goes to the engine as a fixed contract |
| G6 | Build and verify | Build the part, check every requirement, check it fits the robot and matches the robot's engineering style, then check the physics says it will do its job |
| G7 | Show and edit | Send the user pictures of the part in the robot; edits go through the same process |
| G8 | Back to Fusion | On request, create the part in Fusion with a real, parameter-driven timeline, placed in the robot copy |
| G9 | Light and cheap | Runs on 8 to 16 GB of RAM, no GPU, small install, low token cost per part |

The underlying stack is a means to these ends. Where a technical choice is made below, it is the one that reaches the goals soonest; it can change if measurement says so.

## 3. Principles

1. **Numbers decide, pictures confirm.** Every claim about a part or the robot (a clearance, a mass, a margin) comes from a computed or measured value. Renders are a sanity check and a way to show the user.
2. **The brief is the contract.** What "done" means is written down, with numeric tests, before anything is built. Builders cannot weaken it; only the user can change it.
3. **Checkers are independent.** A checker sees the brief, the part and the robot, never the builder's reasoning. Code computes; models judge only what code cannot.
4. **Say what is unknown.** The CAD is not the robot. Anything the model cannot show (an unmodelled pose, a part that differs on the real robot, an unmeasured material) is reported as unknown, never as fine.
5. **The team's files are sacred.** Jig never edits the team's own Fusion documents. It reads them, and writes only new documents in its own work folder and the robot copy the team chose.
6. **Ask, don't guess.** When a dimension, a load, a deadline or an intent is missing, ask the user before building.
7. **Disagree once, with numbers, then follow the user.** Push back when the physics says a choice is wrong, show the calculation, and if the user still wants it, build it and record the risk.
8. **Text is the source of truth.** Parts, briefs, the robot snapshot and results are files in git. Everything else is a build output.
9. **Works offline after setup, no account needed.** Fusion is needed only to import the robot and to export parts back.

## 4. Users and first use case

First user: an FTC robotics team that designs in Fusion, prints most custom parts on a desktop printer, and already uses Claude Code. Their real work, which this spec is drawn from:

- A planner session (the strongest model) talks with the user, reads team docs, measures the robot, proposes and validates plans, and waits for "go". It then writes a very prescriptive brief and hands the build to a mid-tier builder agent, which models the part in Fusion, runs the listed checks and reports.
- Briefs written that way came back right first time. The failures came earlier: plans with unmeasured numbers, a moving part that rubbed a wall, belts modelled in the wrong shape and printed too tight, a known clash built anyway, a team document trusted over the CAD, checks that skipped hidden parts.
- The slow parts: one Fusion script at a time, about 1 to 60 s per call, one active document so no parallel agents, and large token costs for builders (one two-part build: about 135k tokens and 4 minutes for the builder alone).

Later users: other robotics teams (FRC, VEX), makers and hardware prototypers who design add-on parts for an existing assembly.

Not targeted: industrial design and surfacing, sheet metal, large assemblies over a few thousand parts, CAM, full multibody dynamics.

## 5. What a session looks like

```
You:    Our transfer jams. Balls stall halfway up and the motor slows down.
Jig:    [loads the robot snapshot, runs the transfer part of the audit]
        The six whip shafts overlap fixed parts every turn: 34 mm into the deck,
        45 mm into the back plate, 20 mm into the tiles. That drag is the friction.
        Two questions: how long until your next event, and what can you make in that time?
You:    4 days. Printer and what's on the shelf.
Jig:    Then I'd keep your shafts and swap whips for printed TPU belts with fins on two of
        the six runs. Fins on the D-F run would hit the back plate by 17 mm, so that run
        keeps short whips trimmed to 3 mm clearance. Belt tension at 0.5% short is about
        15 N against 0.51 N·m available at the shaft, so the motor has margin.
You:    Why not belts on all three runs?
Jig:    The D-F run has 36 mm from shaft to back plate. A 16T pulley plus backing is
        17 mm, which leaves 16 mm of fin: too short to carry a 71 mm ball. [sketch]
You:    OK. Go.
Jig:    [writes the brief: 4 parts, 41 numeric tests, approved by you]
        [builder builds 4 parts: 2.1 s]  [part checks: 41/41]
        [fit check, separate agent: no clash at 12 sampled poses of the intake and turret,
         closest moving clearance 4.2 mm, M4 holes on the 8 mm grid like the rest of the robot]
        [physics check: belt tension, pulley hex shear, fin bending at stall: all margins > 2]
        [sends 3 pictures: parts alone, in the robot, close-up of the tightest clearance]
        Built and checked. 2 plates, about 5 h 40 m of printing.
You:    Make the fins 5 mm longer.
Jig:    That drops the clearance at the deck to 0.8 mm, below the 3 mm minimum. I can do
        +2 mm (3.1 mm clearance). Do that?
You:    Yes. Then send it to Fusion.
Jig:    [rebuilds, reruns only affected checks]  [writes 4 Fusion documents with
        timelines and user parameters, places them in the robot copy, compares volume,
        bounding box and faces with the native build: match]
```

## 6. How it works

```
                         Claude Code (chat with the user)
                                    |
            +-----------------------+------------------------+
            |                 PLANNER (strongest model)       |
            |  conversation, physics debate, questions,       |
            |  audit reports, writes and freezes the BRIEF    |
            +-----------------------+------------------------+
                                    | brief (contract)
          +-------------------------+-------------------------+
          |            BUILD AND VERIFY PIPELINE              |
          |  builder -> part checks -> fit & style check ->   |
          |  physics check -> pictures -> user                |
          +-------------------------+-------------------------+
                                    |
   +--------------------------------+---------------------------------+
   |                       JIG ENGINE (local, headless)               |
   |  robot snapshot | part builder | measure | audit | physics calcs |
   |  render | export (3MF, STEP) | Fusion script writer             |
   +-----------+------------------------------------------+-----------+
               |                                          |
         Fusion (via Fusion MCP)                    files in git
   import the robot / export parts back     snapshot, briefs, parts, results
```

The engine is a local command-line tool and MCP server. Agents call it; it returns compact JSON and image files. Fusion is touched only by the import and export steps, through the Fusion MCP.

### 6.1 Robot snapshot (G2)

Fusion's file format is closed, so the import runs inside Fusion: a script run through the Fusion MCP reads the robot and writes a snapshot folder.

What a snapshot holds:

- **Geometry:** each unique component once (BREP or STEP), plus every instance's position. A robot with 900 occurrences of 150 unique parts stores 150 shapes.
- **Structure:** the assembly tree with names, which bodies are hidden in the saved view (hidden is not absent: the deck and turret are often hidden but on the robot), and which components are linked from other documents.
- **Motion:** every joint with type, axis, current value and limits; rigid groups; which parts move together. Joints without limits are flagged.
- **Physical data:** material and mass per body, and Fusion's own volume and centre of mass for cross-checking.
- **Part identity:** vendor part numbers parsed from component names (goBILDA and REV names carry them), so the engine can look up published dimensions in the parts library.
- **Provenance:** the Fusion document, version number and save date of every source document.

Rules:

- **Which robot is current.** Before importing, list the robot documents and their latest versions. The newest save is not always the competition robot; if there are two candidates, ask.
- **Check the import.** Compare volume, bounding box and face count of every unique part with Fusion's values. A mismatch fails the import for that part, with its name.
- **Stay current.** Re-import fetches only components whose document version changed, then reruns the audit on what changed and what touches it.
- **Never edit the source.** The import script is read-only and asserts the active document before it runs.

Memory (G9): the snapshot is loaded lazily. A coarse mesh of every part is enough for pictures and a first-pass clash search (a bounding-volume tree); exact geometry is loaded only for parts within a set distance of the work. Target: the whole robot in under 2 GB.

### 6.2 Audit (G3)

The audit runs on the snapshot and returns a ranked list of findings, each with the evidence (numbers, the parts involved, a picture) and a confidence.

| Check | What it finds |
|---|---|
| Static interference | Bodies that overlap in the current pose, excluding intended contacts (screws in holes, shafts in bearings, press fits) by classification |
| Motion sweeps | Each joint swept through its limits: anything a moving part hits, and the closest approach, against all bodies including hidden ones |
| Combined poses | Mechanisms that can hit each other (intake and transfer, arm and turret) checked at sampled combinations of poses |
| Clearance floor | Every moving part against fixed structure, with a minimum (default 3 mm, 5 mm preferred); both runs of every belt |
| Modelling errors | Shafts not concentric with their bearings, parts floating or interpenetrating their mounts, duplicated bodies, parts at the default material |
| Drivetrain consistency | Belt length against pulley centres and tooth counts, gear meshes, two driven shafts on one toothed belt |
| Rules | Starting size and extension limits measured to hard stops, motor and servo counts against the current season's manual |
| Mass | Total mass, centre of mass, and mass by subsystem |
| Unknowns | Joints with no limits, poses not modelled (for example an intake's deployed angle), parts marked as differing from the real robot |

"Perfectly" is defined as: on a test robot with deliberately planted faults, the audit finds all of them, and on a real robot every finding the team checks turns out to be real (section 12). Anything the CAD cannot show goes in the unknowns list, not in "passed".

### 6.3 The conversation and the brief (G4, G5)

The planner is the strongest available model. It uses the Milestone 0 skills (design process, parts library, printing, mechanisms, rules) and the engine's measure, audit and physics tools.

How it behaves:

- **Measure before stating.** It never states a robot dimension it has not measured in the snapshot, and marks every estimate as an estimate.
- **Argue with physics.** When the user proposes something, the planner checks it with numbers (torque against load, clearance through motion, stiffness, friction, print strength along and across the layers) and says plainly when it will not work, why, and what would. It disagrees once, with the calculation, then follows the user's decision and records the risk.
- **Ask before building.** Deadline, materials and tools on hand, loads, which existing parts the new part meets, what the code does with the mechanism. Missing information is a question, not an assumption.
- **Fewest parts that solve the problem.** Complex options are offered, never the default. Under a week to an event: only printing and parts the team owns.
- **Gate.** Nothing is built until the user says "go" to a stated plan.

The brief, written by the planner when the user says "go", is two files:

- `brief.md`: the human-readable design: purpose, every dimension with its source (measured in the snapshot, vendor drawing, team fit test), coordinate frame, materials, print orientation, how each part mounts, what it must not touch, and what changed from the plan the user saw.
- `brief.json`: the machine-checkable requirements, each with a numeric test and tolerance. Kinds of test: bounding box, volume range, hole positions and sizes, named faces and their normals, points that must be inside or outside the part, interfaces to existing robot parts (these holes must line up with those holes), keep-out zones, minimum clearance through named motions, loads with required safety factors, bed fit, parameters that must drive named features.

The brief is frozen once approved and versioned in git. The builder may not change it; a requirement that cannot be met stops the build and goes back to the planner and the user.

### 6.4 Build and verify pipeline (G5, G6)

Each stage is a separate agent with its own context. Stages exchange files, not conversation.

| Stage | Who | Sees | Does | Passes when |
|---|---|---|---|---|
| 1. Build | Builder (mid-tier model, medium effort) | Brief, parts library, team config | Writes the part files; the engine builds them; runs the brief's part tests; fixes and rebuilds | Every part test in `brief.json` passes |
| 2. Fit and style | Fit checker (mid-tier model, fresh context) | Brief, parts, snapshot | Places the parts in the snapshot and runs: interference, clearance through every motion the brief names plus any the audit links to the area, interface alignment with existing holes, tool access to every screw, and a comparison with the robot's style profile | No clash, every clearance above its floor, every interface within tolerance, style differences either absent or listed with a reason |
| 3. Physics | Engine computes; a small model runs the checklist; the strongest model reviews only failures and borderline margins | Brief (loads, duty), parts, materials, team print settings | Computes the margins the brief asks for: stress at the stated load with printed-material strength across layers, bolt and insert pull-out, shaft and hex shear, belt tension against motor torque, deflection, mass and inertia; then a written judgement on whether the part does its stated job | Every margin meets the brief; the reviewer finds no failure of the concept |
| 4. Present | Planner | All results | Writes a short summary with the key numbers and sends pictures | The user has what they need to say yes, change it, or stop |

**Engineering style profile.** Extracted from the snapshot, so new parts look and bolt on like the team's own: hole grid and pitch (for example an 8 mm goBILDA grid), fastener sizes in use, typical printed wall thickness, materials, how printed parts mount (to channel, to plate, through which holes), fillet and chamfer habits. The fit checker reports differences; the planner decides whether they matter.

**Physics tools.** Version 1 is closed-form engineering calculations with stated assumptions, written as tested code: beam bending and shear, bolt and insert loads, shaft torsion, belt and gear forces, friction, motor curves, inertia and arm torque, printed-part strength with layer direction. Later: simple linear finite-element analysis (for example with CalculiX) for parts that hand calculations cannot cover, run only when the planner asks.

**Loops and limits.** A failed stage sends the builder one specific failure with its numbers. After two failed loops on the same requirement, the pipeline stops and the planner brings it to the user. Every run has a token budget; going over it stops and reports.

**Parallel work.** Checks run in parallel, and independent parts build in parallel, because the engine has no single active document. When several parts must agree (a bracket and the plate it bolts to), the brief declares the shared interface: named mounting points with position, orientation and a keep-out zone. Each builder owns one part and cannot change an interface; the fit check verifies every interface on the combined result.

### 6.5 Pictures and edits (G7)

- Every presented result has at least three pictures: the parts alone with labelled features, the parts in place in the robot with neighbours shown, and a close-up of the tightest clearance or highest-stress spot. Line drawings with labels for anything the user may want to point at ("make H3 bigger").
- Pictures are rendered headlessly on the CPU, sent into the chat, and pushed to the user's phone when they are following remotely.
- An edit is a change to the brief. The planner restates the change, checks it with numbers (as in the fin example in section 5), and on approval the pipeline reruns only the stages the change affects. Before and after pictures are shown side by side.
- An optional read-only 3D viewer in the desktop app's browser pane, with section planes and click-to-copy labels.

### 6.6 Back to Fusion (G8)

On "send it to Fusion", the engine writes a Fusion script for each part and runs it through the Fusion MCP.

- **New documents only,** in the team's work folder, named as the brief says. Every write script first asserts the active document. Never edits the team's own documents or any linked component in place.
- **A real timeline:** user parameters with comments, sketches whose dimensions are bound to those parameters, features with plain names (Wall, Lip, Tab holes), in the same order as the native build, so the team can edit it like their own work.
- **Placed in the robot copy** at the snapshot position, with a rigid joint to the part it mounts on, when the user asks.
- **Self-check:** the script compares volume, bounding box and face count in Fusion with the native build. A mismatch names the first feature where they diverge. Features outside the supported set come across as a STEP body from that point on, and the report says which feature stopped it.
- **Supported in version 1:** sketches (line, arc, circle, rectangle, slot, polygon), extrude, revolve, cut, hole (simple, counterbore, countersink), fillet, chamfer, shell, linear and circular pattern, mirror, combine.

### 6.7 The engine

Requirements on the engine, whatever it is built from:

- **Part format: a declarative feature list** (parameters, then named features in order: sketch, extrude, cut, hole, fillet, pattern...). This is what makes a real Fusion timeline possible (6.6): each feature maps to a Fusion feature. Geometry is referenced by rule (`base.top`, `edges(parallel=Z)`, `faces(cylindrical, r=2.2)`), never by index, and a rule that matches nothing or a different count than last build is an error.
- **Deterministic and cached:** each feature's result is cached by a hash of its inputs; changing one fillet reruns only what follows it.
- **Exact measurement:** distances between bodies, point containment, hole lists, mass properties, minimum wall, section properties, all as JSON.
- **Headless rendering** on the CPU, no GPU.
- **Exports:** 3MF and STL for printing, STEP, and the Fusion script.

Stack choice for version 1: Python over the OpenCascade geometry kernel (through build123d or CadQuery), because it installs with one command, needs no compiler, and is the fastest way to reach the goals. A compiled core is a later option only if measurement shows the Python layer misses the speed targets. Writing a geometry kernel is a non-goal.

Before building our own, evaluate text-to-cad (MIT, build123d-based, already has assemblies, joints, a viewer and manufacturing checks) as a base to extend; its gaps are Fusion import, Fusion timeline export, and the brief and verification pipeline.

### 6.8 Shipping in Claude Code

One plugin:

- **Engine** as a command-line tool and MCP server (`snapshot`, `audit`, `build`, `check`, `measure`, `physics`, `render`, `export`).
- **Skills:** the Milestone 0 FTC skills (design process, parts library, printing, mechanisms, rules), plus the brief format, the audit procedure and each pipeline stage's checklist.
- **Agents:** planner, builder, fit checker, physics checker, reviewer; each with a default model tier the user can change.
- **Team config** (`jig-team.json`): Fusion project, work folder, robot documents and copy, never-edit list, printer and bed, materials, fit-test results, lessons log.
- **Commands:** import robot, audit, new part, show, send to Fusion.

## 7. Safety rules (always on)

- Never edit, save or close the team's own Fusion documents or a linked component in place. Write only new documents in the work folder and, on request, into the robot copy.
- Ask before any Fusion read or write the user has not already approved in the conversation; never save a Fusion document without approval.
- Every Fusion script asserts the active document first. Only one Fusion script runs at a time.
- Never change an approved decision silently (shape, orientation, material, plate layout, bore type, part count).
- A known clash is a blocker until fixed or the user explicitly says to build anyway with that clash named.
- Team data stays private: nothing from the team's files goes to outside services.

## 8. Version 1 scope

In: robot snapshot import with motion and materials; the audit (section 6.2); the planner, brief and four-stage pipeline; closed-form physics checks; part features listed in 6.6; 3MF, STL, STEP export; Fusion timeline export with parameters and placement in the robot copy; pictures; multi-part briefs with shared interfaces; FTC parts library and skills.

After version 1: finite-element analysis, sweep, loft, draft, splines, threads, sketch constraints, drawings with title blocks, Fusion timeline import (turning the team's existing Fusion parts into editable Jig parts), other CAD targets (Onshape first, since many teams use it), other robot leagues' rule sets.

## 9. Non-goals

Manual geometry editing. Writing a geometry kernel. Freeform surfacing. Sheet metal. CAM. Real-time collaborative editing. Reading `.f3d` files without Fusion. Full robot dynamics simulation.

## 10. Performance and cost targets (G1, G9)

To be confirmed by measurement. Reference machine: a laptop with 8 GB of RAM and no discrete GPU.

| Measure | Target | Baseline to beat |
|---|---|---|
| "Go" to a checked part with pictures, typical bracket | under 5 minutes | Same brief built and checked through the Fusion MCP, timed |
| Builder and checker tokens per typical part | half the Fusion-MCP baseline or less | The real two-part build: about 135k builder tokens |
| Rebuild after one parameter change | under 1 s | One Fusion MCP call |
| Full static audit of a 1,000-occurrence robot | under 2 minutes | none (not practical in Fusion today) |
| Motion audit, all joints | under 10 minutes | none |
| Snapshot load | under 10 s | |
| Peak memory with the whole robot loaded | under 4 GB (whole process) | |
| Three-view picture set | under 2 s | Fusion screenshots, one call each |
| Install size | under 1 GB including the geometry kernel | |
| Fusion export of a 20-feature part, including self-check | under 60 s | |

## 11. Model tiers and cost

| Role | Default tier | Why |
|---|---|---|
| Planner | Strongest model | Conversation, physics judgement and the brief are where designs go wrong |
| Builder | Mid-tier, medium effort | Executing an exact brief; proven in practice |
| Fit checker | Mid-tier, fresh context | Spatial reasoning over measured results |
| Physics checklist | Small model | Runs computed checks and compares them with the brief |
| Physics review | Strongest model, only on failures or margins near the limit | Concept-level judgement is hard; spend it only where needed |

Cost levers: engine tools return short JSON instead of long text; pictures only when they help; checks rerun only where an edit reaches; a token budget per run.

## 12. How we know it works

Each goal has a test. All run on every change to the skills, agents or engine.

| Goal | Test | Pass |
|---|---|---|
| G1 | The benchmark's build cases, run through Jig and through the Fusion MCP | Jig is faster and cheaper on every case and no less correct |
| G2 | Import the test robot and a real team robot | Every part's volume and bounding box match Fusion; joints and limits present; re-import after one change takes under a minute |
| G3 | A test robot with planted faults (a shaft off its bearings, a hidden deck a moving part hits, a belt run 1 mm from a channel, a whip through the tiles, a wrong motor count, a stale team note) | All found, each with correct numbers; on a real robot, every finding the team checks is real |
| G4 | The benchmark's planning cases (diagnosis, push-back, catching planted plan errors, asking for missing information) | Beats plain Claude with the Fusion MCP on every case |
| G5, G6 | Briefs with planted defects in the built part (a hole off the grid, a fin that hits the deck at one pose, a hex too thin to carry the torque) | Each caught by the right stage |
| G7 | Edit cases (lengthen a fin, move a hole, change material) | Edit restated with its consequences, only affected checks rerun, before and after pictures sent |
| G8 | Export suite: every benchmark part exported | Volume within 0.01%, identical bounding box and face count, parameters drive the named features |
| G9 | Measure on an 8 GB machine | Section 10 targets met |
| Real world | A team prints and mounts a Jig part on their robot | It fits and works without rework |

The benchmark lives in `bench/`. Its cases come from real team sessions, anonymised. External reference: CADGenBench, for general part generation.

## 13. Roadmap

Ordered so that each step is useful on its own and the riskiest engine work comes last. Sizes are rough.

**Milestone 0: FTC skills on the Fusion MCP (in progress).** Design process, parts library, printing, mechanisms and rules skills, and the benchmark. Parts are still built in Fusion. Exit: the skills clearly beat plain Claude on the benchmark, and a team prints and mounts a part designed with them. Also record Fusion MCP timings and token costs as the baseline for G1.

**Milestone 1: robot snapshot and audit (G2, G3, G9; 3 to 4 weeks).** The import script, the snapshot format, lazy loading, the audit, pictures. Read-only: nothing is built yet. Build the test robot with planted faults. Exit: the test robot's faults are all found, a real robot imports and audits under the memory and time targets, and the team confirms the findings.

**Milestone 2: brief and verification pipeline (G4, G5, G6; 3 to 4 weeks).** Brief format, the four-stage pipeline, fit and style checks and physics calculations running on the snapshot. Parts are still built in Fusion by the builder (as today) and pulled into the snapshot for checking, so the pipeline is proven before the native builder exists. Exit: the pipeline catches every planted defect, and the planning cases improve over Milestone 0.

**Milestone 3: native building, pictures and edits (G1, G6, G7; 4 to 6 weeks).** Part format, builder, cache, exact measurement, headless rendering, edit loop, parallel parts with shared interfaces. Exit: build cases are faster and cheaper than the Fusion baseline with no loss in correctness.

**Milestone 4: back to Fusion (G8; 3 to 4 weeks).** Fusion script writer with parameter-bound sketches, placement in the robot copy, self-check. Exit: export suite passes for every version 1 feature.

**Milestone 5: product (2 to 3 weeks).** One-command install, prebuilt packages for macOS, Windows and Linux, docs, the viewer. Exit: another team installs it and gets a checked part from their own robot in under an hour of setup.

**Later:** finite-element analysis, Fusion timeline import, Onshape, other leagues.

## 14. Risks

| Risk | Likelihood | Mitigation |
|---|---|---|
| The import misses something that matters (hidden parts, missing joints, the deployed pose) and the audit is confidently wrong | High | Import check against Fusion's numbers, hidden parts included by default, an unknowns list, the planted-fault test robot |
| Agents agree with each other instead of checking | High | Code computes the numbers; checkers never see the builder's reasoning; planted defects prove each stage catches what it should |
| Physics checks give false confidence on printed parts (layer strength, creep, real loads unknown) | High | Strength across layers by default, stated assumptions next to every margin, loads come from the brief and the user, borderline margins go to the strongest model and the user |
| Native geometry and Fusion disagree on a feature | High at the edges of the feature set | Self-check on every export, documented supported set, STEP fallback for the rest |
| Token costs climb with many agents | Medium | Budgets per run, short JSON, small models for checklists, checks rerun only where needed |
| The geometry kernel fails on valid input (fillets, booleans) | Certain, occasionally | Detect and report clearly; the builder tries another construction |
| The model writes the part format badly | Medium | Small regular syntax, a reference skill, clear error messages, benchmarked against build123d |
| Fusion or Zoo closes the gap | Medium | Stay open, local, multi-CAD and robot-specific |
| Scope creep toward a general CAD system | High | Goals table, non-goals, version 1 scope |

## 15. Open decisions

1. **Base:** extend text-to-cad or build the engine fresh on build123d/CadQuery. Decide at the start of Milestone 3 after a one-week trial.
2. **Part format syntax:** settle at the start of Milestone 3, tested by having a fresh agent write the benchmark parts in it and in build123d.
3. **Snapshot geometry format:** BREP per unique part (exact, fast to load) or STEP (portable). Decide in Milestone 1 by measuring load time and size on a real robot.
4. **Physics depth:** whether closed-form checks are enough for version 1 or a light finite-element tool is needed. Decide from Milestone 2's planted-defect results.
5. **Decided:** name Jig; MIT licence; Fusion first; robotics teams first; assemblies, agent teams and Fusion import in version 1.

## 16. Others in this space

| Project | What it is | What Jig adds |
|---|---|---|
| Autodesk Fusion MCP and Fusion Compute MCP | Official agent access to Fusion | Robot audit, a checked build pipeline, parallel agents, no single active document, lower cost per part |
| Zoo (Design Studio, KCL, Zookeeper) | Agent plus GUI on a hosted geometry engine | Local and open, imports your Fusion robot, exports a real Fusion timeline |
| text-to-cad (MIT) | Agent plugin: build123d models, assemblies with joints, viewer, manufacturing checks | Fusion import and timeline export, the brief contract, independent fit and physics checks, robot knowledge |
| build123d-mcp | MCP server around build123d with render and measure | The whole pipeline above the geometry |
| CadQuery, build123d, OpenSCAD | Code-CAD libraries | They are libraries; Jig is the engineering process on top |
| Generic Fusion skills and community MCP servers | Tools to drive Fusion | No design process, audit, verification or robot knowledge |

## 17. References

- [Autodesk: Fusion MCPs overview](https://help.autodesk.com/cloudhelp/ENU/Fusion-MCP/files/FMCP-OVERVIEW.htm)
- [Autodesk: Fusion Compute MCP](https://www.autodesk.com/products/fusion-360/blog/fusion-compute-mcp/)
- [Zoo: Zookeeper conversational CAD agent](https://docs.zoo.dev/research/zookeeper)
- [build123d-mcp](https://github.com/pzfreo/build123d-mcp)
- [CADGenBench](https://github.com/huggingface/cadgenbench)
- [CalculiX](http://www.calculix.de/)
