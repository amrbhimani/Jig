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
- * Writes only new documents in the team's work folder and, for placement, the robot copy; never edits, saves or closes the team's own documents or a linked component; * never touches paths in `never_edit` or `robot_originals`.
- * One Fusion script at a time; * subagents never call Fusion. Ask the user not to click in Fusion during the export.
- Never save a document the user did not approve.

Steps:

1. Read `jig-team.json` and the brief's `run/summary.json`. `status: pass` (or the failures, or the `review` items, the user accepted by name) is required. List the parts, the folder, and that each becomes a new document named by the engine (`Jig - <part name> - <id>`; the id comes from the part file's features and params, so an unchanged part keeps it); ask for approval. How the id is made changed once in December 2026, so an unchanged part exported before that gets a new id if it is exported again: say that the new document is the same part under a new name, and leave the old one alone. Placement still finds the old export's record, so there is no need to export again just for that.
2. For each part, one at a time:
   - Make the folder `run/fusion/` first (the engine refuses `-o` into a missing folder: `output_folder_missing`).
   - `fusion_script <part.yaml> -o run/fusion/<part>.py` (add `--folder <work subfolder>` if not the first one). It also writes the export record `run/fusion/<part>.export.json` beside the script: the build and the document name the script will use. The part file already holds the brief's params.
   - From the reply, say which file decided the target (`config.decided_by`, `why`) and the document and folder. Read the script's guard lines to confirm it asserts the active hub, project and document and saves only into the work folder.
   - Run it through the Fusion MCP (the hook asks you to approve each write). Save its printed output as `run/fusion/<part>.txt`, beside its script: the compare finds the export record by that name.
3. `fusion_compare <part.yaml> run/fusion/<part>.txt`: volume, bounding box and face count after every feature. `first_divergence` names the first feature where Fusion and the native build differ; report it, and do not place a part that mismatches. It also writes the name Fusion saved the document under into the export record (`name (2)` when the folder already held one), so placement finds the document that was actually saved.
4. **Placement in the robot copy**, only if the user asked, and ask again (it writes into the copy, never into an original or a linked component):
   - It needs a snapshot of the copy itself (`fusion.robot_copy`), so the occurrence ids match: import the copy read-only as `/jig:import-robot` does, into its own folder. The team makes the copy; Jig makes one only in a sandbox.
   - `fusion_place_script <brief.json> --snapshot <copy snapshot> -o run/fusion/place.py` writes the script and `place.expect.json`. With `-o` in `run/fusion` it reads each part's document from the export records there; no `--doc` is needed. Report each part's `document_from`. If it says there is no export record while `run/fusion/<part>.export.json` exists for that part, stop and report it to the user as an engine fault (the engine did not match the record to the build). Only then write the script again with `--doc <part id>=<the record's saved_document>`, and say that you did. If a part has no record, check that it was exported in this run. A `two_documents` refusal means one build has two records with different names: say which, and ask the user which document to place. Its reply lists the parts, what each attaches to, the motion tests and the clashes its audit found at the placement: report those before running.
   - Before running it, show the user the occurrences the script will delete from the copy: every part's `replaces` and the brief's `remove`, as the reply lists them. Run it only on their yes. If the reply refuses an id (`unknown_occurrence`, or `removed_in_linked` for one inside a linked component), stop and take that back to the brief.
   - Run it (write, approved), save the output as `run/fusion/place.txt`, then `fusion_place_compare run/fusion/place.expect.json run/fusion/place.txt`. Its `saved_version` is the copy's version after the save; when it is null, say "saved, version unknown" with the `saved_version_note`, never a guessed number.
   - After the next read-only import of the copy, `fusion_place_verify --snapshot <new copy snapshot> run/fusion/place.expect.json` confirms each part sits where the brief says.
5. Report: documents created (name, folder), parameters and their comments, compare results, anything that came across as a STEP body and the feature that stopped it, and the placement results.

If the engine's script writer refuses the team's folder (it saves only to the folders its local config allows), stop and tell the user; do not hand-write a script that saves elsewhere.
