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
2. **Which robot is current.** With the user's OK, list the candidates read-only: `fusion_candidates_script -o <file>` writes a read-only listing script (no document needed; about 38 s per run because one Fusion call times out near 60 s; run it again until it says complete). It writes `robots/candidates.json` beside `jig-team.json`: the robot originals and the copy with their latest versions and save dates. The newest save is not always the competition robot; if there are two candidates, or an original is newer than the copy, ask which one.
3. **Import.**
   - Ask the user to open the chosen robot document. Write the script: `fusion_import_script -o <file> --doc-name "<the name the user confirmed>" --out <team folder>/robots/<document>-v<version>` (add `--project` and `--folder` when known, since documents in different folders can share a name; on a re-import add `--previous <the current jig.snapshot folder>` so unchanged parts are copied, not exported). The script refuses any other active document and a document with unsaved changes.
   - Run it through the Fusion MCP with `readOnly: true`, one call at a time, and run it again until its `JIG_IMPORT` line says `remaining 0` (40 s of export per run).
   - **Hidden parts.** STEP export leaves hidden parts out, so the read pass exports them as triangle meshes (the default, still read-only). Say which parts came in as meshes: their volumes and distances are good to the mesh deviation, not exact. The exact hidden pass (`--hidden-pass`) is **not** for the team's own document: the engine allows it only in a sandbox or on the robot copy (`fusion.robot_copy`). It copies the hidden bodies into a temporary component, exports them, then raises a deliberate error so Fusion undoes the change, and closes the document without saving. Offer it only for the copy, explain that, and run it only on the user's yes (the hook asks too).
   - On a re-import, `fusion_import_changes <previous> <current>` lists what changed: report it before the audit.
4. **Check the import**: `snapshot_prepare` (it converts the script's `fusion/scan.json` into the snapshot), then `snapshot_verify` (volume, bounding box and face count of every part against Fusion's values). `ok: false`, a mismatch or an `unchecked` part ("file missing": no geometry came across) fails that part: list it by name, and do not audit as if the import were complete. `snapshot_info` says `stage: ready` even then, so go by `snapshot_verify`. Then `snapshot_info`: counts, joints, joints without limits, parts at the default material.
5. **Audit**: run `/jig:audit` on the new snapshot and report; on a re-import pass `since` with the previous snapshot.
6. Tell the user where the snapshot is, which document and version it came from, and that it is git-ignored if it lives in their public repository. `jig.snapshot` in `jig-team.json` still names the old folder: ask before pointing it at the new one, and change only that key.
