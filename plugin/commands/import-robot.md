---
disable-model-invocation: true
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
2. **Which robot is current.** With the user's OK, list the candidates read-only. With a newer engine: `fusion_candidates_script` writes a read-only listing script (resumable, about 38 s per run because one Fusion call times out near 60 s; run it again until it reports done; it writes `robots/candidates.json`). Otherwise: a read-only script (`readOnly: true`) that starts with `fcad.expect_doc()` and prints `fcad.robot_versions()`. Either way you get the robot originals and the copy with their latest versions and save dates. The newest save is not always the competition robot; if there are two candidates, or an original is newer than the copy, ask which one.
3. **Import.** Check the engine has the Fusion import tool (an MCP tool named `fusion_import_script`; `jig --help` lists `fusion-import-script`). If it does not, stop: tell the user this engine version cannot import yet and that the audit can still run on an existing snapshot or the test robot (`testrobot_make`). If it does (written against the engine's help, **not yet rehearsed**):
   - Ask the user to open the chosen robot document. Write the script with `fusion_import_script --doc-name "<the name the user confirmed>"` (add `--project` when known; `--previous <last import>` on a re-import so unchanged parts are copied, not exported). The script refuses any other active document and a document with unsaved changes.
   - Run it through the Fusion MCP read-only, one call at a time, and run it again until it reports done (40 s of export per run).
   - **Hidden parts.** STEP export leaves hidden parts out. If the read pass reports hidden parts, explain the hidden pass before running it: it is the one script that is not read-only; it copies the hidden bodies into a temporary component, exports them, then raises a deliberate error so Fusion undoes the change; it never saves. Afterwards Fusion still marks the document as modified, so the user must close it **without saving** and reopen it. Run it (`--hidden-pass`) only on the user's yes; the hook asks too.
   - On a re-import, `fusion_import_changes <previous> <current>` lists what changed: report it before the audit.
4. **Check the import**: `snapshot_prepare`, then `snapshot_verify` (volume, bounding box and face count of every part against Fusion's values). A mismatch fails that part: list it by name. Then `snapshot_info`: counts, joints, joints without limits, parts at the default material.
5. **Audit**: run `/jig:audit` on the new snapshot and report.
6. Tell the user where the snapshot is, which document and version it came from, and that it is git-ignored if it lives in their public repository.
