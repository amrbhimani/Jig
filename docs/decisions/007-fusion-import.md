# 007: What Fusion's API gives the robot import, and what we did about the gaps

Status: accepted, December 2026. Fusion 2707.1.23, tested on the sandbox test robot (100
occurrences, 43 components, 22 joints, one linked document), never on a team document.

## Context

Spec 6.1 asks for a read-only import of a robot from Fusion: one STEP per unique part, the
assembly tree and placements, hidden state, linked documents and their versions, joints and
as-built joints with limits, rigid groups, Fusion's own numbers per body, and the up axis. The
import runs as a Python script through the Fusion MCP, which times out after about 60 s.

## What the API gives, and what we did

| Need | What Fusion gives | What the import does |
|---|---|---|
| STEP per part | `ExportManager.createSTEPExportOptions(path, component)` works in a `readOnly` script and leaves the document unmodified; about 0.08 s per part. Fusion adds `.stp` to a file name not ending in `.step`/`.stp`. | Read pass exports each unique component, writing `<id>.partial.step` and renaming it. Runs are resumable within a 40 s budget. |
| Hidden parts | STEP and IGES export of a component leave hidden geometry out: a component whose only occurrence is hidden exports an empty file, and switching the light bulb on from the assembly does not help when the hide is set inside a linked document. STL export takes a single `BRepBody` and writes it whether shown or not, in a `readOnly` script; `TemporaryBRepManager.copy` also works read-only, but its `exportToFile` writes only SAT/SMT, which OpenCascade cannot read. | Read pass (default, read-only): each hidden part's solid bodies are written as binary STL, one per body, in the part frame, within 0.02 mm of the surface. `prepare` sews each into a closed polyhedral solid; the part is marked `mesh_only` with a `geometry_mesh_only` issue, and `verify` checks it with mesh-sized tolerances and lists it as approximate (face count not comparable). Tested on the sandbox robot: deck and turret cover within 1.4e-5 relative volume and 0.0005 mm of Fusion's box, both documents unmodified. The earlier hidden pass (temporary component copies, then a JIG_ROLLBACK error; exact, but leaves the document marked modified) stays behind `--hidden-pass`, for the sandbox or copies only, never a team's own document. |
| Hidden state | `Occurrence.isVisible` (own and parents' light bulbs), `isLightBulbOn`, `BRepBody.isLightBulbOn`. | `hidden = not isVisible`; body hidden flags kept. |
| Placements | `transform2` on occurrences from the root is the world transform (cm, row-major `asArray`). | mm, then the up-axis rotation (below). |
| Up axis | No direct property; new documents follow a preference (Y-up on this machine). The top named view's camera (eye − target) gives up. | `source_up_axis` from the top view; Y-up maps (x, y, z) → (x, −z, y), recorded as `source_to_robot`. |
| Linked documents and versions | `Occurrence.documentReference`: `version`, `isOutOfDate`, `dataFile.latestVersionNumber`, `dateModified`. Occurrence names carry " vN". | Per document: name, version used, latest version, save date, out-of-date issue. " vN" is stripped from ids so they survive version changes. |
| Joint type, values, limits | `JointMotion` per type; limits have explicit `isMinimumValueEnabled` / `isMaximumValueEnabled`. | Each degree of freedom gets `min`, `max` and an explicit `limits` state (`both`, `min_only`, `max_only`, `none`); `none` is an issue, never implied. |
| Joint axis | `JointMotion.rotationAxisVector` / `slideDirectionVector` are the world directions Fusion moves parts along (checked by moving joints: placements match to 1e-13 mm). `JointGeometry.primary/secondary/thirdAxisVector` read back as the identity triad whatever the geometry, so they cannot tell which of X, Y, Z points where. | Axes from the motion vectors. The test-robot builder, which picks X, Y or Z when making a joint, creates the joint, reads its motion vector, and remakes it with the next direction if wrong (a joint cannot be edited without rolling the timeline back). |
| Joint origin | `geometryOrOriginTwo.origin` through the proxy is in world. | Used directly. |
| Joints inside linked documents | A regular joint comes back as a proxy (paths and world numbers). An as-built joint comes back unproxied: its occurrences have no context path and its origin and axes are in the linked document's frame. | Detected by occurrences without an assembly context; the context path is prefixed and numbers are moved by the context occurrence's world transform. |
| Joints in a sub-assembly used more than once | One joint, shared by every copy; Fusion refuses a second joint on another copy ("over constrained"). | Issue `joint_in_shared_subassembly`: Fusion moves the copies together, the snapshot moves each on its own. |
| Rigid groups | Members, assembly context, suppressed. No `includeChildren` property. | Members kept; the snapshot moves children with their parent anyway unless they have their own joint. Listed under "not held" in FORMAT.md. |
| Body numbers | `physicalProperties` (volume, area, mass, density in kg/cm³, centre of mass), `faces.count`, `measureManager.getOrientedBoundingBox`. | Stored as `source`; `verify` recomputes from the STEP and BREP. A fingerprint of these numbers marks changed parts. |
| Materials | `BRepBody.material` per body. The default for new bodies is in `preferences.materialPreferences.defaultMaterial`. `Component.material` gave an odd value in a probe and is not used. | Material per body; `default_material` from the preference so the audit can flag parts left at it. |
| Part numbers | `Component.partNumber` and `description` cost about 0.5 s each per component. | Off by default (`--read-properties` turns them on); part numbers are parsed from names. |
| Unique parts across re-imports | `Component.id` is stable across versions. | `source_id`; re-import reuses a part when its document version or fingerprint is unchanged. Only the changed part is exported: 0.19 s in Fusion for the test robot after one change. |
| Saved state | `Document.isModified`; a script that raises rolls back its changes but leaves `isModified` true. | The first read run refuses a modified document; later runs refuse a changed version. |
| Hubs | Setting `Data.activeHub` to another hub closes the open documents of the old hub (unmodified ones silently; an unsaved never-saved document stays). | Import with the robot's hub active and switch hubs only when done with its documents. |
| Crashes | Fusion crashed twice during a real robot's import. One crash came from a single script that closed the large robot document and then switched the active hub. | Close documents in one script, check that none is left open, then switch hubs in a separate script. Never switch hubs with a document open. Close and switch-hub steps are never combined. |
| Recovery dialog | When a document is left open with unsaved changes, Fusion's autosave writes a recovery file for it. Fusion then opens its "autosaved files" dialog on the main thread. The dialog is modal and blocks every MCP call, so each one times out until Fusion is restarted. Seen three times on 2026-12-16. Trigger: the recovery list holds an entry for the active hub (here, two "Untitled" entries left by failed scripts); entries for other hubs do not trigger it. To see it, sample the Fusion process: the main thread sits in `NotifyAutoSaveFilesCmd`. Remedy: stop Fusion, move the active hub's "Untitled" entries out of its `CrashRecovery` folder (set aside, not deleted), and restart. | Never leave a modified document open. Every write script (test-robot builder, export, parameters, placement) first refuses to start while any open document has unsaved changes. It then opens the document it needs itself and closes what it made or opened before it ends: saved, or on any error (including JIG_ROLLBACK) closed without saving. Scripts are short enough to finish well inside the autosave interval; long builds are split into saved stages. If a call times out, stop: do not retry in a loop, and ask for Fusion to be restarted. Offline tests: `tests/fusion/test_target.py` and `tests/fusion/test_testrobot_documents.py`. |
| Links inside linked documents | `Occurrence.documentReference` raises ("Cannot get allDocumentReferences of a non-top-level document") for an occurrence linked inside a linked document. | The linked document is taken from the component's design (`parentDesign.parentDocument.dataFile`, the version loaded) and marked `nested`. |
| Same name in two folders | Document names are not unique within a project. | `--folder` makes the script refuse a document in any other folder. |
| Accuracy of Fusion's numbers | `BRepBody.physicalProperties` is low accuracy: on freeform parts 0.1 % off in volume and 0.3 mm in centre of mass. Very high accuracy matches an exact recomputation to about 3e-4 (Fusion's own accuracy levels spread that much). | The scan uses `getPhysicalProperties(VeryHigh)`. |
| Physical properties of 0 | For some closed solids every accuracy gives volume, mass and area 0, while `BRepBody.volume` is right. | The scan falls back to `BRepBody.volume` and flags `source_mass_missing`: Fusion's own mass totals leave that body out. |
| Copied documents | A copy of a document keeps its components' `Component.id`, so one robot can hold several different components with one id. | Components are keyed by their document's id and their own id. |
| STEP of a component with bodies and sub-components | The file holds the sub-components' solids as well as the component's own. | Prepare keeps the solids that match the component's own bodies by volume and centre of mass (`child_geometry_removed`); with no clear match, all of them stay and `body_count_mismatch` says so. |
| Empty STEP | For some mirrored components the STEP export writes no solid at all. | The read pass falls back to STL meshes for that part. |
| Large documents | Each STEP export call costs about 4 s in a 2,000-occurrence document, whatever the part size (0.08 s in the test robot). | Runs resume; a real robot's first import takes about 25 minutes over several runs. |
| "Out of date" | `DocumentReference.isOutOfDate` is also true for a link at its latest version when a document it links is behind. | The issue message says which case it is. |
| Listing a team project | `DataFolder.dataFiles` / `dataFolders` ask the server again on every property read (about 2 s); `DataFile.hasChildReferences` about 0.4 s. | The listing script reads each collection once per folder, resumes across runs, and writes only to the git-ignored robots/ folder. |

## Consequences

- An import is: read pass (one run for a 100-occurrence robot), hidden pass if needed, close
  and reopen, prepare: 17 to 20 s wall time for the test robot. A re-import after one part
  changed took 9.8 s (target: under a minute). Spec section 10 sets no import target yet.
- The whole import is read-only. Hidden parts come across as meshes, so clearances against them
  are good to the mesh deviation (0.02 mm) but they carry no exact holes or faces; the audit
  should treat findings on them as lower confidence. The exact hidden pass changes the document
  in memory and is for the sandbox or copies only.
- What the import still cannot see: contact sets, motion links (gear ratios between joints),
  joint drive relationships, include-children on rigid groups, surface and mesh bodies, bodies in
  the root component, sketches and parameters. Each is an issue or listed in FORMAT.md.
