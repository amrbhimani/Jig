# 002: Headless rendering on the CPU

Status: decided, 2026-12-15. Owner: `jig.render`.

## Question

How does Jig draw pictures with no GPU, no display and no VTK, fast enough for the spec's target of a three-view picture set in under 2 s (section 10), and legible at about 1024 px?

## What was compared

All on the reference Mac (Apple M2 Pro, 10 cores, 16 GB), Python 3.12, numpy 2.5, Pillow 13, build123d 0.14 / OCP 8.0. Times exclude the kernel import (2.45 s, paid once per process). Pictures are 1024 x 1024. Test geometry: the sample bracket (40 x 30 x 30 mm, holes and fillets, 932 triangles) and a robot stand-in of 1,000 placed instances of 150 unique simple parts (155,200 triangles, 81,600 feature-edge segments). Reproduce with `uv run python tests/render/bench_render.py [out_dir]` (add `--robot-only` for the memory run).

| Approach | What it is | Bracket, 3 views | Robot, 3 views | Quality (looked at each PNG) |
|---|---|---|---|---|
| A1: z-buffer, 1x | numpy scanline rasteriser, per-pixel smooth shading, depth-tested feature edges | 0.27 s | 1.19 s | Correct, but jagged silhouettes and 1 px lines |
| **A2: z-buffer, 2x supersampled** | same, drawn at 2048 px and box-filtered to 1024 | 1.35 s (0.67 s with views drawn on 4 threads) | 3.19 s (2.22 s on 2 threads) | Correct occlusion, smooth edges and lines, fillets and bores shade smoothly |
| B1: painter's, 1x | triangles sorted far to near and filled with Pillow polygons, flat shading | 0.02 s | 2.87 s | Visible sort errors: a sliver of the wrong face on the wall top, streaks across the fillet, edges painted over faces in front of them; worse where parts interpenetrate |
| B2: painter's, 2x | same, supersampled | 0.05 s | 2.96 s | Same errors, smoother |
| Hidden-line removal | OpenCascade HLR through build123d `drawing_view`, exact edges | 0.06 s for 4 views of the bracket; 0.5 s for the 8-part assembly sheet | n/a (needs exact shapes) | Exact visible and hidden lines; used for line drawings |

Not tried, and why: VTK and OpenGL-based renderers (pyrender, trimesh scenes, OpenCascade's own V3d viewer) need a GPU or a display context, which the spec rules out; matplotlib's 3D axes is a painter's algorithm like B, adds about 40 MB, and is slower. A compiled rasteriser would need a compiler at install time or a new binary wheel.

Install size added: **0 MB**. The z-buffer is plain numpy; Pillow (12 MB) was already in the environment through `threejs-materials` and is now declared as a direct dependency; the bundled Pillow font draws all text, so output does not depend on system fonts. `ocpsvg` was not needed: line drawings are drawn from the HLR edges directly, and the SVG is written by a 40-line writer.

## Measured with the chosen approach

| Picture | Time |
|---|---|
| Bracket: front, top, right | **0.67 s** (target 2 s) |
| Bracket: iso, front, top, right and contact sheet | 0.68 s |
| Part in place among 7 ghosted neighbours | 0.63 s |
| Close-up with a clearance dimension | 0.71 s |
| Labelled line drawing, 4 views, PNG and SVG | 0.19 s |
| Section (straight-on and cut-away) | 0.41 s |
| Before and after | 0.51 s |
| Robot stand-in (1,000 instances): 4 views and sheet | 2.7 to 3.1 s on 2 threads (4.4 s on 1) |
| Robot stand-in: 3 views | 2.2 to 2.7 s (run to run) |
| Robot stand-in: scene view, 3 parts in place among 997 ghosts | 1.2 to 1.4 s |
| Peak memory, whole process, robot run | 1.6 GB on 2 threads, 1.25 GB on 1 (of which 0.42 GB is the kernel import); target 4 GB |

## Decision

1. **Shaded pictures: A2**, the numpy z-buffer drawn at 2x and filtered down. It is the only option that is correct on overlapping and interpenetrating parts (the normal case in a robot), it gives smooth shading on fillets and bores, and with views drawn in parallel threads (numpy releases the GIL) a three-view set of a part takes 0.7 s. Faces seen from behind are lit as if facing the camera, so inside-out meshes never shade black.
2. **Line drawings: OpenCascade hidden-line removal**, exact, drawn with Pillow at 2x for smooth lines, plus an SVG of the same lines and labels.
3. Big scenes use at most 2 threads, small ones up to 4, to bound memory on 8 GB machines.

## Consequences and limits

- Per picture cost grows with covered pixels, not with triangles: a 155k-triangle robot costs about 2x a 1k-triangle part. If a real robot pushes memory too high, drop to 1 thread or `ssaa=1` for robot-wide pictures (1.2 s for 3 views).
- Feature edges are the borders between B-rep faces (tangent edges included) taken from the tessellation, depth-tested against the z-buffer with a tolerance of 2 px. Very thin walls (under about 0.1 mm at part scale) can let a hidden edge show through.
- Text uses Pillow's bundled font, which has no diameter sign; labels say "H1 dia 4.4".
- Hole numbering in drawings (H1, H2, ...) is by position (x, then y, then z of the hole centre), per part. When `jig.measure` publishes its hole list, drawings should take its numbering (`line_drawing(..., holes=measure_holes)`), so the labels and the numbers in reports always agree.
