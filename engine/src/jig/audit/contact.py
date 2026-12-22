"""Saved-pose contact of two parts, fast on dense robots.

The exact distance between two whole parts is slow when either has thousands of faces (threads,
tyres, plates full of holes): OpenCascade compares every pair of faces and edges whose boxes meet,
and a real robot has thousands of part pairs whose boxes meet. Most of them do not touch, and those
that touch do so over a few faces. So the question "do these two parts touch, and where" is
answered in stages, each exact about what it rules out:

1. Mesh. The snapshot's coarse meshes lie within the mesh tolerance d of the exact surfaces. They
   are cut into chunks of nearby triangles; chunks whose boxes come within the window
   w = contact tolerance + MESH_SAFETY x (da + db) of the other part become OpenCascade
   triangulations, and OpenCascade's triangle proximity search names the chunks of each part that
   come within w of the other. If none do, no point of one surface is within the contact
   tolerance of the other, so the parts do not touch (MESH_SAFETY allows for a mesh a little
   further from its surface than asked).
2. Faces. Only the faces of each part whose boxes meet a near chunk (grown by MESH_SAFETY x d)
   can hold a contact point, and of those only the ones whose surfaces do not keep them apart
   (surface_bounds). They are meshed finely (FINE_MM, once per face); OpenCascade's triangle search
   picks out the faces that may be near (it misses none, but names some that are not), and the
   triangles of those are measured in numpy (jig.audit.trimesh). A face pair's triangle distance less
   both meshes' deviation (MESH_SAFETY x FINE_MM each) is a lower bound for it; face pairs are
   measured exactly in order of triangle distance until that bound passes the best distance found
   (or the contact tolerance), and the search stops at the first zero. A face that will not mesh is
   stood in for by the patch of surface it is trimmed from. A mesh-only
   part (a hidden part imported as triangles) is its own triangles: its chunks are measured as
   they are, and between two such parts the triangle distance is the answer. (The exact distance
   of two B-spline faces, a thread's or a tyre's, can take seconds; most face pairs whose boxes
   meet are not that close.)
3. Containment. Two surfaces that never meet are either apart or one part lies wholly inside the
   other; a point-in-solid test settles which, for each solid whose own points all lie in the other's box.

Whether parts at zero distance overlap is a separate task (overlap_task, jig.audit.shared).
"""

from __future__ import annotations

import numpy as np

MESH_SAFETY = 1.5  # the window allows each mesh to stray 1.5 times its tolerance from its surface
FINE_MM = 0.03  # second stage: the candidate faces alone, meshed this finely
CHUNK_TRIANGLES = 128
TOUCH_MM = 1e-7  # a distance this small is zero: the parts touch or overlap


# ---------------------------------------------------------------- per-process caches
# Keyed by component id, so they hold for one snapshot only: an overlay (the pipeline's fit stage)
# reuses ids such as "fin" with new geometry. _own(ctx) clears them when another snapshot uses them,
# and jig.audit.run clears them at its start and end.

_OWNER: list = [None]  # weak reference to the snapshot the caches were filled from
_CHUNKS: dict = {}  # component -> chunked coarse mesh
_FACES: dict = {}  # component -> (faces, lo, hi) in the part frame
_ANALYTIC: dict = {}  # component -> per face: plane, cylinder, cone, sphere or torus
_FINE: dict = {}  # (component, face index) -> its fine triangles
_MESHED: dict = {}  # (component, face index) -> the face (or the patch it lies on) with its fine mesh
_COVER: dict = {}  # component -> (triangles that cover it when its coarse mesh has a gap, else None; faces stood in for)
_CLOSED: dict = {}  # component -> its whole closed mesh (closed_mesh)
_SHRUNK: dict = {}  # component -> the same drawn in a little (shrunk_mesh)
_SURF: dict = {}  # component -> per face: plane or cylinder (origin, direction, radius), face tolerance
_PIECES: dict = {}  # component -> per solid: its points furthest along each axis
_CLASSIFIER: dict = {}  # component -> OpenCascade's point-in-solid classifier


def clear_caches() -> None:
    _OWNER[0] = None
    _CHUNKS.clear()
    _FACES.clear()
    _ANALYTIC.clear()
    _FINE.clear()
    _COVER.clear()
    _MESHED.clear()
    _CLOSED.clear()
    _SHRUNK.clear()
    _SURF.clear()
    _PIECES.clear()
    _CLASSIFIER.clear()


def _own(ctx) -> None:
    """Clear the caches if they were filled from another snapshot than ctx's."""
    import weakref

    ref = _OWNER[0]
    if ref is None or ref() is not ctx.snap:
        clear_caches()
        try:
            _OWNER[0] = weakref.ref(ctx.snap)
        except TypeError:  # not weakly referenceable: keep nothing between calls
            _OWNER[0] = None


def _own(ctx) -> None:
    """Clear the caches if they were filled from another snapshot than ctx's."""
    import weakref

    ref = _OWNER[0]
    if ref is None or ref() is not ctx.snap:
        clear_caches()
        try:
            _OWNER[0] = weakref.ref(ctx.snap)
        except TypeError:  # not weakly referenceable: keep nothing between calls
            _OWNER[0] = None


def _morton(q: np.ndarray) -> np.ndarray:
    """Interleave three 10-bit integer coordinates into one key (Z-order)."""
    out = np.zeros(len(q), dtype=np.int64)
    for bit in range(10):
        for axis in range(3):
            out |= ((q[:, axis] >> bit) & 1).astype(np.int64) << (3 * bit + axis)
    return out


def covering_mesh(ctx, cid: str) -> tuple[np.ndarray, np.ndarray]:
    """The component's coarse mesh (vertices, triangles), with nothing of the part left out.

    A few faces of real parts do not mesh, or mesh with a piece missing, and the snapshot's mesh then has
    a gap (26 of a real robot's 365 parts): another part could touch the face there with no triangle
    near. A part whose mesh is not closed is meshed again here, and each face that does not mesh, or lies
    at a gap, is covered by the whole patch of surface it is trimmed from, which contains it; one that has
    no such mesh either, by its box. So "no triangle within the window" always means that the part is not there."""
    from jig.audit import trimesh

    v, t = ctx.snap.local_mesh(cid)
    v, t = np.asarray(v, dtype=np.float64), np.asarray(t, dtype=np.int64)
    if mesh_only(ctx, cid):
        return v, t
    if cid not in _COVER:
        f = _scratch(ctx, cid, "cover")  # told once per audit, not once per worker process
        kept = _read(f)
        if kept is None:
            T, n = (np.zeros((0, 3, 3)), 0) if trimesh.closed(v[t]) else _gap_cover(ctx, cid)
            kept = np.concatenate([np.full((1, 3, 3), float(n)), T])  # the count, then the triangles (none: no gap)
            _write(f, kept)
        _COVER[cid] = (kept[1:] if len(kept) > 1 else None, int(kept[0, 0, 0]))
    T = _COVER[cid][0]
    return (v, t) if T is None else (T.reshape(-1, 3), np.arange(3 * len(T)).reshape(-1, 3))


def open_meshes(ctx, *occ_ids: str) -> dict[str, int]:
    """Of these parts, those whose snapshot mesh has a gap: component -> faces that a patch or a box
    stands in for (0: every face meshed when it was tried again)."""
    cids = {ctx.occ[o].component for o in occ_ids}
    return {c: _COVER[c][1] for c in sorted(cids) if _COVER.get(c, (None, 0))[0] is not None}


