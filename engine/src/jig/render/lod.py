"""Lighter picture meshes of a robot snapshot, written beside its coarse meshes at prepare time.

A whole robot drawn at 1024 px has most of its coarse-mesh triangles under a pixel (on a
365-part robot, 89 % of them under one supersampled pixel). For each component this writes a
few simplified levels (`mesh.simplify`, vertex clustering at a cell size relative to the robot),
with per-vertex normals and the feature edges already worked out, plus whether the part's mesh
is closed (then its back faces can never be seen and are not drawn). Pictures pick, per frame,
the coarsest level whose cell is under `CELL_PX` pixels; close-ups use the full coarse mesh.

Files, all in `meshes/` (read memory-mapped, never copied whole):
  picture-vertices.npy (N, 3) float32, picture-normals.npy (N, 3) int8 (x 127),
  picture-triangles.npy (M, 3) uint32 (local to each level), picture-edges.npy (K, 2, 3) float32,
  picture-hulls.npy (H, 3) float32: each part's convex-hull points, a few of its coarse-mesh
    vertices with the same extremes in every direction (pictures are framed from these),
  picture-index.json: {format, levels_mm, coarse_triangles,
    components: {id: {closed, hull: [h0, nh], levels: [[v0, nv, t0, nt, e0, ne], ...]}}}

A snapshot prepared before these files existed (or whose coarse meshes changed since) draws
from its full coarse meshes, as before; `jig snapshot prepare` writes the files.
"""

from __future__ import annotations

import json
import time
import weakref
from pathlib import Path

import numpy as np

from jig.render.mesh import Mesh, simplify

FORMAT = 1
INDEX = "meshes/picture-index.json"
VERTICES = "meshes/picture-vertices.npy"
NORMALS = "meshes/picture-normals.npy"
TRIANGLES = "meshes/picture-triangles.npy"
EDGES = "meshes/picture-edges.npy"
HULLS = "meshes/picture-hulls.npy"
LEVEL_DIVISORS = (2048, 1024, 512)  # cell = robot size / divisor, finest first
CELL_PX = 2.0  # a level is used when its cell is at most this many final pixels
MIN_TRIANGLES = 12  # a level that keeps fewer (a small part collapsing) reuses the finer level
SKIP_TAGS = ("field", "reference")  # not counted in the robot's size

_CACHE: weakref.WeakKeyDictionary = weakref.WeakKeyDictionary()


def is_closed(mesh: Mesh) -> bool:
    """True when every edge (vertices welded by position) is used by exactly two triangles, in
    opposite directions, and the enclosed volume is positive: a closed, outward-facing surface,
    whose back faces cannot be seen from outside."""
    t = mesh.triangles
    if len(t) == 0:
        return False
    v = mesh.vertices
    scale = float(np.ptp(v, axis=0).max()) or 1.0
    _, weld = np.unique(np.round(v / (scale * 1e-7)).astype(np.int64), axis=0, return_inverse=True)
    wt = weld.reshape(-1)[t]
    d = np.concatenate([wt[:, [0, 1]], wt[:, [1, 2]], wt[:, [2, 0]]])
    d = d[d[:, 0] != d[:, 1]]
    n = int(weld.max()) + 1
    fwd = d[:, 0] * n + d[:, 1]
    rev = d[:, 1] * n + d[:, 0]
    fu, fc = np.unique(fwd, return_counts=True)
    if (fc != 1).any():
        return False
    ru = np.unique(rev)
    if len(fu) != len(ru) or not np.array_equal(fu, ru):
        return False
    p = v[t]
    vol = float(np.einsum("ij,ij->i", p[:, 0], np.cross(p[:, 1], p[:, 2])).sum()) / 6.0
    return vol > 0


def hull_points(v: np.ndarray) -> np.ndarray:
    """The vertices on the convex hull (all of them when the hull cannot be made: flat parts)."""
    v = np.unique(np.asarray(v), axis=0)
    if len(v) <= 8:
        return v
    try:
        from scipy.spatial import ConvexHull

        return v[ConvexHull(v).vertices]
    except Exception:  # noqa: BLE001 (qhull: flat or degenerate input)
        return v


def robot_size_mm(snap) -> float:
    ids, lo, hi = snap.world_boxes(None)
    keep = [k for k, o in enumerate(ids) if not set(snap.occurrences[o].tags) & set(SKIP_TAGS)]
    if keep:
        lo, hi = lo[keep], hi[keep]
    if not len(lo):
        return 1.0
    return float((hi.max(axis=0) - lo.min(axis=0)).max()) or 1.0


def build(snap) -> dict:
    """{levels_mm, components: {id: {closed, levels: [Mesh, ...]}}} for every component with a mesh."""
    size = robot_size_mm(snap)
    cells = [size / d for d in LEVEL_DIVISORS]
    comps = {}
    for cid, comp in snap.components.items():
        if comp.geometry is None or comp.geometry.mesh is None:
            continue
        v, t = snap.local_mesh(cid)
        full = Mesh(np.asarray(v, np.float64), np.asarray(t, np.int64))
        full.feature_edges()
        levels, prev = [], full
        for c in cells:
            m = simplify(full, c)
            if len(m.triangles) < MIN_TRIANGLES and len(prev.triangles) >= len(m.triangles):
                m = prev
            levels.append(m)
            prev = m
        comps[cid] = {"closed": is_closed(full), "levels": levels, "hull": hull_points(v)}
    return {"levels_mm": cells, "components": comps}


