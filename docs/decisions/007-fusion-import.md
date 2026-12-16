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
| Hidden parts | STEP export leaves hidden geometry out: a component whose only occurrence is hidden exports an empty file. Switching the light bulb on from the assembly does not help when the hide is set inside a linked document. | Hidden pass (not read-only): copies the hidden part's bodies into a temporary component under the root, exports that, then raises `JIG_ROLLBACK` so Fusion undoes the change. Never saves. Fusion still marks the document modified (content is the saved one), so the user closes it without saving and reopens it. Tested: 2 hidden parts, one of them in the linked document, both verify. |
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
| Listing a team project | `DataFolder.dataFiles` / `dataFolders` ask the server again on every property read (about 2 s); `DataFile.hasChildReferences` about 0.4 s. | The listing script reads each collection once per folder, resumes across runs, and writes only to the git-ignored robots/ folder. |

## Consequences

- An import is: read pass (one run for a 100-occurrence robot), hidden pass if needed, close
  and reopen, prepare: 17 to 20 s wall time for the test robot. A re-import after one part
  changed took 9.8 s (target: under a minute). Spec section 10 sets no import target yet.
- The hidden pass is the one step that changes a document, in memory only. It is a separate,
  explicitly named script so nobody runs it by accident with readOnly.
- What the import still cannot see: contact sets, motion links (gear ratios between joints),
  joint drive relationships, include-children on rigid groups, surface and mesh bodies, bodies in
  the root component, sketches and parameters. Each is an issue or listed in FORMAT.md.