def _gap_cover(ctx, cid: str) -> tuple[np.ndarray, int]:
    """Triangles near every point of the part's surface, also where a face does not mesh (covering_mesh),
    and the number of faces that a patch or a box stands in for."""
    from OCP.BRep import BRep_Tool
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace
    from OCP.BRepTools import BRepTools

    from jig.audit import geom, trimesh

    shape = ctx.local_shape(cid)
    fs = geom.faces(shape)
    meshes = geom.face_triangles(shape, ctx.mesh_pad, 0.5)
    whole = [m for m in meshes if m is not None]
    own = np.repeat([k for k, m in enumerate(meshes) if m is not None], [len(m) for m in whole]) if whole else np.zeros(0, int)
    gaps = set(own[trimesh.open_triangles(np.concatenate(whole))].tolist()) if whole else set()
    out = [np.zeros((0, 3, 3)), *whole]
    for k, f in enumerate(fs):
        if meshes[k] is not None and k not in gaps:
            continue
        T = None
        try:
            patch = BRepBuilderAPI_MakeFace(BRep_Tool.Surface_s(f), *BRepTools.UVBounds_s(f), 1e-6)
            T = geom.face_triangles(patch.Face(), ctx.mesh_pad, 0.5)[0] if patch.IsDone() else None
        except Exception:  # noqa: BLE001 - a surface the kernel cannot bound: its box does
            T = None
        if T is None:
            lo, hi = geom.bbox(f, optimal=False)
            c = np.array([[x, y, z] for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])])
            q = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
            T = np.array([c[[a, b, d]] for a, b, d, e in q] + [c[[a, d, e]] for a, b, d, e in q])
        out.append(T)
    return np.concatenate(out), len(out) - 1 - len(whole)


def chunks(ctx, cid: str) -> dict:
    """The component's coarse mesh in chunks of CHUNK_TRIANGLES nearby triangles (Z-order of their
    centres), with each chunk's box in the part frame. OpenCascade faces are made per chunk on
    demand."""
    _own(ctx)
    c = _CHUNKS.get(cid)
    if c is None:
        v, t = covering_mesh(ctx, cid)
        if len(t):
            cent = v[t].mean(axis=1)
            lo, hi = cent.min(axis=0), cent.max(axis=0)
            q = ((cent - lo) / max(float((hi - lo).max()), 1e-9) * 1023).astype(np.int64)
            t = t[np.argsort(_morton(q), kind="stable")]
        n = (len(t) + CHUNK_TRIANGLES - 1) // CHUNK_TRIANGLES
        tv = v[t] if len(t) else np.zeros((0, 3, 3))
        clo = np.array([tv[k * CHUNK_TRIANGLES : (k + 1) * CHUNK_TRIANGLES].reshape(-1, 3).min(axis=0) for k in range(n)]).reshape(-1, 3)
        chi = np.array([tv[k * CHUNK_TRIANGLES : (k + 1) * CHUNK_TRIANGLES].reshape(-1, 3).max(axis=0) for k in range(n)]).reshape(-1, 3)
        c = {"v": v, "t": t, "lo": clo, "hi": chi, "faces": {}}
        _CHUNKS[cid] = c
    return c


def _chunk_face(c: dict, k: int):
    f = c["faces"].get(k)
    if f is None:
        from OCP.BRep import BRep_Builder
        from OCP.gp import gp_Pnt
        from OCP.Poly import Poly_Triangle, Poly_Triangulation
        from OCP.TopoDS import TopoDS_Face

        tri = c["t"][k * CHUNK_TRIANGLES : (k + 1) * CHUNK_TRIANGLES]
        used, local = np.unique(tri, return_inverse=True)
        local = local.reshape(-1, 3) + 1
        pt = Poly_Triangulation(len(used), len(tri), False, False)
        for i, (x, y, z) in enumerate(c["v"][used].tolist(), 1):
            pt.SetNode(i, gp_Pnt(x, y, z))
        for i, (a, b, d) in enumerate(local.tolist(), 1):
            pt.SetTriangle(i, Poly_Triangle(a, b, d))
        f = TopoDS_Face()
        BRep_Builder().MakeFace(f, pt)
        c["faces"][k] = f
    return f


def faces(ctx, cid: str) -> tuple[list, np.ndarray, np.ndarray]:
    """The exact faces of a component and their boxes, in the part frame."""
    _own(ctx)
    r = _FACES.get(cid)
    if r is None:
        from OCP.Bnd import Bnd_Box
        from OCP.BRepBndLib import BRepBndLib
        from OCP.TopAbs import TopAbs_FACE
        from OCP.TopExp import TopExp_Explorer

        fs, lo, hi = [], [], []
        exp = TopExp_Explorer(ctx.local_shape(cid), TopAbs_FACE)
        while exp.More():
            f = exp.Current()
            b = Bnd_Box()
            BRepBndLib.Add_s(f, b, False)
            fs.append(f)
            if b.IsVoid():  # the kernel cannot bound it: it may be anywhere in the part
                p, q = ctx.snap.local_box(cid)
                lo.append(tuple(map(float, p)))
                hi.append(tuple(map(float, q)))
            else:
                p, q = b.CornerMin(), b.CornerMax()
                lo.append((p.X(), p.Y(), p.Z()))
                hi.append((q.X(), q.Y(), q.Z()))
            exp.Next()
        r = (fs, np.array(lo, dtype=np.float64).reshape(-1, 3), np.array(hi, dtype=np.float64).reshape(-1, 3))
        _FACES[cid] = r
    return r


def analytic(ctx, cid: str) -> np.ndarray:
    """Per face of the component: is it a plane, cylinder, cone, sphere or torus (whose exact
    distances are quick), rather than a B-spline or other freeform surface?"""
    _own(ctx)
    r = _ANALYTIC.get(cid)
    if r is None:
        from OCP.BRepAdaptor import BRepAdaptor_Surface
        from OCP.GeomAbs import (
            GeomAbs_Cone,
            GeomAbs_Cylinder,
            GeomAbs_Plane,
            GeomAbs_Sphere,
            GeomAbs_Torus,
        )
        from OCP.TopoDS import TopoDS

        kinds = {GeomAbs_Plane, GeomAbs_Cylinder, GeomAbs_Cone, GeomAbs_Sphere, GeomAbs_Torus}
        r = np.array([BRepAdaptor_Surface(TopoDS.Face(f)).GetType() in kinds for f in faces(ctx, cid)[0]], dtype=bool)
        _ANALYTIC[cid] = r
    return r


PLANE, CYLINDER = 1, 2


def surfaces(ctx, cid: str) -> dict:
    """Per face of the component, in the part frame: kind (PLANE, CYLINDER or 0), a point and the
    normal or axis direction, the radius, and the face's tolerance (how far it may lie off its
    surface)."""
    _own(ctx)
    r = _SURF.get(cid)
    if r is None:
        from OCP.BRep import BRep_Tool
        from OCP.BRepAdaptor import BRepAdaptor_Surface
        from OCP.GeomAbs import GeomAbs_Cylinder, GeomAbs_Plane
        from OCP.TopoDS import TopoDS

        fs = faces(ctx, cid)[0]
        n = len(fs)
        r = {"kind": np.zeros(n, dtype=np.int8), "o": np.zeros((n, 3)), "d": np.zeros((n, 3)), "r": np.zeros(n), "tol": np.zeros(n)}
        for k, f in enumerate(fs):
            face = TopoDS.Face(f)
            s = BRepAdaptor_Surface(face)
            t = s.GetType()
            if t == GeomAbs_Plane:
                ax = s.Plane().Axis()
                r["kind"][k] = PLANE
            elif t == GeomAbs_Cylinder:
                c = s.Cylinder()
                ax = c.Axis()
                r["kind"][k], r["r"][k] = CYLINDER, c.Radius()
            else:
                continue
            p, d = ax.Location(), ax.Direction()
            r["o"][k] = (p.X(), p.Y(), p.Z())
            r["d"][k] = (d.X(), d.Y(), d.Z())
            r["tol"][k] = BRep_Tool.Tolerance_s(face)
        _SURF[cid] = r
    return r


