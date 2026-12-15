# Brief: headless engine, Milestone 1 (draft for approval)

Status: SUPERSEDED on 2026-12-15 by SPEC draft 3, where Milestone 1 is the robot snapshot and audit. Kept only for its toolchain notes; do not run.

## Goal

Do Milestone 1 of `docs/SPEC.md` (section 11): prove or kill the four big risks of the headless engine before any product code is written. The result is a go or no-go on each risk, backed by measured numbers. Code is kept only if it earns it.

Read `docs/SPEC.md` in full first, especially sections 3, 6, 9, 11 and 12.

## What to build and measure

1. **Kernel: Rust calls OpenCascade.**
   - Write a thin binding layer we own (cxx or bindgen over a small C++ shim), covering only: box, cylinder, sketch-to-face, extrude, boolean cut and union, fillet, chamfer, tessellate, volume, bounding box, and STEP and STL export.
   - Use it to build the spec's motor bracket: plate, slots, mirror, fillet.
   - Record cold and warm build times, the time per operation, binary size, and how long the first build of OpenCascade took.
   - Treat opencascade-rs, cadrum and chijin as references only, not dependencies.
2. **Render: a headless PNG with no GPU.**
   - Make a contact sheet: isometric plus front, top and right, 1024 px, from the tessellated part.
   - Draw feature edges as lines.
   - Make an SVG line drawing of the same views.
   - Check that it runs with no GPU, show the image inside this Claude Code session, and record the time it takes.
3. **Format: can Claude write it?**
   - Write a parser for the smallest subset of the section 6.1 syntax that builds the bracket: `param`, `sketch` (rect, circle, slot), `extrude`, `cut`, `hole`, `fillet`, `mirror`, `assert`.
   - It produces the model graph, which the kernel then builds.
   - Name-based selectors as in section 6.3: `top`, `bottom`, `sides`, `edges(parallel=Z)`. A selector that matches nothing is an error.
   - Feature caching by hash (section 6.2): show that changing one fillet radius reruns only the fillet.
   - Then the test itself: a fresh subagent with only a one-page format reference writes 5 parts from the FTC benchmark (motor plate, REX pulley blank, spacer, bracket, fence wall). Record how many build on the first try, and the errors.
   - Do the same 5 parts in build123d (Python) as the comparison.
4. **Agent teams: two parts that must agree.**
   - In a throwaway git repo in the scratchpad (not the Jig repo), set up an assembly file with one shared interface: a mounting face with 4 × M4 holes and a keep-out box.
   - Two worker subagents each design one mating part, each in its own git worktree.
   - Merge both, then run the gate: build, interference check and interface conformance.
   - Plant one conflict (one worker moves a hole) and show that the gate catches it.
   - Include a checker step: a third agent, which only reads, checks each part's material and print rules: mass for its material, minimum wall, bed fit and overhangs.

## Out of scope for this session

- Fusion import and export, because the Fusion MCP is down.
- The viewer, the MCP server and packaging.
- Anything in `plugin/`, `bench/` or `docs/SPEC.md`. Suggest spec changes in the report instead.

## Where

- Code goes in `engine/`, a Cargo workspace in the Jig repo, with the throwaway files kept separate from anything worth keeping.
- The report goes in `engine/SPIKE-REPORT.md`.
- Commit nothing, and don't create branches in the Jig repo.

## Toolchain

The Mac has no Rust, CMake or OpenCascade, and only **8.5 GB of disk is free**.

- Install rustup (stable), CMake, and OpenCascade 7.9 with Homebrew.
- Check free space before each install, and stop and report if it would leave less than 3 GB.
- Don't build OpenCascade from source unless Homebrew fails, and ask first.
- Pin every version you use and record it in the report.

## Rules

- No network needed at build or run time once dependencies are installed.
- Measure, don't guess. Every claim in the report has a number or a command output behind it.
- If something blocks you twice, stop, write down what blocked you, and move on to the next risk.

## Report back (in `engine/SPIKE-REPORT.md` and as your final message)

1. A table of each measured number next to its section 9 target.
2. For each of the four risks: GO, NO-GO or UNCLEAR, with the evidence.
3. The format result: own format versus build123d, first-try build rate and the kinds of errors.
4. What broke, and how you got around it.
5. A recommendation on the two open decisions in section 13: the kernel and the format.
6. A list of the files written, and the versions installed.
