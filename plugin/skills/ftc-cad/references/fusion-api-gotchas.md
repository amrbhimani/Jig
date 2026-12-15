# Fusion API and MCP gotchas

Learned building and checking a real FTC robot through the Fusion MCP, November and December 2026.
Each one cost a wrong number, a failed script or a wasted print. Add new ones as they are found.

## The connector

- **Scripts:** a script must define `def run(_context: str):`. Only `print()` output comes back. Do **not** catch exceptions; the error message is the only way to see where a script failed.
- **Read-only:** `readOnly: true` is enforced. Any change raises "Cannot modify the design from a read-only context". Use it for every measurement. It also works while a command dialog is open; a normal script does not, so ask the user to close the dialog.
- **Screenshots:** built into the read tool (`queryType: "screenshot"`, `direction`, `width`, `height`). No script needed.
- **Saving:** the connector says never save unless the user asked. A build the user approved counts, but say when you save.
- **One active document**, shared by everything talking to Fusion. A document switch mid-build sends the next script's geometry into the wrong file. Never run build agents in parallel. Every write script must check which document is active (`fcad.guard_write`).
- **The active document can change on its own.** After a build, Fusion twice switched from the assembly copy to a part file. A read-only clearance check then ran in the part file, checked 0 bodies and printed nothing alarming, which reads like "no clashes". Start every script, read-only ones too, with `fcad.expect_doc(...)`, and treat a check of 0 bodies as failed (`spin_clearance` and `belt_clearance` raise on it).
- **Module caching:** Fusion keeps imported modules between runs. Use `importlib.reload(fcad)` after `import fcad`, or edits to `fcad.py` are ignored. The reload also clears the team settings, so call `fcad.use_team(...)` after it.
- **Absolute paths:** scripts run inside Fusion's own process and working folder. Paths to the scripts folder, `jig-team.json` and export folders must be absolute.
- **Timeouts:** an MCP script call times out after about 60 s. Run one heavy check per call. A timed-out call may still be running in Fusion, so wait before sending the next one.
- **Loading code from disk works.** `sys.path.insert` plus `import fcad` loads helpers, and `exec(compile(open(path).read(), path, 'exec'))` runs a generator file, after which `CFG.update(...)` overrides its settings before `run` is called.
- **Read-only allowances:** read-only scripts may still export files (3MF/STL), fit the view, and build temporary B-Rep bodies (`TemporaryBRepManager`) for measuring.
- **Screenshots and Y-up:** new documents are Y-up, so a screenshot with `direction: "top"` looks along Y. A part lying on XY is seen edge-on; use `front`. `direction` does not zoom to fit, so call `fcad.fit_view()` first and take the screenshot with `direction: "current"`.
- **Opening a document makes it active.** Re-open the copy (`document open` with its id) to switch back.
- **A file can fail to open** with "not a valid zip package" from the local cache, while another document is open and modified. Version records (`DataFile.versions`, `latestVersionNumber`, `childReferences`) still work without opening the file, which is how `fcad.robot_versions()` works.
- **`DataFile.lastUpdatedBy`** raised an internal error on a teammate's file. Don't rely on it.

## Units and geometry

