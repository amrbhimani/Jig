"""Exact geometry for the audit, on OpenCascade: distance, overlap, overlap depth, round features.

Everything here works on raw ``TopoDS_Shape`` objects in the robot frame (mm). Import lazily:
this module loads the kernel.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
from OCP.Bnd import Bnd_Box
from OCP.BRep import BRep_Builder, BRep_Tool
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.BRepBndLib import BRepBndLib
from OCP.BRepExtrema import BRepExtrema_DistShapeShape
from OCP.BRepGProp import BRepGProp, BRepGProp_Face
from OCP.BRepMesh import BRepMesh_IncrementalMesh
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
from OCP.Extrema import Extrema_ExtFlag_MIN
from OCP.GeomAbs import GeomAbs_Cylinder, GeomAbs_Plane
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt, gp_Trsf, gp_Vec
from OCP.GProp import GProp_GProps
from OCP.TopAbs import TopAbs_FACE, TopAbs_SOLID
from OCP.TopExp import TopExp_Explorer
from OCP.TopLoc import TopLoc_Location
from OCP.TopoDS import TopoDS, TopoDS_Compound, TopoDS_Shape

VOLUME_TOL_MM3 = 1e-3  # an overlap smaller than this is numerical noise of a contact


def unwrap(shape) -> TopoDS_Shape:
    return getattr(shape, "wrapped", shape)


def place(shape, m: np.ndarray) -> TopoDS_Shape:
    """A shape moved by a 4x4 row-major matrix (shares geometry with the input)."""
    t = gp_Trsf()
    t.SetValues(*[float(x) for x in np.asarray(m, dtype=np.float64)[:3].reshape(12)])
    return unwrap(shape).Moved(TopLoc_Location(t))


def translated(shape, v) -> TopoDS_Shape:
    t = gp_Trsf()
    t.SetTranslation(gp_Vec(float(v[0]), float(v[1]), float(v[2])))
    return unwrap(shape).Moved(TopLoc_Location(t))


def _pt(p) -> np.ndarray:
    return np.array([p.X(), p.Y(), p.Z()], dtype=np.float64)


@dataclass
class Dist:
    distance_mm: float
    point_a: np.ndarray
    point_b: np.ndarray
    inside: bool  # one shape lies inside the other


def distance(a, b) -> Dist:
    """Exact minimum distance between two shapes, with the closest points."""
    d = BRepExtrema_DistShapeShape()
    d.LoadS1(unwrap(a))
    d.LoadS2(unwrap(b))
    d.SetFlag(Extrema_ExtFlag_MIN)  # the minimum only: about twice as fast as the default
    d.Perform()
    if not d.IsDone() or d.NbSolution() == 0:
        raise RuntimeError("distance computation failed")
    return Dist(float(d.Value()), _pt(d.PointOnShape1(1)), _pt(d.PointOnShape2(1)), bool(d.InnerSolution()))


def volume(shape) -> float:
    p = GProp_GProps()
    BRepGProp.VolumeProperties_s(unwrap(shape), p)
    return float(p.Mass())


def volume_centroid(shape) -> tuple[float, np.ndarray]:
    p = GProp_GProps()
    BRepGProp.VolumeProperties_s(unwrap(shape), p)
    return float(p.Mass()), _pt(p.CentreOfMass())


@dataclass
class Common:
    """What a boolean says two shapes share. proven is False when the kernel reported an error or a
    warning, or gave no number: then the volume may be anything, and a zero means nothing."""

    volume_mm3: float
    shape: TopoDS_Shape | None
    proven: bool
    why: str = ""


def boolean_common(a, b, *, fuzzy_mm: float = 0.0) -> Common:
    """The shared solid of two shapes, by OpenCascade's boolean.

    Non-destructive: by default the kernel raises tolerances inside the shapes it is given, and we use
    one shape again and again (a plate reused for 81 booleans went from 1e-7 to 3 mm, and a third of
    the later volumes were wrong or zero). BOPAlgo_BOP rather than BRepAlgoAPI_Common, because only the
    first passes on the kernel's warnings. Parts of several bodies are taken body by body: with
    bodies that overlap one another, the kernel gives nothing for the whole part. Oriented boxes
    prefilter the sub-shapes that can interfere (2 to 3 times faster on real parts, same result)."""
    sa, sb = solids(a), solids(b)
    if len(sa) <= 1 and len(sb) <= 1:
        return _common_of(a, b, fuzzy_mm)
    ba, bb = [_box(s) for s in sa], [_box(s) for s in sb]
    parts: list[tuple[int, int, Common]] = []
    for i, x in enumerate(sa):
        for j, y in enumerate(sb):
            if ba[i].IsVoid() or bb[j].IsVoid() or not ba[i].IsOut(bb[j]):
                parts.append((i, j, _common_of(x, y, fuzzy_mm)))
    found = [q for q in parts if q[2].volume_mm3 > 0 or not q[2].proven]
    if not found:
        return Common(0.0, None, True)
    # what two bodies of one part share is shared with the other part twice: taken off once
    twice, proven = 0.0, all(c.proven for _, _, c in parts)
    for n, (i, j, c) in enumerate(found):
        for k, m, _ in found[:n]:
            if c.shape is None or not ((k != i) ^ (m != j)):
                continue
            again = _common_of(c.shape, sa[k] if k != i else sb[m], fuzzy_mm)
            twice += again.volume_mm3 if again.volume_mm3 > 0 else 0.0
            proven = proven and again.proven
    total = sum(c.volume_mm3 for _, _, c in found) - twice
    comp = TopoDS_Compound()
    build = BRep_Builder()
    build.MakeCompound(comp)
    for _, _, c in found:
        if c.shape is not None:
            build.Add(comp, c.shape)
    why = "; ".join(sorted({c.why for _, _, c in found if c.why}))
    if not total > 0:  # NaN, or taken off too often (three bodies in one place)
        return Common(float("nan"), comp, False, why or "its bodies overlap one another")
    return Common(total, comp, proven, why)


def _common_of(a, b, fuzzy_mm: float) -> Common:
    from OCP.BOPAlgo import BOPAlgo_BOP, BOPAlgo_Operation

    try:
        op = BOPAlgo_BOP()
        op.AddArgument(unwrap(a))
        op.AddTool(unwrap(b))
        op.SetOperation(BOPAlgo_Operation.BOPAlgo_COMMON)
        op.SetNonDestructive(True)
        op.SetUseOBB(True)
        if fuzzy_mm:
            op.SetFuzzyValue(fuzzy_mm)
        op.Perform()
        if op.HasErrors():
            return Common(float("nan"), None, False, "the kernel's boolean failed")
        s = op.Shape()
        v = abs(volume(s))
    except Exception as e:  # noqa: BLE001 - an OpenCascade failure: not known, never zero
        return Common(float("nan"), None, False, f"the kernel's boolean failed ({type(e).__name__})")
    if op.HasWarnings():
        return Common(v, s, False, "the kernel warned about its result")
    return Common(v, s, True)


def common(a, b) -> tuple[float, TopoDS_Shape | None]:
    """(volume shared by two solids, the shared solid) by the kernel's boolean alone; (NaN, None) when
    it is not sure (boolean_common). Its zero can still be wrong: ask jig.audit.shared whether two
    parts overlap."""
    c = boolean_common(a, b)
    return (c.volume_mm3, c.shape) if c.proven else (float("nan"), None)


def _box(shape) -> Bnd_Box:
    b = Bnd_Box()
    BRepBndLib.Add_s(unwrap(shape), b)
    return b


def common_local(a, b, margin_mm: float = 1.0) -> tuple[float, TopoDS_Shape | None]:
    """common(a, b), or (0, None) when the boxes do not meet. (Cutting each shape to the box both
    share first was slower than common's oriented-box prefilter on every pair measured on a real
    robot, so it is no longer done.)"""
    if boxes_apart(a, b, margin_mm):
        return 0.0, None
    return common(a, b)


def boxes_apart(a, b, margin_mm: float = 0.0) -> bool:
    """Are the two shapes' boxes more than about margin_mm apart along an axis? A shape with no box (nothing in
    it the kernel can bound) is not known to be anywhere: False."""
    x, y = _box(a), _box(b)
    if x.IsVoid() or y.IsVoid():
        return False
    x.Enlarge(margin_mm)
    return bool(x.IsOut(y))


def inside(solid, point) -> bool:
    """Is the point inside the solid (not on its surface)?"""
    from OCP.BRepClass3d import BRepClass3d_SolidClassifier
    from OCP.TopAbs import TopAbs_IN

    c = BRepClass3d_SolidClassifier(unwrap(solid), gp_Pnt(*map(float, point)), 1e-7)
    return c.State() == TopAbs_IN


def normals_at(shape, point, tol_mm: float = 1e-3) -> list[np.ndarray]:
    """The normals, there, of the faces of a shape that the point lies on (within tol_mm)."""
    fs = faces(shape)
    if point is None or not fs:
        return []
    p = np.asarray(point, dtype=float)
    out = []
    for f in fs:
        lo, hi = bbox(f, optimal=False)
        if np.all(p >= lo - tol_mm) and np.all(p <= hi + tol_mm) and (n := face_normal(f, p, tol_mm)) is not None:
            out.append(n)
    return out


def face_normal(face, p: np.ndarray, tol_mm: float) -> np.ndarray | None:
    """The normal of a face's surface at a point on the face; None when the point is not on it."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeVertex
    from OCP.GeomLProp import GeomLProp_SLProps
    from OCP.ShapeAnalysis import ShapeAnalysis_Surface

    q = gp_Pnt(*map(float, p))
    try:
        if distance(BRepBuilderAPI_MakeVertex(q).Vertex(), face).distance_mm > tol_mm:
            return None
        s = BRep_Tool.Surface_s(TopoDS.Face(unwrap(face)))
        uv = ShapeAnalysis_Surface(s).ValueOfUV(q, tol_mm)
        props = GeomLProp_SLProps(s, uv.X(), uv.Y(), 1, 1e-9)
        if not props.IsNormalDefined():
            return None
        n = props.Normal()
        return np.array([n.X(), n.Y(), n.Z()])
    except RuntimeError:
        return None


