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
   can hold a contact point. Those faces are meshed finely (FINE_MM, once per face) and their
   triangles measured against each other in numpy (jig.audit.trimesh). A face pair's triangle
   distance less both meshes' deviation (MESH_SAFETY x FINE_MM each) is a lower bound for it; face
   pairs are measured exactly in order of triangle distance until that bound passes the best
   distance found (or the contact tolerance), and the search stops at the first zero. A face that
   will not mesh is measured against every face of the other part whose box is near. A mesh-only
   part (a hidden part imported as triangles) is its own triangles: its chunks are measured as
   they are, and between two such parts the triangle distance is the answer. (The exact distance
   of two B-spline faces, a thread's or a tyre's, can take seconds; most face pairs whose boxes
   meet are not that close.)
3. Containment. Two surfaces that never meet are either apart or one part lies wholly inside the
   other; a point-in-solid test settles which, whenever one part's box lies inside the other's.

The overlap volume of parts at zero distance is a separate task (overlap_task): a boolean, on the
parts cut to the box they share.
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
_FINE: dict = {}  # (component, face index) -> the face has a fine triangulation


def clear_caches() -> None:
    _OWNER[0] = None
    _CHUNKS.clear()
    _FACES.clear()
    _FINE.clear()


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


def chunks(ctx, cid: str) -> dict:
    """The component's coarse mesh in chunks of CHUNK_TRIANGLES nearby triangles (Z-order of their
    centres), with each chunk's box in the part frame. OpenCascade faces are made per chunk on
    demand."""
    _own(ctx)
    c = _CHUNKS.get(cid)
    if c is None:
        v, t = ctx.snap.local_mesh(cid)
        v = np.asarray(v, dtype=np.float64)
        t = np.asarray(t, dtype=np.int64)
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
            if not b.IsVoid():
                p, q = b.CornerMin(), b.CornerMax()
                fs.append(f)
                lo.append((p.X(), p.Y(), p.Z()))
                hi.append((q.X(), q.Y(), q.Z()))
            exp.Next()
        r = (fs, np.array(lo, dtype=np.float64).reshape(-1, 3), np.array(hi, dtype=np.float64).reshape(-1, 3))
        _FACES[cid] = r
    return r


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