PARALLEL_EPS = 1e-12  # 1 - |cos| below this: parallel (within 1.4e-6 rad)
SURFACE_MARGIN_MM = 1e-3  # taken off every surface bound, for what PARALLEL_EPS lets through


def surface_bounds(ctx, ca: str, fa: np.ndarray, Pa: np.ndarray, cb: str, fb: np.ndarray, Pb: np.ndarray) -> np.ndarray:
    """A lower bound on the distance between face fa[k] of A and face fb[k] of B from their
    surfaces alone (0 where none is known): parallel planes are as far apart as the planes; a
    cylinder whose axis is parallel to a plane is the axis's distance from the plane less the
    radius from it; parallel cylinders are at least the gap between their circles in section
    (coaxial ones: the difference of their radii). True of any face on those surfaces."""
    SA, SB = surfaces(ctx, ca), surfaces(ctx, cb)
    ka, kb = SA["kind"][fa], SB["kind"][fb]
    out = np.zeros(len(fa))
    m = (ka > 0) & (kb > 0)
    if not m.any():
        return out
    Ra, Rb = Pa[:3, :3], Pb[:3, :3]
    oa = SA["o"][fa] @ Ra.T + Pa[:3, 3]
    ob = SB["o"][fb] @ Rb.T + Pb[:3, 3]
    da, db = SA["d"][fa] @ Ra.T, SB["d"][fb] @ Rb.T
    ra, rb = SA["r"][fa], SB["r"][fb]
    cos = np.abs((da * db).sum(axis=1))
    w = ob - oa
    pp = m & (ka == PLANE) & (kb == PLANE) & (cos > 1 - PARALLEL_EPS)
    out[pp] = np.abs((w[pp] * da[pp]).sum(axis=1))
    pc = m & (ka == PLANE) & (kb == CYLINDER) & (cos < np.sqrt(PARALLEL_EPS))
    out[pc] = np.abs((w[pc] * da[pc]).sum(axis=1)) - rb[pc]
    cp = m & (ka == CYLINDER) & (kb == PLANE) & (cos < np.sqrt(PARALLEL_EPS))
    out[cp] = np.abs((w[cp] * db[cp]).sum(axis=1)) - ra[cp]
    cc = m & (ka == CYLINDER) & (kb == CYLINDER) & (cos > 1 - PARALLEL_EPS)
    perp = w[cc] - (w[cc] * da[cc]).sum(axis=1)[:, None] * da[cc]
    dist = np.linalg.norm(perp, axis=1)
    out[cc] = np.maximum(dist - ra[cc] - rb[cc], np.abs(ra[cc] - rb[cc]) - dist)
    out -= SA["tol"][fa] + SB["tol"][fb] + SURFACE_MARGIN_MM
    return np.maximum(out, 0.0)


# ---------------------------------------------------------------- boxes

