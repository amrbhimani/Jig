# 013: Whole-robot pictures draw lighter picture meshes written at prepare time

Date: 2026-12-16. Files: `engine/src/jig/render/lod.py`, `engine/src/jig/render/mesh.py`
(`simplify`, `unique_rows`), `engine/src/jig/render/views.py`, `engine/src/jig/render/raster.py`,
`engine/src/jig/snapshot/prepare.py`, `engine/src/jig/snapshot/geometry.py` (`stl_mesh`).
Spec: section 10 (the three-view set in under 2 s; whole-robot peak under 4 GB).

## Question

On the first real robot (1,971 occurrences, 365 parts with bodies, 4.0 M coarse-mesh triangles,
8.6 M drawn once repeats are counted), the three-view set took 20 to 27 s at a 5.4 GB peak, and
`snapshot prepare` peaked at 4 to 6 GB. What should the pictures draw, and how should prepare work,
to meet the spec's figures?

## Finding

- **Most triangles are under a pixel.** At 1,024 px, 89 % of the drawn triangles cover less than
  one supersampled pixel. Their cost is per triangle, not per pixel: about half went on building
  full-detail normals and edges, and most of the rest on rasterising triangles nobody can see.
- **Half the triangles face away.** 278 of the 365 parts are closed, outward-facing meshes. Their
  back faces lie behind their own front faces.
- **Prepare's memory came from parts imported as STL.** The 45 hidden parts the Fusion import
  writes as STL become polyhedral solids with one face per triangle. One of them has 368k faces.
  Meshing those solids again and bounding them exactly took about 300 s and gave the 4 to 6 GB
  peaks. Yet meshing a polyhedral solid gives back exactly the file's triangles: this was checked
  on 30 of the parts, comparing triangles and winding.

## Choice

- **Picture meshes.** `prepare` writes, next to the coarse meshes, three lighter levels of each
  part (`meshes/picture-*.npy` and `picture-index.json`).
  - *How they are made:* vertex clustering on a grid of robot size / 2048, / 1024 and / 512. Each
    cell is split by normal direction, so sharp edges stay sharp, and every cluster takes its
    cell's mean position, so the surface stays closed.
  - *What they keep:* the original feature edges, snapped to the same cells, and each part's
    convex-hull points.
  - *Size:* on the real robot, 3 levels of 2.0 M, 1.2 M and 0.6 M triangles take 142 MB, and are
    read memory-mapped.
- **Choosing a level.** Whole-robot views, the audit's in-place views, the locator inset and pose
  strips use, per picture, the coarsest level whose cell is at most 2 final pixels.
  - Frames are fitted to the hull points, which have the full mesh's extremes in every direction,
    so framing, scale bars and the size caption are the same as before.
  - Close-ups, sections and the viewer draw the full coarse mesh, as before.
  - A snapshot prepared before this, or whose coarse meshes changed since (the index records
    their triangle count), draws from the coarse meshes as before.
- **Back faces.** The back faces of closed parts are not drawn. A cut, or a view that shades the
  inside of parts, draws them as before.
- **Shared work.** The three views share one merge of the layers. Views are drawn at once as far
  as a 2.4 GB working-memory budget allows (about 500 bytes a drawn triangle a view).
- **STL parts in prepare.** A part imported as STL takes its mesh and exact box straight from its
  triangles. The kernel still writes its exact cache file.
- **Prepare workers.** Parts are read, meshed and boxed in worker processes:
  - as many as fit in 3 GB at 1 GB each, at most 4, with one core left over;
  - each worker is replaced after 12 parts, because the kernel does not give memory back.
  - The pool is `multiprocessing.Pool`. `ProcessPoolExecutor` hung on Python 3.12 the first time
    it replaced a worker.

## Consequences

- **Picture content.** Edges move by under a cell (at most 2 px, usually under 1). Measured
  against the old pictures of the real robot, 0.2 % (iso), 1.1 % (front) and 2.3 % (top) of
  pixels changed by more than 40 grey levels, all along edges. Labels, captions, the locator and
  framing are unchanged.
- **Real robot, three views at 1,024 px.** The scratch copy took 4.7 to 6.3 s at a 2.3 to 3.0 GB
  peak, against 20 to 27 s at 5.4 GB before. Every timing was taken while the machine ran another
  session's full audit (load averages 25 to 140 on 10 cores). Single-threaded, a view takes about
  1.7 s of work on that machine.
- **Heavy synthetic robot (slow test).** 1,488 parts and 9.5 M triangles at full detail: 2.2 s
  with the picture meshes, 31 s without. `tests/render/test_render_heavy.py` fails if the picture
  meshes stop being used.
- **Prepare, real robot.** 232 s with 3 workers, whole process tree at a 2.3 GB peak, against
  415 to 578 s at 4.0 to 6.1 GB before. The machine was at load 85 to 110 during the run. In one
  process the peak is 0.8 GB. The same triangles and issues come out. Writing the picture meshes
  is about 26 s of that.