def holds(outer, inner) -> bool:
    """For two shapes whose surfaces are apart: does a solid of `inner` lie inside a solid of `outer`?"""
    from OCP.TopAbs import TopAbs_VERTEX
    from OCP.TopExp import TopExp_Explorer
    from OCP.TopoDS import TopoDS

    points = []
    for x in solids(inner):
        e = TopExp_Explorer(x, TopAbs_VERTEX)
        if e.More():
            points.append(_pt(BRep_Tool.Pnt_s(TopoDS.Vertex(e.Current()))))
    return any(inside(o, p) for o in solids(outer) for p in points)


def bbox(shape, optimal: bool = True) -> tuple[np.ndarray, np.ndarray]:
    b = Bnd_Box()
    if optimal:
        BRepBndLib.AddOptimal_s(unwrap(shape), b, False, False)
    else:
        BRepBndLib.Add_s(unwrap(shape), b)
    if b.IsVoid():
        return np.zeros(3), np.zeros(3)
    lo, hi = b.CornerMin(), b.CornerMax()
    return _pt(lo), _pt(hi)


def solids(shape) -> list[TopoDS_Shape]:
    out = []
    exp = TopExp_Explorer(unwrap(shape), TopAbs_SOLID)
    while exp.More():
        out.append(exp.Current())
        exp.Next()
    return out


