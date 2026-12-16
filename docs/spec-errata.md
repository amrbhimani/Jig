# Where `docs/SPEC.md` is out of date

`docs/SPEC.md` is the owner's document and is not edited by build sessions. This list says where it
no longer matches the repository, so the owner can fix it in one pass. Checked against `main` on
2026-12-16.

| Spec place | What it says | What is true now | Source |
|---|---|---|---|
| Header ("Status") | "Nothing in the headless part is built yet; the Milestone 0 skills exist as drafts." | The engine is built and tested: part format and builder, measurement, Fusion export and import, snapshot, test robot, audit, pipeline, physics, pictures, viewer, MCP server. | `docs/STATUS.md`, `engine/src/jig/` |
| Section 5, the example session | "Belt tension at 0.5% short is about 15 N" | Sourced TPU 95A data gives 1.4 to 5.0 N for 0.5 % short on a 30 mm² belt section; 15 N would need a modulus of about 100 MPa. The physics module reports the sourced range. | `docs/modules/physics.md`, `engine/src/jig/physics/data/tpu.json` |
| Section 6.7, last paragraph; section 15.1 | Evaluate text-to-cad first; decide the base after a one-week trial | Not evaluated; the engine was built fresh on build123d. | `docs/decisions/010-text-to-cad.md` |
| Section 15.2 | Part format syntax: open | Decided: the YAML feature list. | `docs/decisions/001-part-format.md`, `005-part-format-trial.md` |
| Section 15.3 | Snapshot geometry format: open | Decided: STEP as it arrives, with an exact BREP cache. | `docs/decisions/004-snapshot-geometry.md` |
| Section 15.4 | Physics depth: open | Closed form accepted for version 1; the stress-concentration bracket case is still open. | `docs/decisions/003-physics-depth.md` |
| Section 6.8 | Team config is `jig-team.json` | The plugin reads `jig-team.json` (format version 2), and so do the engine's part-export and placement writers (`fusion` section: project, work folder, never-edit). Two differences remain: a `jig-local.json` that names a sandbox overrides the team target, and the robot import scripts still need `jig-local.json`. | `engine/src/jig/fusion/target.py`, `engine/src/jig/fusion/cli.py`, plugin `ftc-cad` skill |
| Section 10, install size | "under 1 GB including the geometry kernel", to be measured | Measured: about 620 MB environment plus 71 MB Python on macOS. A CI job checks it on all three systems (written; not yet run by GitHub). | `docs/guide/limits.md`, `scripts/install_size.py` |
| Section 13, Milestone 5 | "prebuilt packages for macOS, Windows and Linux" | The engine is pure Python: one wheel (`py3-none-any`) serves all three; the kernel comes as per-system wheels from PyPI. | `docs/decisions/011-distribution-name.md`, `.github/workflows/release.yml` |
