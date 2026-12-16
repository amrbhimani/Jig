# 008: The 3D viewer

Date: 2026-12-15. Module: `jig.viewer`. Spec: 6.5, G7, section 10.

## Question

`jig view` writes one HTML file a student opens in a browser to turn the robot over, cut it,
move its joints and click parts. It must open with no server and no network, stay read-only,
and count against the 1 GB install. What draws it, and how is the geometry carried?

## Options

1. three.js, vendored. About 0.6 to 0.7 MB minified, inlined into every page (no network), plus
   OrbitControls and a licence file. A mature scene graph, picking and clipping planes.
2. A glTF/GLB file plus a viewer page (model-viewer or three.js). Two files, or a GLB inlined
   as base64; model-viewer needs a network fetch or another ~1 MB vendored bundle.
3. Plain WebGL2, written here (about 900 lines of JavaScript), with the geometry inlined as
   one compressed binary block.

## What was measured

Machine: Apple silicon laptop, 10 CPUs, 16 GB RAM, macOS 26.5; Claude's built-in browser
(Chromium). Option 3 was built and measured; options 1 and 2 were sized, not built.

| Page | HTML | Instances / unique meshes / triangles | Write (Python) | First frame |
|---|---|---|---|---|
| Example motor bracket (one part, 15 holes, 41 faces) | 80 KB | 1 / 1 / 4.4k | 0.3 s | 116 ms |
| Test robot (14 findings as markers) | 1.25 MB | 91 / 33 / 110k | 0.5 s | 107 ms |
| Scale variant, 1,000 occurrences | 8.1 MB | 990 / 150 / 725k | 1.9 s, 275 MB peak RSS | 113 ms (data decode 58 ms), 54 MB JS heap |

Every part is carried once (uint16 vertices across its box, uint16 or uint32 indices, its
feature edges as index pairs) and every occurrence as a mesh index plus a 3x4 placement, so a
1,000-occurrence robot stays near 8 MB. The block is zlib-compressed and base64'd; the browser
inflates it with its built-in `DecompressionStream`. The joint sliders run the snapshot's own
link tree (exported by `jig.viewer.data.joint_tree`); the tests check the Python copy of the
page's algorithm against `Snapshot.placements` at several poses, and in the browser the page's
placements at one pose matched Python to 4 decimals (summed translations 36722.4296,
23117.4892).

## Decision

Option 3: plain WebGL2, no library (0 KB vendored, no licence to carry). The viewer needs only
a handful of things a library would give (orbit, one clip plane, picking, lines), and each is
a few dozen lines; with three.js every page would carry another 0.6 MB, and the 80 KB part
page would be eight times larger. Picking draws ids into an offscreen buffer (part, face or
hole), so clicks are exact. glTF/GLB is not added: the viewer does not need it.

## Consequences

- Needs a WebGL2 browser (every current desktop browser). With no GPU the browser's software
  renderer is used; the 1,000-occurrence page was not tried that way.
- The page is static: it cannot fetch more detail when zoomed in. Pages above about 2 MB do not
  open as `file://` in Claude's built-in browser (they do in ordinary browsers); serve the
  folder on localhost there.
- The joint-tree walk is reimplemented in `jig.viewer.data.joint_tree`; if `jig.snapshot`
  exposes its roots and tree, the viewer should use them.
