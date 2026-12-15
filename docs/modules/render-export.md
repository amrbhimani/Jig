# Hand-over notes: jig.render and jig.export

Example pictures: render-examples/ in this folder (bracket_sheet.png, scene.png, closeup.png,
bracket_drawing.png + .svg, section.png, before_after.png, assembly_drawing.png,
robot_sheet.png, robot_scene.png; trial_A*/trial_B* are the z-buffer vs painter's trial).

For other modules:

- Geometry in: render and export accept a build123d shape, a .brep/.step path (render also
  .stl), or a dict {shape|mesh|path, name, color, opacity, placement}. `placement` is the
  4x4 row-major matrix from the architecture doc (part frame to robot frame, mm).
- Coarse robot geometry (jig.snapshot): pass `jig.render.mesh.Mesh(vertices (N,3) mm,
  triangles (M,3))` per unique part plus a placement per instance; the same Mesh object can
  be shared by many instances. 1,000 instances / 155k triangles: 3 views 2.2 s, scene 1.2 s,
  peak RSS 1.6 GB (whole process).
- Hole labels (jig.measure): drawings number holes H1, H2, ... by hole centre sorted by
  x, then y, then z (rounded to 0.001 mm), per part. To keep labels and measure's report in
  step, pass measure's list: line_drawing(..., holes=[{id, center_mm, axis, diameter_mm,
  ends_mm}, ...]). Proposal: measure adopts the same order so both agree by default.
- jig.render.find_holes is a small stand-in (concave full cylinders, coaxial pieces merged);
  it should give way to jig.measure's hole list once that exists.