def write(root, snap=None) -> dict:
    """Write the picture meshes of a prepared snapshot folder (see the module notes)."""
    t0 = time.perf_counter()
    root = Path(root)
    if snap is None:
        from jig.snapshot.loader import load

        snap = load(root)
    built = build(snap)
    vs, ns, ts, es, hs, index = [], [], [], [], [], {}
    nv = nt = ne = nh = 0
    for cid, c in built["components"].items():
        rows = []
        for m in c["levels"]:
            e = m.feature_edges()
            rows.append([nv, len(m.vertices), nt, len(m.triangles), ne, len(e)])
            vs.append(m.vertices.astype(np.float32))
            ns.append(np.clip(np.rint(m.normals * 127), -127, 127).astype(np.int8))
            ts.append(m.triangles.astype(np.uint32))
            es.append(np.asarray(e, np.float32).reshape(-1, 2, 3))
            nv += len(m.vertices)
            nt += len(m.triangles)
            ne += len(e)
        hs.append(np.asarray(c["hull"], np.float32))
        index[cid] = {"closed": bool(c["closed"]), "hull": [nh, len(c["hull"])], "levels": rows}
        nh += len(c["hull"])
    cat = (lambda xs, shape, dt: np.concatenate(xs).astype(dt) if xs else np.zeros(shape, dt))
    np.save(root / VERTICES, cat(vs, (0, 3), np.float32), allow_pickle=False)
    np.save(root / NORMALS, cat(ns, (0, 3), np.int8), allow_pickle=False)
    np.save(root / TRIANGLES, cat(ts, (0, 3), np.uint32), allow_pickle=False)
    np.save(root / EDGES, cat(es, (0, 2, 3), np.float32), allow_pickle=False)
    np.save(root / HULLS, cat(hs, (0, 3), np.float32), allow_pickle=False)
    coarse = int(np.load(root / "meshes" / "triangles.npy", mmap_mode="r").shape[0])
    (root / INDEX).write_text(json.dumps({"format": FORMAT, "levels_mm": built["levels_mm"],
                                          "coarse_triangles": coarse, "components": index}, separators=(",", ":")), encoding="utf-8")
    _CACHE.pop(snap, None)
    return {"levels_mm": [round(c, 4) for c in built["levels_mm"]], "components": len(index),
            "triangles_per_level": [int(sum(index[c]["levels"][k][3] for c in index))
                                    for k in range(len(LEVEL_DIVISORS))],
            "closed": sum(1 for c in index.values() if c["closed"]), "time_s": round(time.perf_counter() - t0, 2)}


class PictureMeshes:
    """The picture levels of one snapshot, from its files (memory-mapped)."""

    def __init__(self, snap):
        root = Path(snap.root)
        self.levels_mm: list[float] = []
        self._index: dict = {}
        self._meshes: dict[tuple[str, int], Mesh] = {}
        if not ((root / INDEX).is_file() and all((root / p).is_file() for p in (VERTICES, NORMALS, TRIANGLES, EDGES, HULLS))):
            return
        idx = json.loads((root / INDEX).read_text(encoding="utf-8"))
        coarse = np.load(root / "meshes" / "triangles.npy", mmap_mode="r").shape[0]
        if idx.get("format") != FORMAT or idx.get("coarse_triangles") != coarse:
            return  # written for other coarse meshes: not used
        self.levels_mm = [float(c) for c in idx["levels_mm"]]
        self._index = idx["components"]
        self._v = np.load(root / VERTICES, mmap_mode="r")
        self._n = np.load(root / NORMALS, mmap_mode="r")
        self._t = np.load(root / TRIANGLES, mmap_mode="r")
        self._e = np.load(root / EDGES, mmap_mode="r")
        self._h = np.load(root / HULLS, mmap_mode="r")

    @property
    def available(self) -> bool:
        return bool(self._index)

    def closed(self, cid: str) -> bool:
        c = self._index.get(cid)
        return bool(c and c["closed"])

    def hull(self, cid: str) -> np.ndarray | None:
        c = self._index.get(cid)
        if c is None:
            return None
        h0, nh = c["hull"]
        return np.asarray(self._h[h0:h0 + nh], np.float64)

    def level_for(self, cell_mm: float | None) -> int | None:
        """The coarsest level whose cell is at most cell_mm (None: the full coarse mesh)."""
        if cell_mm is None or not self._index:
            return None
        ok = [k for k, c in enumerate(self.levels_mm) if c <= cell_mm]
        return ok[-1] if ok else None

    def mesh(self, cid: str, level: int) -> Mesh | None:
        """A component's picture mesh at a level, in its part frame (None if it has none)."""
        key = (cid, level)
        m = self._meshes.get(key)
        if m is not None:
            return m
        if cid not in self._index:
            return None
        v0, nv, t0, nt, e0, ne = self._index[cid]["levels"][level]
        m = Mesh.__new__(Mesh)
        m.vertices = np.asarray(self._v[v0:v0 + nv], np.float64)
        m.normals = np.asarray(self._n[v0:v0 + nv], np.float64) / 127.0
        m.triangles = np.asarray(self._t[t0:t0 + nt], np.int64)
        m.face_ids = np.full(nt, -1, dtype=np.int64)
        m._edges = np.asarray(self._e[e0:e0 + ne], np.float64)
        m._edge_idx = None
        self._meshes[key] = m
        return m


def for_snapshot(snap) -> PictureMeshes:
    pm = _CACHE.get(snap)
    if pm is None:
        pm = PictureMeshes(snap)
        _CACHE[snap] = pm
    return pm
