# Hand-over notes: jig.render, jig.export and jig.viewer

Example pictures: render-examples/ in this folder (bracket_sheet.png, scene.png, closeup.png,
bracket_drawing.png + .svg, section.png, before_after.png, assembly_drawing.png,
robot_sheet.png, robot_scene.png; trial_A*/trial_B* are the z-buffer vs painter's trial).

For other modules:

- Geometry in: render and export accept a build123d shape, a .brep/.step path (render also
  .stl), or a dict {shape|mesh|path, name, color, opacity, placement, hidden, group, ref}.
  `placement` is the 4x4 row-major matrix from the architecture doc (part frame to robot
  frame, mm). A name ending in "(hidden)" marks the item hidden: drawn hatched and named
  "(hidden in CAD)".
- Robots: `render_snapshot(snap, out_dir, views=, pose=, focus=, near=, show_hidden=,
  color_by="subsystem"|"material")` draws from the snapshot's coarse meshes, with a legend;
  `pose_strip(snap, joint, path, values=)` shows one joint at several values side by side;
  `snapshot_items(snap, pose)` gives the items for any other picture; it always leaves out
  occurrences tagged "removed" (a brief's removed or replaced parts), as the audit does. CLI:
  `jig render --snapshot DIR [--pose J=v ...] [--focus NAME ...] [--near x,y,z,r]
  [--show-hidden] [--color-by subsystem] [--strip JOINT] [--views ...]`.
  Test robot (85 parts): 3 views + sheet 1.7 s, peak RSS 1.06 GB. 1,000 occurrences (984
  drawn, 985k triangles): 3 views + sheet 2.7 s, peak RSS 1.5 GB (whole process).
- Picture meshes (`jig.render.lod`, decision 013): `prepare` writes three lighter levels of each
  part (`meshes/picture-*`; `lod.write(root)` rewrites them alone). Whole-robot views, the audit's
  in-place views, the locator and pose strips draw the coarsest level under 2 px a cell, framed
  from each part's hull points so framing is unchanged; close-ups, sections and the viewer
  draw full detail. Closed parts skip back faces unless cut. A snapshot without the files draws
  as before. Real robot (1,513 parts drawn, 8.6 M triangles at full detail), idle machine
  (10 cores, load under 4, 2026-12-17): 3 views 3.3 to 3.9 s wall (about 8.5 s CPU), one view
  alone 2.8 to 3.2 s, peak RSS 3.5 GB over three runs; before: 20 to 27 s and 5.4 GB. The spec's
  2 s for the three-view set is not reached.
  Slow test: `tests/render/test_render_heavy.py` (9.5 M triangles: 2.2 s against 31 s).
- Close-ups (jig.audit): `closeup(items, centre, radius, path, focus=, clearance=(p1, p2),
  caption=, inset=snap, inset_pose=pose)`. view="auto" picks the direction from the geometry
  (square to the gap, least blocked); when the centre is buried it cuts away the near side
  (cut="auto"|"always"|"never"). Each of the two parts gets a short label; the caption wraps
  over up to four lines, so pass it whole (no need to shorten it); `inset` adds a small
  whole-robot locator with the spot circled. Returns labels, cut and view_direction.
- Presented results (jig.pipeline): `picture_set(parts, out_dir, robot=snap, pose=,
  tightest={points_mm, clearance_mm, parts, pose?}, margin={point_mm, part, text},
  before={name: shape}, holes={name: measure's holes}, labels={name: [...]})` draws the
  part drawing(s), the part in place, the close-up of the tightest spot and before/after per
  edited part, plus `{name}-sheet.png` with the three side by side, in one call (3.4 s on the
  test robot).
- Hole labels (jig.measure): drawings number holes H1, H2, ... by hole centre sorted by
  x, then y, then z (rounded to 0.001 mm), per part, the same order measure uses. Patterns
  are grouped into one callout ("H1 to H15: 15 x dia 4.4 on an 8 mm grid (5 x 3)") on the
  face-on view, with each id printed small at its hole; `hole_patterns(holes)` gives the
  groups. To keep labels and measure's report in step, pass measure's list:
  line_drawing(..., holes=[{id, center_mm, axis, diameter_mm, ends_mm}, ...]).
- jig.render.find_holes is a small stand-in (concave full cylinders, coaxial pieces merged);
  it should give way to jig.measure's hole list.

## Print plates (jig.export)

`export_plate(parts, path, bed_mm=(256, 256, 256), spacing_mm=5, fmt="3mf"|"step")` writes
a whole plate: each part turned into its print orientation (`print_orientation:
{bed_normal: [x, y, z], bed_x?: [...]}`, the part-frame direction that faces the bed) and
laid out by shelf packing with quarter turns, never overlapping and spacing_mm apart.
`layout_plate` gives the layout without writing; `check_plate(path, bed_mm, spacing_mm)`
reads a plate back and checks it. With no orientation on the entry, the plate uses the part
file's `print_orientation` (`PartFile.print_orientation`, from a .yaml path or a `jig.part` build
result); one given on the entry wins. CLI: `jig plate a.yaml b.step=3
--bed-mm 256 256 256 -o plate.3mf`.

Print time: `jig plate` also prints `print_time_estimate` (hours, with a low-high band of -40 %
to +60 %), from geometry only: shell volume (surface area x `--walls` lines of 0.45 mm) at half
the material's solid flow, infill (`--infill-percent`) at the solid flow, a few seconds per
layer (`--layer-mm`) and six minutes of start-up. Rates per material are rough (PLA 15, PETG 12,
TPU 3 mm3/s); `--rate-mm3-s` overrides. Not yet compared with a slicer; the slicer's figure
wins. Python: `estimate_print_time(layout_plate(...))` or `export_plate(..., estimate={})`.

## Viewer (jig.viewer)

`jig view <part file | snapshot dir> [-o viewer.html] [--pose J=v ...] [--report audit.json]`
writes one self-contained HTML file (no server, no network, read-only): orbit, pan, zoom; a
section plane along X, Y or Z; hidden parts (striped) and subsystems on or off; colour by
subsystem or material; click a part, face (F1..) or hole (H1..) to copy its id; joint sliders
from the snapshot's own joint tree (`snap.kinematic_roots()`, `snap.joint_tree()`); audit findings as clickable markers that set the finding's
pose and colour its parts. Plain WebGL2, no library (decision 008). Test robot page 1.25 MB,
1,000 occurrences 8.1 MB, first frame about 0.1 s in both.

## Text in pictures

The bundled font (Pillow's scalable default, the same on every machine) has no superscript
digits. `annotate.text` and `text_size` draw ¹ ² ³ as small raised digits (0.62 of the size,
raised 0.40), so captions can say mm³ and mm². Other characters the font lacks still draw as a
box. The SVG drawings write the characters as they are.