def faces(shape) -> list:
    out = []
    exp = TopExp_Explorer(unwrap(shape), TopAbs_FACE)
    while exp.More():
        out.append(TopoDS.Face(exp.Current()))
        exp.Next()
    return out


def solid_triangles(shape, tolerance_mm: float) -> np.ndarray | None:
    """The shape meshed as a whole, as triangles (n,3,3) that all face outward; None when no closed
    mesh of it can be made (a few faces of real parts will not mesh, or mesh with a gap at an
    edge: a volume or an inside test on such a mesh would be wrong). A copy is meshed, so the shape
    keeps the mesh it has."""
    from jig.audit import trimesh

    for tolerance, angle in ((tolerance_mm, 0.25), (tolerance_mm * 2 / 3, 0.5)):  # the second closes some the first leaves open
        T = _solid_triangles(shape, tolerance, angle)
        if T is not None and trimesh.closed(T):
            return T
    return None


def _solid_triangles(shape, tolerance_mm: float, angle: float) -> np.ndarray | None:
    out = face_triangles(shape, tolerance_mm, angle)
    return None if any(T is None for T in out) or not out else np.concatenate(out)


def face_triangles(shape, tolerance_mm: float, angle: float) -> list[np.ndarray | None]:
    """For each face of a shape, meshed as a whole: its triangles (n,3,3), facing outward; None for a
    face that did not mesh. A copy is meshed, so the shape keeps the mesh it has."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_Copy
    from OCP.TopAbs import TopAbs_REVERSED

    s = BRepBuilderAPI_Copy(unwrap(shape), False, False).Shape()
    BRepMesh_IncrementalMesh(s, tolerance_mm, False, angle, False)
    out: list[np.ndarray | None] = []
    for f in faces(s):
        loc = TopLoc_Location()
        tri = BRep_Tool.Triangulation_s(f, loc)
        if tri is None or tri.NbTriangles() == 0:
            out.append(None)
            continue
        m = loc.Transformation()
        v = np.array([_pt(tri.Node(i).Transformed(m)) for i in range(1, tri.NbNodes() + 1)])
        t = np.array([tri.Triangle(i).Get() for i in range(1, tri.NbTriangles() + 1)], dtype=np.int64) - 1
        out.append(v[t[:, ::-1]] if f.Orientation() == TopAbs_REVERSED else v[t])
    return out


def mesh_points(shape, tolerance_mm: float = 0.05) -> np.ndarray:
    """Vertices of a fine triangulation (robot frame). Used to measure extents of small solids."""
    s = unwrap(shape)
    BRepMesh_IncrementalMesh(s, tolerance_mm, False, math.radians(5.0), True)
    pts = []
    for f in faces(s):
        loc = TopLoc_Location()
        tri = BRep_Tool.Triangulation_s(f, loc)
        if tri is None:
            continue
        trsf = loc.Transformation()
        for i in range(1, tri.NbNodes() + 1):
            p = tri.Node(i).Transformed(trsf)
            pts.append((p.X(), p.Y(), p.Z()))
    return np.array(pts, dtype=np.float64).reshape(-1, 3)


# ---------------------------------------------------------------- round features


@dataclass
class Round:
    """A cylindrical face: a shaft or boss (convex) or a bore or hole (concave)."""

    origin: np.ndarray  # a point on the axis
    axis: np.ndarray  # unit direction
    radius_mm: float
    convex: bool
    t0: float  # axial extent of the face along `axis` from `origin`
    t1: float
    area_mm2: float

    def moved(self, m: np.ndarray) -> Round:
        r = m[:3, :3]
        return Round(r @ self.origin + m[:3, 3], r @ self.axis, self.radius_mm, self.convex, self.t0, self.t1, self.area_mm2)

    def offset_to(self, other: Round) -> float:
        """Distance between the two axes, measured at this face's mid-length (axes assumed parallel)."""
        mid = self.origin + self.axis * (self.t0 + self.t1) / 2
        d = mid - other.origin
        return float(np.linalg.norm(d - (d @ other.axis) * other.axis))

    def parallel(self, other: Round, tol_deg: float = 0.5) -> bool:
        return abs(float(self.axis @ other.axis)) >= math.cos(math.radians(tol_deg))

    def axial_overlap(self, other: Round) -> float:
        """Length along this axis that both faces cover."""
        a0, a1 = sorted((self.t0, self.t1))
        o = [float((other.origin + other.axis * t - self.origin) @ self.axis) for t in (other.t0, other.t1)]
        b0, b1 = min(o), max(o)
        return max(0.0, min(a1, b1) - max(a0, b0))


