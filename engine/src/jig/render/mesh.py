"""Triangle meshes for pictures: tessellate exact shapes, load files, find feature edges.

A `Mesh` keeps, per triangle, the index of the B-rep face it came from (-1 for raw meshes),
so pictures can draw the real CAD edges (borders between faces) instead of every triangle.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from jig.core import JigError


@dataclass
class Mesh:
    """Triangles in mm. `vertices` (N, 3) float64, `triangles` (M, 3) int64.

    `face_ids` (M,) int64: B-rep face index per triangle, or -1 when unknown (raw meshes).
    `normals` (N, 3): optional per-vertex normals, smooth within a face.
    """

    vertices: np.ndarray
    triangles: np.ndarray
    face_ids: np.ndarray | None = None
    normals: np.ndarray | None = None
    _edges: np.ndarray | None = field(default=None, repr=False)
    _edge_idx: np.ndarray | None = field(default=None, repr=False)

    def __post_init__(self) -> None:
        self.vertices = np.asarray(self.vertices, dtype=np.float64).reshape(-1, 3)
        self.triangles = np.asarray(self.triangles, dtype=np.int64).reshape(-1, 3)
        if self.face_ids is None:
            self.face_ids = np.full(len(self.triangles), -1, dtype=np.int64)
        if self.normals is None:
            self.normals = vertex_normals(self.vertices, self.triangles, self.face_ids)

    @property
    def bbox(self) -> tuple[np.ndarray, np.ndarray]:
        if len(self.vertices) == 0:
            z = np.zeros(3)
            return z, z
        return self.vertices.min(axis=0), self.vertices.max(axis=0)

    def feature_edges(self, angle_deg: float = 30.0) -> np.ndarray:
        """Line segments (K, 2, 3) to draw: face borders, open borders and sharp creases."""
        if self._edges is None:
            if len(self.triangles) == 0:
                self._edges = np.zeros((0, 2, 3))
            else:
                self._edge_idx = feature_edge_indices(self, angle_deg)
                self._edges = self.vertices[self._edge_idx]
        return self._edges

    def transformed(self, matrix: np.ndarray) -> Mesh:
        """Copy placed by a 4x4 row-major matrix (part frame to robot frame, mm)."""
        m = np.asarray(matrix, dtype=np.float64).reshape(4, 4)
        r, t = m[:3, :3], m[:3, 3]
        n = self.normals @ r.T
        norm = np.linalg.norm(n, axis=1, keepdims=True)
        n = n / np.where(norm == 0, 1, norm)
        out = Mesh(self.vertices @ r.T + t, self.triangles, self.face_ids, n)
        if self._edges is not None:
            out._edges = self._edges @ r.T + t
        return out


def triangle_normals(vertices: np.ndarray, triangles: np.ndarray) -> np.ndarray:
    v = vertices[triangles]
    n = np.cross(v[:, 1] - v[:, 0], v[:, 2] - v[:, 0])
    norm = np.linalg.norm(n, axis=1, keepdims=True)
    return n / np.where(norm == 0, 1, norm)


def vertex_normals(vertices: np.ndarray, triangles: np.ndarray, face_ids: np.ndarray) -> np.ndarray:
    """Area-weighted vertex normals. Vertices are not shared across B-rep faces (OpenCascade
    meshes each face on its own), so normals stay smooth within a face and sharp across edges.
    For raw meshes (face id -1) every vertex is averaged over its triangles."""
    if len(triangles) == 0:
        return np.zeros_like(vertices)
    v = vertices[triangles]
    n = np.cross(v[:, 1] - v[:, 0], v[:, 2] - v[:, 0])  # length = 2 x area
    acc = np.zeros_like(vertices)
    for k in range(3):
        np.add.at(acc, triangles[:, k], n)
    norm = np.linalg.norm(acc, axis=1, keepdims=True)
    return acc / np.where(norm == 0, 1, norm)


def feature_edges(mesh: Mesh, angle_deg: float = 30.0) -> np.ndarray:
    """Edges worth drawing, as (K, 2, 3) segments (see `feature_edge_indices`)."""
    if len(mesh.triangles) == 0:
        return np.zeros((0, 2, 3))
    return mesh.vertices[feature_edge_indices(mesh, angle_deg)]


def unique_rows(a: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Like np.unique(a, axis=0, return_index=True, return_inverse=True)[1:] for an integer
    (N, k) array, sorted the same way, but by lexsort on the columns (many times faster)."""
    a = np.asarray(a)
    if len(a) == 0:
        return np.zeros(0, np.int64), np.zeros(0, np.int64)
    order = np.lexsort(a.T[::-1])
    s = a[order]
    new = np.ones(len(a), bool)
    new[1:] = (s[1:] != s[:-1]).any(axis=1)
    inv = np.empty(len(a), np.int64)
    inv[order] = np.cumsum(new) - 1
    return order[new], inv