- **Units:** the API works in **cm** internally, and angles are in radians. Convert everything at the boundary; the helpers take and print mm.
- **Print to 0.01 mm.** A script that printed positions with no decimals showed a face at -107.74 as -108, and a channel quoted as 96.0 mm was 96.52 mm: the first spec would have put a part 0.56 mm into it instead of 0.3 mm. Whole millimetres are for finding things, not for fitting them.
- **Proxies:** bodies inside occurrences are reached as proxies: `occ.bRepBodies` from `root.allOccurrences`, or `body.createForAssemblyContext(occ)`. Measuring a native body (`comp.bRepBodies`) gives positions in the component's own frame, not the assembly's.
- **Bounding boxes:** `occurrence.boundingBox` can be loose. It gave a false "3.3 in overhang" once, and a diagnosis was built on it. For real positions, use faces, `measureMinimumDistance`, or ray casts.
- **Ray casts:** `root.findBRepUsingRay(origin, direction, BRepBodyEntityType, proximity, visibleOnly, hitPoints)` works on the root of an assembly, at about 0.3-1 s per ray. Rays 15° apart **missed** a thin edge: they read 7.9 mm where the truth was 3.9 mm.
- **Exact clearances:** measure from a temporary wire or thin box (`TemporaryBRepManager.createWireFromCurves` or `createBox`) to the body with `measureManager.measureMinimumDistance`. It accepts temporary bodies, and that is how `spin_clearance` and `belt_clearance` work.
- **Static is not spinning.** A wheel 7.9 mm from a plate in its current pose came within 3.7 mm over a full turn. Use the spin and belt helpers for anything that rotates.
- **Beside versus in the path:** measuring from a roller axis to a whole wall returned the wall's end plate, 20 mm past the roller's last star, as a false 3 mm clash; clipped to the roller's span, the real clearance was 8.9 mm. The spin and belt helpers report "beside it" separately. For a roller that covers only part of a wall, clip the wall to the roller's span plus a few mm.
- **Hidden parts are still on the robot.** Robot copies often have the deck, turret, plates or intake hidden in their saved view. Visible-only checks silently skip them: pass `visible_only=False` and exclude removed parts by regex.
- **Interference:** `design.analyzeInterference(input)` works on the root. Results return **native** bodies, so identify them by name and the result's bounding box, not by occurrence.
- **Transforms:** occurrence transforms inside a sub-component must be set on the proxy from root.
- **Script-built sketches:** sketch points computed in Python do not follow user parameters. Only feature distances given as expressions are live. A belt built that way kept its shape when its parameters changed, and a teammate's hand-rebuilt ring had typed numbers in every sketch, so no parameter drove it. To make a part truly parametric, sketch one tooth or fin with dimensions tied to parameters, then use a circular or rectangular **pattern feature** with a parameter count (as the generators do).
- **Shortening a fin:** `Sketch.move` on a tip arc does it, but rebuilding from parameters is cleaner.

## Data and folders

- **Folder listing:** listing project folders recursively times out. Walk up from the active file's `dataFile.parentFolder`, or go down one known level at a time (`dataFolders.itemByName`). The helpers do the second, from the paths in `jig-team.json`.
- **New documents:** `app.documents.add(FusionDesignDocumentType)` makes it active. Check `app.activeDocument == doc` before building. Save with `doc.saveAs(name, folder, description, tag)`.
- **Linked components:** a copy of a robot assembly still links the team's original sub-assemblies. Editing a linked component edits the team's real file; this has happened (a team's sub-assembly got a new version from a Claude session). Turning child bodies' light bulbs off inside a linked component works without breaking the link; whether that survives a reopen is unconfirmed.
- **The newest save is not always the robot.** A teammate kept saving a work-in-progress assembly with future changes while the competition robot was a different, older file, which also linked older sub-assembly versions. Check with `fcad.robot_versions()` and ask which one to use.
- **Hidden leftovers in print files:** a part file held the old (wrong) body visible and the corrected body hidden. Exporting "the visible body" would have printed the wrong one. `bed_fit` and `export_3mf` warn about hidden solids.

## Traps common in team CAD

- **Misplaced parts:** a shaft body sat about 12 mm from its own bearings. Locate shafts from bearing bores, not shaft bodies.
- **Mechanisms not in their working pose:** an intake modelled in one pose had its parts passing through a shaft and rails. Check clashes with each mechanism at both ends of its travel.
- **Belts and chains not modelled:** which motor drives which shaft is then an inference. Ask.
- **Team documents disagree with the CAD:** a write-up gave a channel as 146 mm wide; the CAD showed 96 mm. Documents are a starting point; measure anything a design depends on.