def rounds(shape) -> list[Round]:
    """Cylindrical faces of a shape, with axis, radius and whether material is inside (convex)."""
    out = []
    for f in faces(shape):
        ad = BRepAdaptor_Surface(f)
        if ad.GetType() != GeomAbs_Cylinder:
            continue
        cyl = ad.Cylinder()
        ax = cyl.Axis()
        o = _pt(ax.Location())
        d = np.array([ax.Direction().X(), ax.Direction().Y(), ax.Direction().Z()])
        u = (ad.FirstUParameter() + ad.LastUParameter()) / 2
        v = (ad.FirstVParameter() + ad.LastVParameter()) / 2
        gf = BRepGProp_Face(f)
        p, n = gp_Pnt(), gp_Vec()
        gf.Normal(u, v, p, n)
        pp = _pt(p)
        radial = (pp - o) - ((pp - o) @ d) * d
        nv = np.array([n.X(), n.Y(), n.Z()])
        convex = float(nv @ radial) > 0
        g = GProp_GProps()
        BRepGProp.SurfaceProperties_s(f, g)
        # axial extent from the face's bounding points
        lo, hi = bbox(f)
        corners = np.array([[x, y, z] for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])])
        ts = (corners - o) @ d
        vs = [ad.FirstVParameter(), ad.LastVParameter()]
        if all(math.isfinite(x) and abs(x) < 1e6 for x in vs):
            t0, t1 = min(vs), max(vs)
        else:
            t0, t1 = float(ts.min()), float(ts.max())
        out.append(Round(o, d, float(cyl.Radius()), convex, float(t0), float(t1), float(g.Mass())))
    return out