def feature_edge_indices(mesh: Mesh, angle_deg: float = 30.0) -> np.ndarray:
    """Edges worth drawing, as (K, 2) vertex index pairs.

    Vertices are welded by position first. An edge is kept when it borders only one triangle
    (open mesh), when its two triangles come from different B-rep faces (a real CAD edge,
    tangent edges included), or when the angle between its triangles exceeds `angle_deg`.
    Seams inside one face (the join line of a cylinder) are dropped.
    """
    tris = mesh.triangles
    if len(tris) == 0:
        return np.zeros((0, 2), dtype=np.int64)
    verts = mesh.vertices
    scale = float(np.ptp(verts, axis=0).max()) or 1.0
    q = np.round(verts / (scale * 1e-7)).astype(np.int64)
    _, weld = unique_rows(q)
    wt = weld[tris]
    e = np.concatenate([wt[:, [0, 1]], wt[:, [1, 2]], wt[:, [2, 0]]])
    raw = np.concatenate([tris[:, [0, 1]], tris[:, [1, 2]], tris[:, [2, 0]]])
    tri_of = np.tile(np.arange(len(tris)), 3)
    e_sorted = np.sort(e, axis=1)
    keep_nondegenerate = e_sorted[:, 0] != e_sorted[:, 1]
    e_sorted, raw, tri_of = e_sorted[keep_nondegenerate], raw[keep_nondegenerate], tri_of[keep_nondegenerate]
    key = e_sorted[:, 0] * (weld.max() + 1) + e_sorted[:, 1]
    order = np.argsort(key, kind="stable")
    key, raw, tri_of = key[order], raw[order], tri_of[order]
    starts = np.flatnonzero(np.r_[True, key[1:] != key[:-1]])
    counts = np.diff(np.r_[starts, len(key)])
    fn = triangle_normals(verts, tris)
    fid = mesh.face_ids
    cos_lim = np.cos(np.radians(angle_deg))

    keep = counts != 2  # open borders (1) and non-manifold edges (>2)
    for g in np.flatnonzero(counts > 2):  # e.g. two copies of one body: drop shared flat edges
        tt = tri_of[starts[g]:starts[g] + counts[g]]
        dots = np.abs(fn[tt] @ fn[tt[0]])
        keep[g] = bool((dots < cos_lim).any())
    two = np.flatnonzero(counts == 2)
    a, b = tri_of[starts[two]], tri_of[starts[two] + 1]
    different_face = (fid[a] != fid[b]) & (fid[a] >= 0)
    sharp = np.einsum("ij,ij->i", fn[a], fn[b]) < cos_lim
    keep[two] = different_face | sharp
    return raw[starts[keep]]


