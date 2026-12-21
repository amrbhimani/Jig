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
   - **Hidden parts.** STEP export leaves hidden parts out, so the read pass already writes each hidden part as a triangle mesh, within 0.02 mm of its surface. This is read-only and is the default (`--hidden-parts mesh`). Tell the user those parts have no exact holes or faces, and that `snapshot_verify` lists them as approximate, and that the audit marks sizes measured on them `approximate`. The exact hidden pass (`--hidden-pass`) changes the document: it unhides, exports, then rolls back. It runs only on a document in the Jig work folder: the robot copy named in `jig-team.json`, or the sandbox. In Fusion it refuses any other document, including the team's own robot, before changing anything, and leaves it open. It needs `jig-team.json` (or `jig-local.json`) and refuses to start while any open document has unsaved changes. It ends with a deliberate JIG_ROLLBACK error and closes the document without saving, so the user reopens it to carry on. Offer it only for the robot copy, explain it first, and run it only on the user's yes (the hook asks too). On the team's own robot, keep the meshes.
   - On a re-import, `fusion_import_changes <previous> <current>` lists what changed: report it before the audit.
4. **Check the import**: `snapshot_prepare` (it converts the script's `fusion/scan.json` into the snapshot). If it fails with `no_geometry` (stage `incomplete`), the import script has not exported the parts yet: run it again (`readOnly: true`) until its `JIG_IMPORT` line says `remaining 0`, then prepare again. A `without_geometry` count above 0, in prepare's reply or in `snapshot_info`, means those parts have no geometry and are missing from the audit: name them to the user and do not call the import done. If it fails with `snapshot_in_use` (Windows: another program has the snapshot's files open), ask the user to close the Jig viewer or other Jig process that uses it, then prepare again; nothing was lost.
   - **Field components.** If prepare's reply has `field.marked`, Jig has marked those occurrences as field components (floor tiles and field elements, not the robot), and the audit leaves them out of the robot's size, mass and rule checks. Tell the user each one by name with the rule that fired (from `field.say`), and ask once: are these the field, not the robot? On yes, carry on; they stay marked. On no for any of them, run `snapshot_field` with `remove` set to that name (a base name like `Field Tile (24 in)` covers every instance). If the CAD has field parts that were not proposed, `snapshot_field` with `add` marks them. If `field.marked` is empty and the robot sits on tiles in the CAD, ask the user which parts are the field. `snapshot_info` lists the field (`field`, `not_field`). A re-import keeps these choices (team.json), and prepare never proposes again once the user has decided.
   - Then `snapshot_verify` (volume, bounding box and face count of every part against Fusion's values): `ok: false`, a mismatch or an `unchecked` part fails that part; list it by name. Then `snapshot_info`: counts, joints, joints without limits, parts at the default material.
5. **Audit**: run `/jig:audit` on the new snapshot and report; on a re-import pass `since` with the previous snapshot. If the audit was cut off by its deadline, the import is still good: say so, and report the audit as incomplete.
6. Tell the user where the snapshot is, which document and version it came from, and that it is git-ignored if it lives in their public repository. `jig.snapshot` in `jig-team.json` still names the old folder: ask before pointing it at the new one, and change only that key.