def planar_normals(shape) -> list[np.ndarray]:
    out = []
    for f in faces(shape):
        ad = BRepAdaptor_Surface(f)
        if ad.GetType() != GeomAbs_Plane:
            continue
        d = ad.Plane().Axis().Direction()
        out.append(np.array([d.X(), d.Y(), d.Z()]))
    return out


# ---------------------------------------------------------------- overlap depth


def _unit_dirs(cands: list[np.ndarray]) -> list[np.ndarray]:
    out: list[np.ndarray] = []
    for c in cands:
        n = np.linalg.norm(c)
        if n < 1e-9:
            continue
        c = c / n
        if c @ np.array([1.0, 1.0, 1.0]) < 0 or (abs(c @ np.array([1.0, 1.0, 1.0])) < 1e-9 and c[np.argmax(np.abs(c))] < 0):
            c = -c
        if not any(abs(abs(float(c @ o)) - 1.0) < 1e-6 for o in out):
            out.append(c)
    return out


@dataclass
class Depth:
    depth_mm: float
    direction: np.ndarray  # move part A along this to clear the overlap
    point_from: np.ndarray  # a segment across the overlap along `direction`, for pictures
    point_to: np.ndarray
    exact: bool  # False: no tried direction cleared the overlap; depth is the smallest extent


def overlap_depth(a, b, overlap, *, tries: int = 6, also_clear=None) -> Depth:
    """How far part A must move to clear part B (the smallest clearing translation found).

    Candidate directions are the robot axes and the normals of the overlap's flat and round faces.
    For each, the overlap's extent along the direction is the shortest move that could clear it;
    the move is accepted only if the exact overlap after it is empty. Directions are tried from the
    shortest extent up. If none clears, the smallest extent is returned with exact=False.
    also_clear(vector) is asked as well when the boolean finds nothing after a move (its zero can be
    wrong, and the depth would come out too small)."""
    pts = mesh_points(overlap, 0.02)
    meshed = len(pts) > 0
    if not meshed:  # a solid that will not mesh still has a size: its box
        lo, hi = bbox(overlap)
        pts = np.array([[x, y, z] for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])])
    cands = [np.eye(3)[i] for i in range(3)] + planar_normals(overlap)
    for r in rounds(overlap):
        c = pts.mean(axis=0) - r.origin
        radial = c - (c @ r.axis) * r.axis
        cands.append(radial)
    tol = max(VOLUME_TOL_MM3, 1e-6 * volume(overlap))

    def clear(v) -> bool:
        return boolean_common(translated(a, v), b).volume_mm3 <= tol and (also_clear is None or also_clear(v))

    d = clearing_move(pts, cands, clear, bbox(a), bbox(b), volume_centroid(overlap)[1], tries=tries, on_overlap=lambda p: _point_on(overlap, p))
    d.exact = d.exact and meshed
    return d