def _pairs_within(lo1, hi1, lo2, hi2, tol: float, block: int = 2048) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Index pairs (i, j) whose boxes are within tol, with the box gap."""
    ii, jj, dd = [], [], []
    for s in range(0, len(lo1), block):
        D = box_gap(lo1[s : s + block, None], hi1[s : s + block, None], lo2[None], hi2[None])
        i, j = np.nonzero(D <= tol)
        ii.append(i + s)
        jj.append(j)
        dd.append(D[i, j])
    if not ii:
        return np.zeros(0, int), np.zeros(0, int), np.zeros(0)
    return np.concatenate(ii), np.concatenate(jj), np.concatenate(dd)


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
    i, j, _ = _pairs_within(la[ka], ha[ka], lb[kb], hb[kb], window)
    if not len(i):
        return None
    ka, kb = ka[np.unique(i)], kb[np.unique(j)]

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
    i, _, _ = _pairs_within(wl, wh, nlo, nhi, grow)
    keep = np.unique(i)
    return keep, wl[keep], wh[keep]


def mesh_only(ctx, cid: str) -> bool:
    """Is the component's geometry a triangle mesh (a hidden part imported as one)? Its coarse mesh
    is then its geometry, exactly."""
    g = ctx.snap.components[cid].geometry
    return bool(g is not None and g.mesh_only)


def _fine(ctx, cid: str, k: int) -> np.ndarray | None:
    """Face k of the component meshed to FINE_MM (once), as triangles (n,3,3) in the part frame;
    None if it would not mesh."""
    key = (cid, k)
    _own(ctx)
    if key not in _FINE:
        from OCP.BRep import BRep_Tool
        from OCP.BRepMesh import BRepMesh_IncrementalMesh
        from OCP.TopLoc import TopLoc_Location
        from OCP.TopoDS import TopoDS

        f = faces(ctx, cid)[0][k]
        BRepMesh_IncrementalMesh(f, FINE_MM, False, 0.25, False)  # one thread: workers run in parallel already
        loc = TopLoc_Location()
        tri = BRep_Tool.Triangulation_s(TopoDS.Face(f), loc)
        out = None
        if tri is not None and tri.NbTriangles() > 0:
            v = np.array([(q.X(), q.Y(), q.Z()) for q in (tri.Node(i) for i in range(1, tri.NbNodes() + 1))])
            t = np.array([tri.Triangle(i).Get() for i in range(1, tri.NbTriangles() + 1)], dtype=np.int64) - 1
            if not loc.IsIdentity():
                m = loc.Transformation()
                R = np.array([[m.Value(r, c) for c in (1, 2, 3)] for r in (1, 2, 3)])
                v = v @ R.T + np.array([m.Value(r, 4) for r in (1, 2, 3)])
            out = v[t]
        _FINE[key] = out
    return _FINE[key]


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
        i, _, _ = _pairs_within(lo, hi, other_lo, other_hi, tol + MESH_SAFETY * pad)
        ks, lo, hi = ks[np.unique(i)], lo[np.unique(i)], hi[np.unique(i)]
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
    pad = ctx.mesh_pad
    stats = {"exact_face_pairs": 0}
    near = near_chunks(ctx, a, b, Pa, Pb, tol + MESH_SAFETY * 2 * pad)
    best = (np.inf, None, None)
    if near is not None:
        A = _side(ctx, a, Pa, near[0], near[1], near[4], near[2], near[3], tol, pad)
        B = _side(ctx, b, Pb, near[2], near[3], near[5], near[0], near[1], tol, pad)
        stats["faces"] = [A["nfaces"], B["nfaces"]]
        best = _closest(ctx, a, b, Pa, Pb, A, B, tol, stats)
    if best[0] <= tol:
        return {"distance_mm": best[0], "point_a": np.asarray(best[1]).tolist(), "point_b": np.asarray(best[2]).tolist(), **stats}
    inner = _inside(ctx, a, b, Pa, Pb)
    if inner is not None:
        p = inner[1]
        return {"distance_mm": 0.0, "point_a": p, "point_b": p, "inside": inner[0], **stats}
    return {"apart": True, "lower_bound_mm": tol if near is not None else tol + MESH_SAFETY * 2 * pad, **stats}


def _closest(ctx, a, b, Pa, Pb, A: dict, B: dict, tol: float, stats: dict):
    """(distance, point on a, point on b) of the closest of the candidate geometry when it is
    within tol (else distance inf or above tol).

    Triangle pairs of the two sides within tol + both deviations are measured in numpy. Between
    mesh-only parts that is the exact answer. Otherwise each triangle pair's distance less both
    deviations is a lower bound for its two faces (a mesh-only part's triangle is its own face),
    and face pairs are measured exactly in order of their triangle distance until the lower bound
    passes the best distance found. Faces that would not mesh are measured against every face of
    the other side whose box is within tol."""
    from OCP.BRepExtrema import BRepExtrema_DistShapeShape
    from OCP.Extrema import Extrema_ExtFlag_MIN

    from jig.audit import geom, trimesh

    best = (np.inf, None, None)
    dev = A["dev"] + B["dev"]
    i = j = d = np.zeros(0)
    if len(A["T"]) and len(B["T"]):
        i, j, d, pa, pb = trimesh.pair_distances(A["T"], B["T"], tol + dev)
        stats["triangle_pairs"] = len(i)
        if len(d) and dev == 0.0:
            k = int(np.argmin(d))
            best = (float(d[k]), pa[k], pb[k])
    ca, cb = ctx.occ[a].component, ctx.occ[b].component

    def face(side, own, tri, P, cid):
        if own < 0:
            return _tri_face(side["T"][tri])
        return geom.place(faces(ctx, cid)[0][own], P)

    jobs = []  # (lower bound, order key, face a, face b)
    if dev > 0.0 and len(d):
        oa, ob = A["own"][i], B["own"][j]
        # one entry per face pair (a mesh-only triangle is its own face): its closest triangle pair
        ka = np.where(oa < 0, -1 - i, oa)
        kb = np.where(ob < 0, -1 - j, ob)
        order = np.lexsort((d, kb, ka))
        first = np.ones(len(order), dtype=bool)
        first[1:] = (ka[order][1:] != ka[order][:-1]) | (kb[order][1:] != kb[order][:-1])
        for n in order[first]:
            jobs.append((float(d[n]) - dev, float(d[n]), ("a", int(oa[n]), int(i[n])), ("b", int(ob[n]), int(j[n]))))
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
    jobs.sort(key=lambda x: (x[1], x[0]))
    stats["face_pairs"] = len(jobs)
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
        if m.IsDone() and m.NbSolution() and m.Value() < best[0]:
            best = (float(m.Value()), geom._pt(m.PointOnShape1(1)), geom._pt(m.PointOnShape2(1)))
    return best


def _inside(ctx, a: str, b: str, Pa, Pb) -> tuple[str, list] | None:
    """(inner occurrence, a point of it) when one part lies inside the other."""
    from jig.audit import geom

    ca, cb = ctx.occ[a].component, ctx.occ[b].component
    for inner, outer, ci, co, Pi, Po in ((a, b, ca, cb, Pa, Pb), (b, a, cb, ca, Pb, Pa)):
        ci_ = chunks(ctx, ci)
        co_ = chunks(ctx, co)
        if not len(ci_["lo"]) or not len(co_["lo"]):
            continue
        li, hi_ = world_boxes(ci_["lo"].min(axis=0), ci_["hi"].max(axis=0), Pi)
        lo_, ho = world_boxes(co_["lo"].min(axis=0), co_["hi"].max(axis=0), Po)
        if np.all(li >= lo_) and np.all(hi_ <= ho):
            p = ci_["v"][0] @ Pi[:3, :3].T + Pi[:3, 3]
            if mesh_only(ctx, co):
                from jig.audit import trimesh

                if trimesh.point_inside(p, _world(co_["v"][co_["t"]], Po)):
                    return inner, p.tolist()
            elif geom.inside(geom.place(ctx.local_shape(co), Po), p):
                return inner, p.tolist()
    return None


def contact_task(ctx, task) -> dict:
    import time

    a, b = task
    t = time.process_time()
    out = contact(ctx, a, b)
    out["cpu_s"] = time.process_time() - t
    return out


def overlap_task(ctx, task) -> dict:
    """Shared volume of two parts at zero distance, and points of the shared solid (for telling a
    fit's ring from a clash)."""
    import time

    from jig.audit import geom

    a, b = task
    t = time.process_time()
    vol, shp = geom.common_local(ctx.shape(a), ctx.shape(b))
    out = {"overlap_mm3": vol}
    if shp is not None and vol > ctx.opt.volume_tol_mm3:
        pts = geom.mesh_points(shp, 0.05)
        if len(pts) <= 20000:  # larger overlaps are meshed again where they are needed
            out["overlap_points"] = np.asarray(pts).tolist()
    out["cpu_s"] = time.process_time() - t
    return out
