# 004: Snapshot geometry: keep STEP as it arrives, load exact shapes from a BREP cache

Date: 2026-12-15. Module: `jig.snapshot`. Spec: 6.1, G9, section 10.

## Question

Each unique part's exact geometry has to be stored once and loaded on demand. Should the
loader read the STEP file each part arrives as, or a cache in OpenCascade's own BREP format
(text or binary)? And does the lazy design meet the load-time and memory targets?

## What was measured

Machine: Apple silicon laptop, 10 CPUs, 16 GB RAM, macOS 26.5, Python 3.12, build123d 0.14 on
OCP 8.0. Robot: the synthetic test robot's scale variant, `jig testrobot make <dir> --scale 1000`:
1,000 occurrences, 150 unique parts, 7,875 faces in all (largest part 601 faces), 975k mesh
vertices once placed. Command: `jig snapshot bench <dir>/snapshot`. Each measurement runs in a
fresh process so its peak memory (`ru_maxrss`) is its own.

Reading every unique part once:

| Format | Read all 150 | Write all 150 | On disk |
|---|---|---|---|
| STEP (AP214, as written by OCP) | 4.04 s | 1.55 s | 29.6 MB |
| BREP, text | 0.118 s | 0.193 s | 8.3 MB |
| BREP, binary | 0.131 s | 0.098 s | 9.8 MB |

One heavier part, a 15-hole goBILDA-style channel built with 335 hole cuts: BREP text read
0.008 s, STEP read 0.31 s (39 times slower); 0.64 MB versus 2.36 MB for the 5-hole version.

Loading and memory:

| Measure | Result | Target |
|---|---|---|
| `load()`: JSON plus memory-mapped meshes | 0.124 s | under 10 s (section 10) |
| Bounding-volume tree over 990 parts, then all touching pairs | 0.006 s + 0.014 s | |
| Peak memory after `load()` alone (no kernel) | 59 MB | |
| Kernel alone (`import build123d`) | 432 MB, 2.6 s | |
| Whole robot: every exact shape read from BREP, placed, every mesh placed | 482 MB peak (50 MB over the kernel), 3.0 s | under 2 GB (6.1 G9) |
| Same, exact shapes read from STEP | 503 MB peak, 7.0 s | under 4 GB process (section 10) |

Total snapshot on disk: 55.9 MB (STEP 29.6, BREP cache 8.3, meshes 17.2, JSON 0.7).

## Decision

- Keep the STEP file exactly as it arrived, under `parts/`: it is the record of what was
  imported, and `verify --source step` can always check against it.
- `prepare` writes a **text BREP** cache under `cache/`, and the loader reads exact shapes from
  it. It reads 34 times faster than STEP on this robot (39 times on the heavy channel).
- Not binary BREP: it read no faster here (0.131 s against 0.118 s), is 17 % larger, and text
  BREP is easier to diff and inspect. `prepare(exact_suffix=".bbrep")` still writes binary if
  a later measurement on real robots favours it; the loader reads either.
- Exact shapes load lazily into a bounded cache (default 256 shapes or 512 MB of files);
  meshes are memory-mapped, so the OS pages them in only when used.

## Limits of this measurement

The test robot's parts are simple: the median part has 4 faces. A real robot's vendor parts
(motors, gearboxes, wheels) can have thousands of faces each. Scaling the measured 50 MB for
7,875 faces linearly gives about 1.3 GB above the kernel for 200,000 faces: still under the
2 GB target, but close enough that the figure must be measured again on the first real
snapshot. The lazy cache exists for that case: the audit loads exact shapes only for parts
within a set distance of each other, not the whole robot.
