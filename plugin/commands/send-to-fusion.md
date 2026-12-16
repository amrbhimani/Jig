---
disable-model-invocation: true
description: Send checked Jig parts back to Fusion as new documents with a real timeline and user parameters, in the team's work folder, and compare them with the native build
argument-hint: "[brief folder or job name; empty = the most recent passed brief]"
---

Send parts to Fusion (spec 6.6, 7). Load the `ftc-cad` skill ("Fusion steps" and `references/fusion-api-gotchas.md`) first.

Brief: $ARGUMENTS

Safety rules that apply (the hooks enforce the starred ones):

- Only parts whose brief is frozen and whose run passed every stage (`run/summary.json` `status: pass`), or that the user explicitly accepted with the failures named.
- Ask before every Fusion write, naming the document it will create and the folder. * A write script must assert the active document and carry the work-folder guard, or it is refused; * Claude Code asks you to approve each write.
- * Writes only new documents in the team's work folder; never edits, saves or closes the team's own documents or a linked component; * never touches paths in `never_edit` or `robot_originals`.
- * One Fusion script at a time; * subagents never call Fusion. Ask the user not to click in Fusion during the export.
- Never save a document the user did not approve.

Steps:

1. Read `jig-team.json` and the brief's `run/summary.json`. List the parts, the Fusion documents that will be created (names from the brief), and the folder; ask for approval.
2. For each part, one at a time: write the script with `fusion_script` (part file, the brief's params, folder and document name), read the script's guard lines to confirm it asserts the active hub, project and document and saves only into the work folder, then run it through the Fusion MCP. Save its printed JSON next to the part as `run/fusion/<part>.txt`.
3. `fusion_compare` the part with that output: volume, bounding box and face count after every feature. A mismatch names the first feature where Fusion and the native build diverge; report it, and do not place a part that mismatches.
4. If the user asked for placement in the robot copy: ask again (it writes into the copy, never into an original or a linked component), then place it at the brief's placement with a rigid joint to the part it mounts on.
5. Report: documents created (name, folder), parameters and their comments, compare results, anything that came across as a STEP body and the feature that stopped it.

If the engine's script writer refuses the team's folder (it saves only to the folders its local config allows), stop and tell the user; do not hand-write a script that saves elsewhere.