def world_boxes(lo: np.ndarray, hi: np.ndarray, m: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Boxes in the part frame moved by a placement: boxes that contain the moved boxes."""
    c = (lo + hi) / 2
    e = (hi - lo) / 2
    R = m[:3, :3]
    cw = c @ R.T + m[:3, 3]
    ew = e @ np.abs(R).T
    return cw - ew, cw + ew


def box_gap(lo1, hi1, lo2, hi2) -> np.ndarray:
    g = np.maximum(np.maximum(lo1 - hi2, lo2 - hi1), 0.0)
    return np.sqrt((g * g).sum(axis=-1))


BOX_PAIRS = 250_000  # box pairs compared at a time


def _box_blocks(lo1, hi1, lo2, hi2, tol: float):
    """(start, i, j, gap) of the index pairs whose boxes are within tol, for blocks of the first
    boxes small enough that at most about BOX_PAIRS pairs are compared at once."""
    block = max(1, BOX_PAIRS // max(1, len(lo2)))
    for s in range(0, len(lo1), block):
        D = box_gap(lo1[s : s + block, None], hi1[s : s + block, None], lo2[None], hi2[None])
        i, j = np.nonzero(D <= tol)
        yield i + s, j, D[i, j]


def _pairs_within(lo1, hi1, lo2, hi2, tol: float, most: int | None = None) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Index pairs (i, j) whose boxes are within tol, with the box gap; it may stop once it has
    more than `most`."""
    ii, jj, dd = [np.zeros(0, int)], [np.zeros(0, int)], [np.zeros(0)]
    n = 0
    for i, j, d in _box_blocks(lo1, hi1, lo2, hi2, tol):
        ii.append(i)
        jj.append(j)
        dd.append(d)
        n += len(i)
        if most is not None and n > most:
            break
    return np.concatenate(ii), np.concatenate(jj), np.concatenate(dd)


def _any_within(lo1, hi1, lo2, hi2, tol: float) -> tuple[np.ndarray, np.ndarray]:
    """Indices of the first boxes within tol of any second box, and of the second within tol of any
    first. (The pairs themselves, of which there can be millions, are not kept.)"""
    m1, m2 = np.zeros(len(lo1), dtype=bool), np.zeros(len(lo2), dtype=bool)
    for i, j, _ in _box_blocks(lo1, hi1, lo2, hi2, tol):
        m1[i] = True
        m2[j] = True
    return np.nonzero(m1)[0], np.nonzero(m2)[0]


# ---------------------------------------------------------------- stages

def near_chunks(ctx, a: str, b: str, Pa: np.ndarray, Pb: np.ndarray, window: float) -> tuple | None:
    """World boxes (lo a, hi a, lo b, hi b) and indices (a, b) of the mesh chunks of a and of b that
    come within `window` of the other part's mesh, or None when no chunk does."""
    from OCP.BRep import BRep_Builder
    from OCP.BRepExtrema import BRepExtrema_ShapeProximity
    from OCP.TopoDS import TopoDS_Compound

    from jig.audit import geom

    ca, cb = chunks(ctx, ctx.occ[a].component), chunks(ctx, ctx.occ[b].component)
    la, ha = world_boxes(ca["lo"], ca["hi"], Pa)
    lb, hb = world_boxes(cb["lo"], cb["hi"], Pb)
    if not len(la) or not len(lb):
        return None
    ka = np.nonzero(box_gap(la, ha, lb.min(axis=0), hb.max(axis=0)) <= window)[0]
    kb = np.nonzero(box_gap(lb, hb, la.min(axis=0), ha.max(axis=0)) <= window)[0]
    if not len(ka) or not len(kb):
        return None
    i, j = _any_within(la[ka], ha[ka], lb[kb], hb[kb], window)
    if not len(i):
        return None
    ka, kb = ka[i], kb[j]

    def compound(c, ks, P):
        comp = TopoDS_Compound()
        bld = BRep_Builder()
        bld.MakeCompound(comp)
        for k in ks:
            bld.Add(comp, _chunk_face(c, int(k)))
        return geom.place(comp, P)

    prox = BRepExtrema_ShapeProximity(window)
    if not (prox.LoadShape1(compound(ca, ka, Pa)) and prox.LoadShape2(compound(cb, kb, Pb))):
        raise RuntimeError("mesh proximity search could not load the meshes")
    prox.Perform()
    if not prox.IsDone():  # OpenCascade's IsDone: some triangles came within the window
        return None
    m1, m2 = prox.OverlapSubShapes1(), prox.OverlapSubShapes2()
    na = [n for n in range(len(ka)) if m1.IsBound(n)]
    nb = [n for n in range(len(kb)) if m2.IsBound(n)]
    if not na or not nb:
        return None
    return la[ka[na]], ha[ka[na]], lb[kb[nb]], hb[kb[nb]], ka[na], kb[nb]


def _faces_near(ctx, o: str, P: np.ndarray, nlo: np.ndarray, nhi: np.ndarray, grow: float):
    _, lo, hi = faces(ctx, ctx.occ[o].component)
    wl, wh = world_boxes(lo, hi, P)
    keep, _ = _any_within(wl, wh, nlo, nhi, grow)
    return keep, wl[keep], wh[keep]


def mesh_only(ctx, cid: str) -> bool:
    """Is the component's geometry a triangle mesh (a hidden part imported as one)? Its coarse mesh
    is then its geometry, exactly."""
    g = ctx.snap.components[cid].geometry
    return bool(g is not None and g.mesh_only)


def _meshed(ctx, cid: str, k: int):
    """Face k of the component carrying a FINE_MM mesh (made once; it stays on the face). A face
    that will not mesh (a few small cones on real parts) is stood in for by the whole patch of
    surface it is trimmed from, which contains it: the patch can only be nearer than the face.
    None if neither meshes."""
    _own(ctx)
    key = (cid, k)
    if key not in _MESHED:
        from OCP.BRep import BRep_Tool
        from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace
        from OCP.BRepMesh import BRepMesh_IncrementalMesh
        from OCP.BRepTools import BRepTools
        from OCP.TopLoc import TopLoc_Location
        from OCP.TopoDS import TopoDS

        def mesh(f):
            BRepMesh_IncrementalMesh(f, FINE_MM, False, 0.25, False)  # one thread: workers run in parallel already
            tri = BRep_Tool.Triangulation_s(TopoDS.Face(f), TopLoc_Location())
            return f if tri is not None and tri.NbTriangles() > 0 else None

        f = TopoDS.Face(faces(ctx, cid)[0][k])
        out = mesh(f)
        if out is None:
            u0, u1, v0, v1 = BRepTools.UVBounds_s(f)
            patch = BRepBuilderAPI_MakeFace(BRep_Tool.Surface_s(f), u0, u1, v0, v1, 1e-6)
            out = mesh(patch.Face()) if patch.IsDone() else None
        _MESHED[key] = out
    return _MESHED[key]


def _fine(ctx, cid: str, k: int) -> np.ndarray | None:
    """The fine mesh of face k of the component (_meshed) as triangles (n,3,3) in the part frame;
    None if it has none."""
    _own(ctx)
    key = (cid, k)
    if key not in _FINE:
        from OCP.BRep import BRep_Tool
        from OCP.TopLoc import TopLoc_Location
        from OCP.TopoDS import TopoDS

        f, out = _meshed(ctx, cid, k), None
        if f is not None:
            loc = TopLoc_Location()
            tri = BRep_Tool.Triangulation_s(TopoDS.Face(f), loc)
            v = np.array([(q.X(), q.Y(), q.Z()) for q in (tri.Node(i) for i in range(1, tri.NbNodes() + 1))])
            t = np.array([tri.Triangle(i).Get() for i in range(1, tri.NbTriangles() + 1)], dtype=np.int64) - 1
            if not loc.IsIdentity():
                m = loc.Transformation()
                R = np.array([[m.Value(r, c) for c in (1, 2, 3)] for r in (1, 2, 3)])
                v = v @ R.T + np.array([m.Value(r, 4) for r in (1, 2, 3)])
            out = v[t]
        _FINE[key] = out
    return _FINE[key]


def closed_mesh(ctx, cid: str) -> np.ndarray | None:
    """The whole component as one closed, outward-oriented triangle mesh (n,3,3) in the part frame: a
    mesh-only part's own triangles, or an exact part meshed in one go (its faces then share the
    points of their common edges, which faces meshed one by one need not). None when no closed mesh
    of it can be made. Made once."""
    _own(ctx)
    if cid not in _CLOSED:
        from jig.audit import trimesh

        if mesh_only(ctx, cid):
            v, t = ctx.snap.local_mesh(cid)
            T = np.asarray(v, dtype=np.float64)[np.asarray(t, dtype=np.int64)]
            T = T if trimesh.closed(T) else None
        else:
            T = _kept(ctx, cid)
        _CLOSED[cid] = T
    return _CLOSED[cid]


def _kept(ctx, cid: str) -> np.ndarray | None:
    """An exact part's closed mesh, made by the first process of this audit that needs it and read
    by the others (Options.scratch_dir, removed when the audit ends)."""
    from jig.audit import geom, shared

    f = _scratch(ctx, cid, "mesh")
    T = _read(f, mapped=True)
    if T is not None:
        return T if len(T) else None
    T = geom.solid_triangles(ctx.local_shape(cid), shared.MESH_MM)
    _write(f, np.zeros((0, 3, 3)) if T is None else T)
    return T


def _scratch(ctx, cid: str, what: str):
    import hashlib
    from pathlib import Path

    if not ctx.opt.scratch_dir:
        return None
    return Path(ctx.opt.scratch_dir) / f"{hashlib.sha256(cid.encode()).hexdigest()[:24]}.{what}.npy"


def _read(f, mapped: bool = False) -> np.ndarray | None:
    """What another process of this audit has kept in the file; None when there is nothing to be read."""
    if f is None or not f.is_file():
        return None
    try:
        return np.load(f, mmap_mode="r" if mapped else None)  # mapped: one copy in memory, whichever processes use it
    except (OSError, ValueError, EOFError):  # EOFError: an empty file
        return None


def _write(f, a: np.ndarray) -> None:
    """Keep an array for the other processes of this audit. Only a saving: a file that cannot be written costs
    them the work again, and never a measurement. (Windows does not replace a file that another process has
    mapped: two made the same mesh, and a third was reading the first one's.)"""
    import os

    if f is None or f.is_file():
        return
    part = f.with_name(f"{os.getpid()}.{f.name}")
    try:
        np.save(part, a)
        os.replace(part, f)  # whole or not there at all, whoever else is writing it
    except OSError:
        try:
            part.unlink(missing_ok=True)
        except OSError:
            pass  # it goes with the folder


def shrunk_mesh(ctx, cid: str) -> np.ndarray | None:
    """closed_mesh drawn in by meshsolid.SHRINK_MM (once)."""
    if cid not in _SHRUNK:
        from jig.audit import meshsolid

        T = closed_mesh(ctx, cid)
        _SHRUNK[cid] = None if T is None else meshsolid.shrunk(T)
    return _SHRUNK[cid]


def normals_at(ctx, o: str, P: np.ndarray, point) -> list[np.ndarray]:
    """World normals of the faces of a placed part that a point lies on; none for a mesh-only part."""
    from jig.audit import geom

    cid = ctx.occ[o].component
    if point is None or mesh_only(ctx, cid):
        return []
    p = np.linalg.inv(P)[:3] @ np.append(np.asarray(point, dtype=float), 1.0)
    fs, lo, hi = faces(ctx, cid)
    near = np.nonzero(np.all((p >= lo - 1e-3) & (p <= hi + 1e-3), axis=1))[0]
    return [P[:3, :3] @ n for k in near if (n := geom.face_normal(fs[k], p, 1e-3)) is not None]


def _world(T: np.ndarray, P: np.ndarray) -> np.ndarray:
    return T @ P[:3, :3].T + P[:3, 3]


def _side(ctx, o: str, P, near_lo, near_hi, chunk_idx, other_lo, other_hi, tol: float, pad: float):
    """One part's geometry near the other, as triangles in the world frame: for a mesh-only part,
    the triangles of its near chunks (exact; owner -1); otherwise its faces near the other part,
    meshed finely (owner: face index), with the faces that would not mesh listed apart."""
    cid = ctx.occ[o].component
    if mesh_only(ctx, cid):
        c = chunks(ctx, cid)
        rows = np.concatenate([np.arange(k * CHUNK_TRIANGLES, min((k + 1) * CHUNK_TRIANGLES, len(c["t"]))) for k in chunk_idx])
        return {"T": _world(c["v"][c["t"][rows]], P), "own": np.full(len(rows), -1), "dev": 0.0, "bad": [], "nfaces": len(rows)}
    ks, lo, hi = _faces_near(ctx, o, P, near_lo, near_hi, MESH_SAFETY * pad)
    if len(ks):
        # the other part's chunk boxes are of its coarse mesh, which may lie up to its mesh
        # tolerance inside its surface
        i, _ = _any_within(lo, hi, other_lo, other_hi, tol + MESH_SAFETY * pad)
        ks, lo, hi = ks[i], lo[i], hi[i]
    Ts, own, bad = [], [], []
    for k, l_, h_ in zip(ks.tolist(), lo, hi):
        T = _fine(ctx, cid, k)
        if T is None:
            bad.append((k, l_, h_))
        else:
            Ts.append(_world(T, P))
            own.append(np.full(len(T), k))
    T = np.concatenate(Ts) if Ts else np.zeros((0, 3, 3))
    return {"T": T, "own": np.concatenate(own) if own else np.zeros(0, int), "dev": MESH_SAFETY * FINE_MM, "bad": bad, "nfaces": len(ks)}


def _tri_face(T: np.ndarray):
    """A planar face of one triangle (world frame)."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakePolygon
    from OCP.gp import gp_Pnt

    poly = BRepBuilderAPI_MakePolygon(*[gp_Pnt(*map(float, p)) for p in T], True)
    return BRepBuilderAPI_MakeFace(poly.Wire(), True).Face()


def contact(ctx, a: str, b: str, Pa: np.ndarray | None = None, Pb: np.ndarray | None = None) -> dict:
    """Do a and b touch in the saved pose (or at the given placements)? Returns
    {"distance_mm", "point_a", "point_b"} with the exact minimum distance when it is within the
    contact tolerance; otherwise {"apart": True, "lower_bound_mm"}. A part wholly inside the other
    gives distance 0 with "inside": the occurrence id of the inner part."""


    Pa = ctx.placement(a) if Pa is None else Pa
    Pb = ctx.placement(b) if Pb is None else Pb
    tol = ctx.opt.contact_tol_mm
    stats = {"exact_face_pairs": 0}
    try:
        best = _staged(ctx, a, b, Pa, Pb, tol, stats)
    except NotMeasured as e:
        return {"not_measured": str(e), **stats}
    if gaps := open_meshes(ctx, a, b):
        stats["open_meshes"] = gaps
    inner = _inside(ctx, a, b, Pa, Pb) if best[0] > TOUCH_MM else None  # surfaces apart: one may hold the other
    if inner is not None:
        p = inner[1]
        return {"distance_mm": 0.0, "point_a": p, "point_b": p, "inside": inner[0], **stats}
    if best[0] <= tol:
        return {"distance_mm": best[0], "point_a": np.asarray(best[1]).tolist(), "point_b": np.asarray(best[2]).tolist(), **stats}
    return {"apart": True, "lower_bound_mm": tol, **stats}


class NotMeasured(RuntimeError):
    """The kernel could not measure a distance that decides whether two parts touch."""


def _staged(ctx, a, b, Pa, Pb, tol: float, stats: dict):
    """(distance, point on a, point on b) of the two surfaces when they come within tol (stages 1
    and 2); otherwise a distance above tol (or inf). When the kernel cannot measure some of the faces
    that decide it, the two whole parts are measured; if that fails too: NotMeasured, never "apart"."""
    from jig.audit import geom

    stats.pop("failed_face_pairs", None)
    best = _stages(ctx, a, b, Pa, Pb, tol, stats)
    if stats.get("failed_face_pairs") and best[0] > TOUCH_MM:
        try:
            d = geom.distance(ctx.shape(a, placement=Pa), ctx.shape(b, placement=Pb))
        except Exception as e:
            raise NotMeasured(f"the kernel could not measure {stats['failed_face_pairs']} of the face pairs near each other") from e
        if d.distance_mm < best[0]:
            best = (d.distance_mm, d.point_a, d.point_b)
    return best


def _stages(ctx, a, b, Pa, Pb, tol: float, stats: dict):
    pad = ctx.mesh_pad
    near = near_chunks(ctx, a, b, Pa, Pb, tol + MESH_SAFETY * 2 * pad)
    if near is None:
        return (np.inf, None, None)
    if not mesh_only(ctx, ctx.occ[a].component) and not mesh_only(ctx, ctx.occ[b].component):
        return _closest_faces(ctx, a, b, Pa, Pb, near, tol, pad, stats)
    A = _side(ctx, a, Pa, near[0], near[1], near[4], near[2], near[3], tol, pad)
    B = _side(ctx, b, Pb, near[2], near[3], near[5], near[0], near[1], tol, pad)
    stats["faces"] = [A["nfaces"], B["nfaces"]]
    return _closest(ctx, a, b, Pa, Pb, A, B, tol, stats)


# ---------------------------------------------------------------- any placement, any window

REP_CHUNKS = 64  # chunks of each part nearest the other's box, whose vertices bound the mesh distance
LIGHT_FACE_PAIRS = 20_000  # analytic parts with at most this many face pairs: OpenCascade directly


class Dist:
    """A distance between two parts: exact (with the closest points) or a lower bound."""

    __slots__ = ("distance_mm", "exact", "point_a", "point_b")

    def __init__(self, distance_mm: float, point_a=None, point_b=None, exact: bool = True) -> None:
        self.distance_mm = float(distance_mm)
        self.point_a = None if point_a is None else np.asarray(point_a, dtype=float)
        self.point_b = None if point_b is None else np.asarray(point_b, dtype=float)
        self.exact = exact


def _mesh_distance(ctx, ca: str, cb: str, Pa, Pb, la, ha, lb, hb):
    """Exact distance between the two coarse meshes (world chunk boxes given), with its points."""
    from jig.audit import trimesh

    A, B = chunks(ctx, ca), chunks(ctx, cb)
    boxA, boxB = (la.min(axis=0), ha.max(axis=0)), (lb.min(axis=0), hb.max(axis=0))
    ga, gb = box_gap(la, ha, *boxB), box_gap(lb, hb, *boxA)
    # an upper bound: the closest two vertices among the chunks nearest the other part's box
    ra = np.argsort(ga, kind="stable")[:REP_CHUNKS]
    rb = np.argsort(gb, kind="stable")[:REP_CHUNKS]
    va = _world(A["v"][A["t"][ra * CHUNK_TRIANGLES].reshape(-1)], Pa)
    vb = _world(B["v"][B["t"][rb * CHUNK_TRIANGLES].reshape(-1)], Pb)
    U = float(np.sqrt(((va[:, None] - vb[None]) ** 2).sum(-1).min())) + 1e-9
    ka, kb = np.nonzero(ga <= U)[0], np.nonzero(gb <= U)[0]
    i, j = _any_within(la[ka], ha[ka], lb[kb], hb[kb], U)
    ka, kb = ka[i], kb[j]

    def tris(c, ks, P):
        rows = np.concatenate([np.arange(k * CHUNK_TRIANGLES, min((k + 1) * CHUNK_TRIANGLES, len(c["t"]))) for k in ks])
        return _world(c["v"][c["t"][rows]], P)

    r = trimesh.mesh_distance(tris(A, ka, Pa), tris(B, kb, Pb), U, bound=True)
    if r is None:  # cannot happen: two vertices are U apart
        raise RuntimeError("mesh distance search found nothing within its own upper bound")
    return r


def mesh_gap(ctx, a: str, b: str) -> tuple[float, np.ndarray, np.ndarray, float]:
    """(distance between the coarse meshes of two parts in the saved pose, its two points, how far
    it can be from the true distance either way). Quick at any distance."""
    ca, cb = ctx.occ[a].component, ctx.occ[b].component
    Pa, Pb = ctx.placement(a), ctx.placement(b)
    A, B = chunks(ctx, ca), chunks(ctx, cb)
    if not len(A["t"]) or not len(B["t"]):  # no mesh: only the exact shapes can tell
        from jig.audit import geom

        x = geom.distance(ctx.shape(a), ctx.shape(b))
        return x.distance_mm, x.point_a, x.point_b, 0.0
    d, pa, pb = _mesh_distance(ctx, ca, cb, Pa, Pb, *world_boxes(A["lo"], A["hi"], Pa), *world_boxes(B["lo"], B["hi"], Pb))
    dev = MESH_SAFETY * ctx.mesh_pad * ((not mesh_only(ctx, ca)) + (not mesh_only(ctx, cb)))
    return float(d), pa, pb, dev


def _light(ctx, ca: str, cb: str) -> bool:
    fa, fb = analytic(ctx, ca), analytic(ctx, cb)
    return len(fa) * len(fb) <= LIGHT_FACE_PAIRS and bool(fa.all()) and bool(fb.all())


def distance(ctx, a: str, b: str, Pa: np.ndarray, Pb: np.ndarray, window: float, exact: bool = False, overlaps=None) -> Dist:
    """Distance between two parts at the given placements: exact when it is at most `window` (or
    always, with exact=True), otherwise a lower bound of at least `window` (exact False). A part wholly
    inside the other is at distance 0. Cheap when the parts are far apart: their mesh boxes, then
    their coarse meshes, bound the distance from below (less both meshes' deviation); only parts
    within the window are measured exactly (the stages of `contact`). Two parts of few analytic
    faces are measured exactly by OpenCascade straight away. overlaps(), if given, is asked first
    when the coarse meshes of two heavier parts cross: True (a shared volume, found by the caller)
    means distance 0 without the exact search, which is slowest between surfaces that cross."""
    ca, cb = ctx.occ[a].component, ctx.occ[b].component
    A, B = chunks(ctx, ca), chunks(ctx, cb)
    if not len(A["t"]) or not len(B["t"]):  # no mesh to bound with
        from jig.audit import geom

        d = geom.distance(geom.place(ctx.local_shape(ca), Pa), geom.place(ctx.local_shape(cb), Pb))
        return Dist(d.distance_mm, d.point_a, d.point_b)
    moa, mob = mesh_only(ctx, ca), mesh_only(ctx, cb)
    if not moa and not mob and _light(ctx, ca, cb):
        # few analytic faces (a bearing, a plate): OpenCascade's own search is quick, even between
        # surfaces at one distance all round (an arm turning on a bearing), where meshes are not
        from jig.audit import geom

        d = geom.distance(geom.place(ctx.local_shape(ca), Pa), geom.place(ctx.local_shape(cb), Pb))
        r = Dist(0.0, d.point_a, d.point_a) if d.inside else Dist(d.distance_mm, d.point_a, d.point_b)
    else:
        dev = MESH_SAFETY * ctx.mesh_pad * ((not moa) + (not mob))
        la, ha = world_boxes(A["lo"], A["hi"], Pa)
        lb, hb = world_boxes(B["lo"], B["hi"], Pb)
        g0 = float(box_gap(la.min(axis=0), ha.max(axis=0), lb.min(axis=0), hb.max(axis=0)))
        if not exact and g0 - dev > window:
            return Dist(g0 - dev, exact=False)
        r = _measured(ctx, a, b, ca, cb, Pa, Pb, la, ha, lb, hb, moa, mob, dev, window, exact, overlaps)
    if r.distance_mm > TOUCH_MM:  # the surfaces are apart: one part may still hold the other
        inner = _inside(ctx, a, b, Pa, Pb)
        if inner is not None:
            return Dist(0.0, inner[1], inner[1])
    return r


def _measured(ctx, a, b, ca, cb, Pa, Pb, la, ha, lb, hb, moa: bool, mob: bool, dev: float, window: float, exact: bool, overlaps=None) -> Dist:
    """distance(), from the coarse meshes and then the stages of `contact`."""
    dm, pa, pb = _mesh_distance(ctx, ca, cb, Pa, Pb, la, ha, lb, hb)
    if dm <= 0.0 and overlaps is not None and not (moa and mob) and overlaps():
        return Dist(0.0, pa, pb)  # a shared volume: the solids meet
    if moa and mob:
        r = Dist(dm, pa, pb)
    elif not exact and dm - dev > window:
        r = Dist(dm - dev, exact=False)
    else:
        w = dm + dev + 1e-9  # the surfaces are no farther apart than this
        if moa or mob:
            w += MESH_SAFETY * FINE_MM  # the exact side is measured on its fine mesh
        if not exact:
            w = min(w, window)
        best = _staged(ctx, a, b, Pa, Pb, w, {"exact_face_pairs": 0})
        if best[0] > w and not exact and w < window:  # a coarse mesh further off than allowed for: look in the whole window
            w = window
            best = _staged(ctx, a, b, Pa, Pb, w, {"exact_face_pairs": 0})
        if best[0] <= w:
            r = Dist(best[0], best[1], best[2])
        elif exact:  # cannot happen: the surfaces lie within w of the meshes
            raise RuntimeError("exact distance search found nothing within the mesh distance")
        else:
            r = Dist(max(window, dm - dev), exact=False)
    return r


def _closest_faces(ctx, a, b, Pa, Pb, near, tol: float, pad: float, stats: dict):
    """(distance, point on a, point on b) of two exact parts when it is within tol (else a distance
    above tol, or inf).

    Face pairs whose boxes or surfaces (surface_bounds) keep them farther apart than tol need no
    more. The faces of the others are meshed finely, and OpenCascade's triangle search names those
    whose meshes may come within tol plus both meshes' deviation: it is quick and misses none, but
    also names some that are farther apart. The triangles of the named faces are measured in numpy
    (trimesh); a face pair's triangle distance less both deviations is a lower bound for its exact
    distance, and face pairs are measured exactly in order of triangle distance until that bound
    passes the best distance found. The search stops at the first zero. A face that will not mesh at
    all is measured against every face of the other part whose box is within tol."""
    from OCP.BRep import BRep_Builder
    from OCP.BRepExtrema import BRepExtrema_ShapeProximity
    from OCP.TopoDS import TopoDS_Compound

    from jig.audit import geom, trimesh

    ca, cb = ctx.occ[a].component, ctx.occ[b].component
    ka, la, ha = _faces_near(ctx, a, Pa, near[0], near[1], MESH_SAFETY * pad)
    kb, lb, hb = _faces_near(ctx, b, Pb, near[2], near[3], MESH_SAFETY * pad)
    ua, ub = np.zeros(len(ka), dtype=bool), np.zeros(len(kb), dtype=bool)
    for i, j, _ in _box_blocks(la, ha, lb, hb, tol):
        keep = surface_bounds(ctx, ca, ka[i], Pa, cb, kb[j], Pb) <= tol
        ua[i[keep]] = True
        ub[j[keep]] = True
        stats["surface_pairs"] = stats.get("surface_pairs", 0) + int((~keep).sum())
    ka, la, ha, kb, lb, hb = ka[ua], la[ua], ha[ua], kb[ub], lb[ub], hb[ub]
    stats["faces"] = [len(ka), len(kb)]
    best = (np.inf, None, None)
    if not len(ka) or not len(kb):
        return best
    mesh_a, mesh_b = [_meshed(ctx, ca, int(k)) for k in ka], [_meshed(ctx, cb, int(k)) for k in kb]
    oka, okb = np.array([f is not None for f in mesh_a]), np.array([f is not None for f in mesh_b])
    placed: dict = {}

    def face(side, own, tri, P, cid):
        k = (cid, own, P is Pa)
        f = placed.get(k)
        if f is None:
            f = placed[k] = geom.place(faces(ctx, cid)[0][own], P)
        return f

    def measure(jobs, best):
        return _measure_jobs(jobs, best, face, {}, {}, Pa, Pb, ca, cb, tol, stats)

    ma, mb = np.nonzero(oka)[0], np.nonzero(okb)[0]
    dev = 2 * MESH_SAFETY * FINE_MM
    if len(ma) and len(mb):
        def compound(meshes, P):
            comp = TopoDS_Compound()
            bld = BRep_Builder()
            bld.MakeCompound(comp)
            for f in meshes:
                bld.Add(comp, geom.place(f, P))
            return comp

        prox = BRepExtrema_ShapeProximity(tol + dev)
        if not (prox.LoadShape1(compound([mesh_a[k] for k in ma], Pa)) and prox.LoadShape2(compound([mesh_b[k] for k in mb], Pb))):
            raise RuntimeError("mesh proximity search could not load the fine meshes")
        prox.Perform()
        if prox.IsDone():  # OpenCascade's IsDone: some triangles may be within the distance
            m1, m2 = prox.OverlapSubShapes1(), prox.OverlapSubShapes2()
            na = [int(ka[k]) for n, k in enumerate(ma) if m1.IsBound(n)]
            nb = [int(kb[k]) for n, k in enumerate(mb) if m2.IsBound(n)]
            if na and nb:
                TA, TB = [_world(_fine(ctx, ca, k), Pa) for k in na], [_world(_fine(ctx, cb, k), Pb) for k in nb]
                own_a, own_b = np.repeat(na, [len(t) for t in TA]), np.repeat(nb, [len(t) for t in TB])
                TA, TB = np.concatenate(TA), np.concatenate(TB)

                def near_faces(slack: float) -> list:
                    p, q, d = trimesh.owner_distances(TA, TB, own_a, own_b, tol + dev, slack)
                    return [(float(x) - dev, float(x), ("a", int(f), -1), ("b", int(g), -1)) for f, g, x in zip(p, q, d)]

                # the surfaces are within dev of the meshes: no farther apart than the closest triangles
                # plus dev, so face pairs whose triangles are 2 dev beyond those cannot be the closest
                jobs = near_faces(2 * dev + 1e-6)
                best = measure(jobs, best)
                if jobs and best[0] > jobs[0][1] + dev:  # not where the meshes had it: leave nothing out
                    best = measure(near_faces(np.inf), best)
    if not (oka.all() and okb.all()) and best[0] > TOUCH_MM:
        jobs = []
        for i, j, g in _box_blocks(la, ha, lb, hb, tol):
            bad = ~(oka[i] & okb[j])
            jobs += [(float(x), float(x), ("a", int(ka[p]), -1), ("b", int(kb[q]), -1)) for p, q, x in zip(i[bad], j[bad], g[bad])]
        best = measure(jobs, best)
    return best


def _closest(ctx, a, b, Pa, Pb, A: dict, B: dict, tol: float, stats: dict):
    """(distance, point on a, point on b) of the closest of the candidate geometry when it is
    within tol (else distance inf or above tol).

    Triangle pairs of the two sides within tol + both deviations are measured in numpy. Between
    mesh-only parts that is the exact answer. Otherwise each triangle pair's distance less both
    deviations is a lower bound for its two faces (a mesh-only part's triangle is its own face),
    and face pairs are measured exactly in order of their triangle distance until the lower bound
    passes the best distance found. Faces that would not mesh are measured against every face of
    the other side whose box is within tol.

    Between a mesh-only part and an exact one, the triangle distance is the answer (within the
    exact side's fine-mesh deviation): the mesh is all there is of the one part, so an exact search
    against each of its triangles (thousands of tiny faces) would cost much and say no more.
    Findings that involve a mesh-only part are marked approximate (jig.audit.run)."""

    from jig.audit import geom, trimesh

    best = (np.inf, None, None)
    dev = A["dev"] + B["dev"]
    approximate = A["dev"] == 0.0 or B["dev"] == 0.0
    if approximate and len(A["T"]) and len(B["T"]):
        found = trimesh.mesh_distance(A["T"], B["T"], tol + dev)
        if found is not None:
            best = found
            if dev > 0.0:
                stats["approximate"] = True
    ca, cb = ctx.occ[a].component, ctx.occ[b].component

    def face(side, own, tri, P, cid):
        if own < 0:
            return _tri_face(side["T"][tri])
        return geom.place(faces(ctx, cid)[0][own], P)

    def near_faces(slack: float) -> list:
        """The face pairs whose fine meshes come within tol + dev, and within slack of the closest two."""
        fa_, fb_, d = trimesh.owner_distances(A["T"], B["T"], A["own"], B["own"], tol + dev, slack)
        return [(float(x) - dev, float(x), ("a", int(p), -1), ("b", int(q), -1)) for p, q, x in zip(fa_, fb_, d)]

    jobs = []  # (lower bound, order key, face a, face b)
    if not approximate:
        # the surfaces are within dev of the meshes: no farther apart than the closest triangles
        # plus dev, so face pairs whose triangles are 2 dev beyond those cannot be the closest
        jobs = near_faces(2 * dev + 1e-6)
    closest = jobs[0][1] if jobs else np.inf
    for side, other, tag in ((A, B, "a"), (B, A, "b")):
        for k, l_, h_ in side["bad"]:
            lo_o, hi_o = other["T"].min(axis=1), other["T"].max(axis=1)
            gaps = box_gap(l_, h_, lo_o, hi_o) if len(lo_o) else np.zeros(0)
            seen = set()
            for n in np.nonzero(gaps <= tol)[0].tolist():
                key = int(other["own"][n]) if other["own"][n] >= 0 else -1 - n
                if key in seen:
                    continue
                seen.add(key)
                mine = (tag, k, -1)
                theirs = ("b" if tag == "a" else "a", int(other["own"][n]), n)
                jobs.append((float(gaps[n]), float(gaps[n]), *((mine, theirs) if tag == "a" else (theirs, mine))))
        for k, l_, h_ in side["bad"]:
            for k2, l2, h2 in other["bad"]:
                if tag == "a" and float(box_gap(l_, h_, l2, h2)) <= tol:
                    jobs.append((float(box_gap(l_, h_, l2, h2)), 0.0, ("a", k, -1), ("b", k2, -1)))
    best = _measure_jobs(jobs, best, face, A, B, Pa, Pb, ca, cb, tol, stats)
    if best[0] > closest + dev:  # not where the meshes had it: leave nothing out
        best = _measure_jobs(near_faces(np.inf), best, face, A, B, Pa, Pb, ca, cb, tol, stats)
    return best


def _measure_jobs(jobs: list, best: tuple, face, A: dict, B: dict, Pa, Pb, ca: str, cb: str, tol: float, stats: dict):
    """The closest of `best` and the face pairs in jobs, (lower bound, order key, face a, face b),
    measured exactly in order while their lower bounds allow."""
    from OCP.BRepExtrema import BRepExtrema_DistShapeShape
    from OCP.Extrema import Extrema_ExtFlag_MIN

    from jig.audit import geom

    jobs.sort(key=lambda x: (x[1], x[0]))
    stats["face_pairs"] = max(stats.get("face_pairs", 0), len(jobs))
    for lb, _, fa_, fb_ in jobs:
        if lb > min(best[0], tol) or best[0] <= TOUCH_MM:
            continue
        sa = face(A, fa_[1], fa_[2], Pa, ca)
        sb = face(B, fb_[1], fb_[2], Pb, cb)
        m = BRepExtrema_DistShapeShape()
        m.LoadS1(sa)
        m.LoadS2(sb)
        m.SetFlag(Extrema_ExtFlag_MIN)
        m.Perform()
        stats["exact_face_pairs"] += 1
        if not (m.IsDone() and m.NbSolution()):
            stats["failed_face_pairs"] = stats.get("failed_face_pairs", 0) + 1
        elif m.Value() < best[0]:
            best = (float(m.Value()), geom._pt(m.PointOnShape1(1)), geom._pt(m.PointOnShape2(1)))
    return best


def _pieces(ctx, cid: str) -> list[np.ndarray]:
    """For each solid of a component (each connected sheet of a mesh-only one): the points of it
    furthest along each axis (up to 6), part frame."""
    _own(ctx)
    r = _PIECES.get(cid)
    if r is None:
        from OCP.BRep import BRep_Tool
        from OCP.TopAbs import TopAbs_VERTEX
        from OCP.TopExp import TopExp_Explorer
        from OCP.TopoDS import TopoDS

        from jig.audit import geom

        clouds = []
        if not mesh_only(ctx, cid):
            for s in geom.solids(ctx.local_shape(cid)):
                pts = []
                exp = TopExp_Explorer(s, TopAbs_VERTEX)
                while exp.More():
                    p = BRep_Tool.Pnt_s(TopoDS.Vertex(exp.Current()))
                    pts.append((p.X(), p.Y(), p.Z()))
                    exp.Next()
                clouds.append(np.array(pts, dtype=np.float64).reshape(-1, 3))
        if not clouds or not all(len(c) for c in clouds):  # a mesh, a shell, or a solid with no vertices
            c = chunks(ctx, cid)
            clouds = _sheets(c["v"], c["t"])
        r = [c[np.unique(np.concatenate([c.argmin(axis=0), c.argmax(axis=0)]))] for c in clouds]
        _PIECES[cid] = r
    return r


def _sheets(v: np.ndarray, t: np.ndarray) -> list[np.ndarray]:
    """The vertices of each connected sheet of a triangle mesh (vertices at one place are one)."""
    if not len(t):
        return []
    _, weld = np.unique(np.round(v, 6), axis=0, return_inverse=True)
    w = weld.reshape(-1)[t]
    label = np.arange(int(w.max()) + 1)
    while True:  # each vertex takes the lowest label of its triangles, until nothing changes
        low = label[w].min(axis=1)
        new = label.copy()
        for k in range(3):
            np.minimum.at(new, w[:, k], low)
        new = new[new]
        if np.array_equal(new, label):
            break
        label = new
    of = label[w[:, 0]]
    return [v[np.unique(t[of == s])] for s in np.unique(of)]


def _holds(ctx, cid: str, pts: np.ndarray) -> bool:
    """Is a piece whose surface stays clear of the component's surface inside it? `pts` are points of
    the piece (component frame). All of it is inside or none of it, so every point must lie in the
    component's own box (cheap, and exact: nothing is rotated), and then one point decides."""
    c = chunks(ctx, cid)
    if not len(c["lo"]):
        return False
    pad = 0.0 if mesh_only(ctx, cid) else MESH_SAFETY * ctx.mesh_pad  # the box is the coarse mesh's
    if np.any(pts < c["lo"].min(axis=0) - pad) or np.any(pts > c["hi"].max(axis=0) + pad):
        return False
    if not mesh_only(ctx, cid):
        from OCP.BRepClass3d import BRepClass3d_SolidClassifier
        from OCP.gp import gp_Pnt
        from OCP.TopAbs import TopAbs_IN, TopAbs_OUT

        cl = _CLASSIFIER.get(cid)
        if cl is None:
            cl = _CLASSIFIER[cid] = BRepClass3d_SolidClassifier(ctx.local_shape(cid))
        for p in pts:
            cl.Perform(gp_Pnt(*map(float, p)), 1e-7)
            if cl.State() == TopAbs_IN:
                return True
            if cl.State() == TopAbs_OUT:
                return False
    from jig.audit import trimesh

    # a mesh, or a solid the kernel could not classify any of the points against
    T = c["v"][c["t"]]
    votes = [trimesh.point_inside(p, T) for p in pts[:3]]
    return 2 * sum(votes) > len(votes)


def _inside(ctx, a: str, b: str, Pa, Pb) -> tuple[str | None, list] | None:
    """(inner occurrence, a point of it) when one part, or one solid of it, lies inside the other;
    None when none does. The occurrence is None when only some of its solids are inside: the volume
    they share is then not the whole part's, and must be measured. Only for parts whose surfaces are
    apart. (Boxes are never compared after a rotation, which grows them: a rod lying diagonally in a
    block used to look as if it stuck out.)"""
    ca, cb = ctx.occ[a].component, ctx.occ[b].component
    for inner, ci, co, Pi, Po in ((a, ca, cb, Pa, Pb), (b, cb, ca, Pb, Pa)):
        M = np.linalg.inv(Po) @ Pi  # the inner part's frame to the outer's
        pieces = _pieces(ctx, ci)
        held = [p for p in pieces if _holds(ctx, co, p @ M[:3, :3].T + M[:3, 3])]
        if held:
            return (inner if len(held) == len(pieces) else None), (held[0][0] @ Pi[:3, :3].T + Pi[:3, 3]).tolist()
    return None


def contact_task(ctx, task) -> dict:
    import time

    a, b = task
    t = time.process_time()
    out = contact(ctx, a, b)
    out["cpu_s"] = time.process_time() - t
    return out


def overlap_task(ctx, task) -> dict:
    """Whether two parts at zero distance overlap (jig.audit.shared): their shared volume (NaN when it
    is not known, with why), how deep an overlap may be that was not found, and points of the shared
    solid (for telling a fit's ring from a clash)."""
    import time

    from jig.audit import shared

    a, b = task
    t = time.process_time()
    o = shared.overlap(ctx, a, b)
    return {**_overlap_result(o), "cpu_s": time.process_time() - t}


def mesh_overlap_task(ctx, task) -> dict:
    """The same without the kernel's boolean, for a pair that ran past its time (shared.without_kernel)."""
    import time

    from jig.audit import shared

    t = time.process_time()
    return {**_overlap_result(shared.without_kernel(ctx, *task)), "cpu_s": time.process_time() - t}


def _overlap_result(o) -> dict:
    out = {"overlap_mm3": o.volume_mm3, "below_mm": o.below_mm, "approximate": o.approximate, "why": o.why,
           **({"way": o.way.tolist()} if o.way is not None else {})}
    if o.overlapping:
        pts = o.points()
        if len(pts) <= 20000:  # larger overlaps are meshed again where they are needed
            out["overlap_points"] = np.asarray(pts).tolist()
    return out
