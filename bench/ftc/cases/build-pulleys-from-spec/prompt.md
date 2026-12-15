---
tags: [ftc, tier-2, needs-fusion]
max_turns: 60
timeout_seconds: 2400
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit, Bash, ToolSearch, mcp__autodesk-fusion__fusion_mcp_execute, mcp__autodesk-fusion__fusion_mcp_read]
---

You are building two small 3D-printable pulleys in Autodesk Fusion through its MCP connector. The design is finished; model it exactly as specified and report back. Do not redesign anything.

Rules: only create new documents and save them in the cloud folder `Jig/parts` (create it inside the project's root folder if missing). Never modify, save or close any document you did not create. Every script that changes anything starts by checking the active document is the one you intend. If a dimension is impossible or the API blocks you twice on the same step, stop and report.

Geometry (mm), print orientation: axis along +Z, bottom face on Z = 0, total length 19.8. Cross-section going up: a bottom flange rim of the flange diameter, a 45° cone down to the outside diameter OD, a belt track cylinder of diameter OD from Z = 3.6 to 16.2, a mirror-image 45° cone and top rim. h = (flange − OD)/2, rim thickness = 3.6 − h.
Tooth grooves: N straight grooves parallel to the axis, over the track only, each a circle of radius 1.80 whose centre is at R_groove from the axis.

| | N | OD | R_groove | flange |
|---|---|---|---|---|
| 16-tooth | 16 | 23.865 | 11.3824 | 29.0 |

Bores through the full length with 0.4 mm chamfers on both ends:
1. `Bench pulley - drive - hex bore`: hexagon 7.20 across flats.
2. `Bench pulley - free - round bore`: round 8.30.

Add user parameters with plain comments for teeth, OD, groove radius, flange diameter, track width and bore size. One solid body named `Pulley` per document.

Report: a table of document name, bounding box, groove count, volume, saved yes/no, and anything that differs from this spec.
