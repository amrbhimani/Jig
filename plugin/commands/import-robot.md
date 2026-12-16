---
description: Import the team's robot from Fusion into a Jig snapshot (read-only on the team's files), check the import, and run the audit
argument-hint: "[robot document name, if you know it]"
---

Import the robot (spec 6.1, 7). This command reads the team's Fusion files and writes only a snapshot folder on this computer. Load the `ftc-cad` skill (its "Fusion steps" section and `references/fusion-api-gotchas.md`) before the first Fusion call.

Robot: $ARGUMENTS

Safety rules that apply (the hooks enforce the starred ones):

- Ask before any Fusion read the user has not approved in this conversation; say what will be read and that nothing will be saved.
- * Every Fusion script asserts the active document first; * one Fusion script at a time; * subagents never call Fusion.
- Never edit, save or close the team's own documents. The import is read-only; a pass that must unhide parts runs in a temporary state, never saves, and only after the user agrees.
- Nothing from the team's files goes to outside services or into a public repository.

Steps:

1. Read `jig-team.json` (no file: set it up first, `ftc-cad` `references/team-config.md`). Snapshot folder: `jig.snapshot`.
2. **Which robot is current.** With the user's OK, run a read-only script (`readOnly: true`) that starts with `fcad.expect_doc()` and prints `fcad.robot_versions()`: the robot originals and the copy with their latest versions and save dates. The newest save is not always the competition robot; if there are two candidates, or an original is newer than the copy, ask which one.
3. **Import.** Check the engine has the Fusion import tool (an MCP tool named `fusion_import_script`; `jig --help` lists `fusion-import-script`). If it does not, stop: tell the user this engine version cannot import yet and that the audit can still run on an existing snapshot or the test robot (`testrobot_make`). If it does: ask the user to open the chosen robot document, write the import script with the document name the user confirmed, and run it read-only through the Fusion MCP, one call at a time, resuming until it reports done.
4. **Check the import**: `snapshot_prepare`, then `snapshot_verify` (volume, bounding box and face count of every part against Fusion's values). A mismatch fails that part: list it by name. Then `snapshot_info`: counts, joints, joints without limits, parts at the default material.
5. **Audit**: run `/jig:audit` on the new snapshot and report.
6. Tell the user where the snapshot is, which document and version it came from, and that it is git-ignored if it lives in their public repository.
