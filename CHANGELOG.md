# Changelog

What changed in each version of Jig, newest first. Dates are when the work landed on `main`.
The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/); versions follow
[semantic versioning](https://semver.org/) (while the version starts with 0, any release may
change how things work).

## [Unreleased]

Nothing has been released yet. The first release is planned as 0.1.0 and will contain everything
below; at release time this heading becomes `## [0.1.0] - <date>` (docs/guide/releasing.md).

### Added: the parts library (2026-12-16)
- `jig.parts`: published dimensions of 129 goBILDA and REV part numbers, each with its vendor
  source; `jig parts lookup` and `jig parts check SNAPSHOT`, which compares each bought part's size
  (and mass, where published) with the library. Unknown part numbers are reported, never passed.

### Added: the Claude Code plugin and Fusion placement (2026-12-16)
- The `jig` plugin and its marketplace: commands `/jig:import-robot`, `/jig:audit`,
  `/jig:new-part`, `/jig:show` and `/jig:send-to-fusion`; planner, builder and checker agents;
  safety hooks; team config `jig-team.json` version 2.
- Fusion writes go to the team's work folder from `jig-team.json`; placing parts in the robot
  copy (`jig fusion-place-script` and its compare and verify commands).

### Added: installing, releasing and docs (2026-12-16)
- Install from the repository with `uv tool install` or `uvx`, a wheel and sdist built with
  `uv build`, and tests run against the installed wheel (`scripts/test_wheel.py`).
- The engine is distributed as `jig-cad` (the name `jig` on PyPI is taken); the command and
  package are still `jig`. Decision 011.
- Install-size check on macOS, Linux and Windows in CI, failing above 1 GB
  (`scripts/install_size.py`).
- Release workflow for version tags: build once, test the wheel on three systems, GitHub release,
  optional PyPI trusted publishing. Not yet run.
- One version for the engine, `jig --version`, the plugin and the marketplace
  (`scripts/version.py`), checked in CI.
- `scripts/jig_doctor.py`: checks a computer can run Jig and says what to fix.
- A print-time estimate for a plate in `jig plate`, with its method and error band.
- The user guide in `docs/guide/`, a command reference generated from the program's help (checked
  in CI), contributing notes, issue templates, and a privacy check for tracked files.
- Decision records 010 (text-to-cad was not evaluated) and 011 (distribution name); decision 003
  accepted for version 1 with one case open; `docs/spec-errata.md`.

### Added: the engine (2026-12-15)
- Part format (a YAML feature list that maps one-to-one to a Fusion timeline), native builder on
  build123d and OpenCascade, and a per-feature cache.
- Exact measurement: volume, box, mass properties, holes numbered by position, thinnest wall,
  distances, sections.
- Fusion script writer: parts rebuilt in Fusion with user parameters and a feature-by-feature
  self-check; 8 example parts match Fusion.
- Robot import from Fusion (read pass, hidden-part pass, re-import of changed parts only), the
  snapshot format with a lazy loader, and overlays of new parts.
- A synthetic test robot with 13 planted faults and its ground truth, buildable in Fusion.
- The robot audit: interference, motion sweeps, combined poses, clearance floor, modelling errors,
  drivetrain, FTC 2026-2027 rules, mass, and unknowns; 13 of 13 planted faults found.
- The brief contract (20 requirement kinds, sources, approval by freezing, diffs) and the
  verification pipeline: part, fit and style (on the real audit), physics, pictures, and edits that
  rerun only the checks they reach.
- 39 closed-form physics calculations with sourced material, fastener, belt, gear, bearing and motor
  data.
- Headless pictures (shaded views, labelled line drawings, close-ups, contact sheets), print-plate
  export, STEP, STL, 3MF and BREP export, and a self-contained HTML 3D viewer.
- The MCP server (`jig mcp`) offering every command as a tool with the kernel kept loaded.
- The part-format skill and its trial (30 of 30 parts right first try), Milestone 0 FTC skills and
  benchmark, CI on macOS, Linux and Windows.

### Changed
- Licence changed from AGPL-3.0 to MIT (2026-12-10). The repository was started on 2026-12-06.