def clearing_move(pts, cands, clear_at, box_a, box_b, centroid, *, tries: int = 6, on_overlap=None) -> Depth:
    """The search of overlap_depth: pts are points of the overlap, cands the directions to try,
    clear_at(vector) whether part A moved by it is clear of part B, box_a and box_b the parts' boxes."""
    if len(pts) == 0:
        z = np.zeros(3)
        return Depth(0.0, np.array([0.0, 0.0, 1.0]), z, z, True)
    dirs = _unit_dirs(cands)
    scored = []
    for d in dirs:
        proj = pts @ d
        scored.append((float(proj.max() - proj.min()), d, proj))
    scored.sort(key=lambda s: s[0])

    def clears(d, step) -> bool:
        return clear_at(d * step)

    best = None  # (move, direction)
    rejected = []
    for ext, d, proj in scored[:tries]:
        if best is not None and ext >= best[0]:
            break
        for sgn in (1.0, -1.0):
            if clears(d * sgn, ext + 1e-3):
                best = (ext, d * sgn)
                break
            rejected.append((ext, d * sgn))
    # a direction whose overlap extent was not enough may still clear with a longer move that is
    # shorter than the best found: bisect between the extent and the shorter of the best move and
    # full separation along it (from the bounding boxes, which always clears)
    if rejected:
        (alo, ahi), (blo, bhi) = box_a, box_b
        corners_a = np.array([[x, y, z] for x in (alo[0], ahi[0]) for y in (alo[1], ahi[1]) for z in (alo[2], ahi[2])])
        corners_b = np.array([[x, y, z] for x in (blo[0], bhi[0]) for y in (blo[1], bhi[1]) for z in (blo[2], bhi[2])])
        for ext, d in sorted(rejected, key=lambda r: r[0]):
            cap = best[0] - 1e-3 if best is not None else math.inf
            hi_ = min(cap, float((corners_b @ d).max() - (corners_a @ d).min()) + 1e-3)
            if hi_ <= ext or not clears(d, hi_):
                continue
            lo_ = ext
            while hi_ - lo_ > 1e-3:
                m = (lo_ + hi_) / 2
                if clears(d, m):
                    hi_ = m
                else:
                    lo_ = m
            best = (hi_, d)
    if best is not None:
        move, d = best
        # start the dimension on the overlap's back face (along the move), at its middle
        proj = pts @ d
        back = pts[proj <= proj.min() + max(1e-3, 1e-3 * move)]
        mid = centroid
        mid = mid - ((mid - back[0]) @ d) * d
        p0 = mid if on_overlap is not None and on_overlap(mid) else back[int(np.argmin(np.linalg.norm(back - mid, axis=1)))]
        return Depth(move, d, p0, p0 + d * move, True)
    ext, d, proj = scored[0]
    p0 = pts[int(np.argmin(proj))]
    return Depth(ext, d, p0, p0 + d * ext, False)


def _point_on(shape, p, tol: float = 1e-3) -> bool:
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeVertex
    from OCP.gp import gp_Pnt

    v = BRepBuilderAPI_MakeVertex(gp_Pnt(*map(float, p))).Vertex()
    try:
        return distance(v, shape).distance_mm <= tol
    except RuntimeError:  # not known: the caller takes a point it is sure of
        return False


def half_space_box(point, normal, size_mm: float = 1e4) -> TopoDS_Shape:
    """A large box filling the side of a plane that `normal` points into."""
    n = np.asarray(normal, dtype=np.float64)
    n = n / np.linalg.norm(n)
    x = np.cross(n, [1.0, 0.0, 0.0])
    if np.linalg.norm(x) < 1e-6:
        x = np.cross(n, [0.0, 1.0, 0.0])
    x = x / np.linalg.norm(x)
    corner = np.asarray(point, dtype=np.float64) - x * size_mm / 2 - np.cross(n, x) * size_mm / 2
    ax = gp_Ax2(gp_Pnt(*corner), gp_Dir(*n), gp_Dir(*x))
    return BRepPrimAPI_MakeBox(ax, size_mm, size_mm, size_mm).Shape()