def simplify(mesh: Mesh, cell_mm: float) -> Mesh:
    """A lighter copy for pictures drawn at a scale where `cell_mm` is under a pixel.

    Vertex clustering: vertices are grouped by a grid of `cell_mm` cubes, and within a cube by
    the direction of their normal (so a sharp edge inside a cube stays sharp). Every group in a
    cube takes the cube's mean position, so the surface stays as closed as it was; each group
    keeps the mean of its normals. Triangles that collapse are dropped. The feature edges are
    the original mesh's, with their ends moved to the same cube positions and repeats dropped,
    so the drawn edges are the same lines to within a cell."""
    v, t = mesh.vertices, mesh.triangles
    if len(t) == 0 or cell_mm <= 0:
        return mesh
    cell_key = np.floor(v / cell_mm).astype(np.int64)
    first, cell_of = unique_rows(cell_key)
    ncell = len(first)
    cnt = np.bincount(cell_of, minlength=ncell).astype(np.float64)
    pos = np.stack([np.bincount(cell_of, v[:, k], ncell) for k in range(3)], axis=1) / cnt[:, None]
    bucket = np.rint(mesh.normals * 1.5).astype(np.int64) + 2  # 0..4 per axis, about 40 degrees
    code = cell_of * 125 + bucket[:, 0] * 25 + bucket[:, 1] * 5 + bucket[:, 2]
    groups, group_of = np.unique(code, return_inverse=True)
    group_of = group_of.reshape(-1)
    ng = len(groups)
    nsum = np.stack([np.bincount(group_of, mesh.normals[:, k], ng) for k in range(3)], axis=1)
    nrm = nsum / np.maximum(np.linalg.norm(nsum, axis=1, keepdims=True), 1e-12)
    gv = pos[groups // 125]
    gt = group_of[t]
    gc = (groups // 125)[gt]  # the cube of each corner: two corners in one cube collapse the triangle
    keep = (gc[:, 0] != gc[:, 1]) & (gc[:, 1] != gc[:, 2]) & (gc[:, 0] != gc[:, 2])
    gt = gt[keep]
    used, inv = np.unique(gt.reshape(-1), return_inverse=True)
    out = Mesh.__new__(Mesh)
    out.vertices = gv[used]
    out.triangles = inv.reshape(-1, 3).astype(np.int64)
    out.face_ids = np.full(len(out.triangles), -1, dtype=np.int64)
    out.normals = nrm[used]
    edges = mesh.feature_edges()
    if len(edges):
        idx = feature_edge_indices(mesh) if mesh._edge_idx is None else mesh._edge_idx
        ec = cell_of[idx]
        ec = ec[ec[:, 0] != ec[:, 1]]
        ec = np.sort(ec, axis=1)
        ec = ec[unique_rows(ec)[0]]
        out._edges = pos[ec]
    else:
        out._edges = np.zeros((0, 2, 3))
    out._edge_idx = None
    return out


def tessellate(shape, tolerance_mm: float | None = None, angle_deg: float = 12.0) -> Mesh:
    """Mesh an exact shape with OpenCascade. Default tolerance is 0.1% of the shape's size."""
    from OCP.BRep import BRep_Tool
    from OCP.BRepMesh import BRepMesh_IncrementalMesh
    from OCP.TopAbs import TopAbs_REVERSED
    from OCP.TopLoc import TopLoc_Location

    wrapped = shape.wrapped if hasattr(shape, "wrapped") else shape
    if tolerance_mm is None:
        bb = shape.bounding_box()
        diag = float(np.linalg.norm([bb.size.X, bb.size.Y, bb.size.Z]))
        tolerance_mm = max(diag * 1e-3, 1e-3)
    BRepMesh_IncrementalMesh(wrapped, tolerance_mm, False, np.radians(angle_deg), True)
    verts, tris, fids = [], [], []
    offset = 0
    for i, face in enumerate(shape.faces()):
        loc = TopLoc_Location()
        poly = BRep_Tool.Triangulation_s(face.wrapped, loc)
        if poly is None:
            continue
        trsf = loc.Transformation()
        n = poly.NbNodes()
        pts = np.empty((n, 3))
        for j in range(n):
            p = poly.Node(j + 1).Transformed(trsf)
            pts[j] = (p.X(), p.Y(), p.Z())
        m = poly.NbTriangles()
        t = np.empty((m, 3), dtype=np.int64)
        for j in range(m):
            tri = poly.Triangle(j + 1)
            t[j] = (tri.Value(1), tri.Value(2), tri.Value(3))
        t -= 1
        if face.wrapped.Orientation() == TopAbs_REVERSED:
            t = t[:, [0, 2, 1]]
        verts.append(pts)
        tris.append(t + offset)
        fids.append(np.full(m, i, dtype=np.int64))
        offset += n
    if not verts:
        raise JigError("empty_shape", "the shape has no faces to draw")
    return Mesh(np.concatenate(verts), np.concatenate(tris), np.concatenate(fids))


def load_shape(path: str | Path):
    """Read a .brep or .step/.stp file into a build123d shape."""
    p = Path(path)
    if not p.exists():
        raise JigError("file_not_found", f"no file at {p}", path=str(p))
    suffix = p.suffix.lower()
    import build123d as bd

    if suffix == ".brep":
        return bd.import_brep(str(p))
    if suffix in (".step", ".stp"):
        return bd.import_step(str(p))
    raise JigError("unsupported_file", f"cannot read {suffix} files; use .brep or .step",
                   path=str(p), supported=[".brep", ".step", ".stp"])


def load_stl(path: str | Path) -> Mesh:
    """Read a binary or ASCII STL into a Mesh (raw, no face ids)."""
    p = Path(path)
    data = p.read_bytes()
    if len(data) >= 84:
        n = int(np.frombuffer(data[80:84], dtype="<u4")[0])
        if 84 + 50 * n == len(data):
            rec = np.frombuffer(data[84:], dtype=np.dtype([("n", "<f4", 3), ("v", "<f4", (3, 3)),
                                                            ("a", "<u2")]))
            v = rec["v"].reshape(-1, 3).astype(np.float64)
            return Mesh(v, np.arange(len(v)).reshape(-1, 3))
    text = data.decode("ascii", errors="replace").split()
    pts = [tuple(map(float, text[i + 1:i + 4])) for i, w in enumerate(text) if w == "vertex"]
    v = np.array(pts, dtype=np.float64).reshape(-1, 3)
    return Mesh(v, np.arange(len(v)).reshape(-1, 3))
