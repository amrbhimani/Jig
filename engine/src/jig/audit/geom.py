"""Exact geometry for the audit, on OpenCascade: distance, overlap, overlap depth, round features.

Everything here works on raw ``TopoDS_Shape`` objects in the robot frame (mm). Import lazily:
this module loads the kernel.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
from OCP.Bnd import Bnd_Box
from OCP.BRep import BRep_Tool
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.BRepAlgoAPI import BRepAlgoAPI_Common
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
from OCP.TopoDS import TopoDS, TopoDS_Shape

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


FUZZY_MM = 1e-5  # a boolean that fails is tried once more with this fuzzy tolerance


def common(a, b) -> tuple[float, TopoDS_Shape | None]:
    """Volume shared by two solids, and the shared solid. Oriented boxes prefilter the sub-shapes
    that can interfere (2 to 3 times faster on real parts, same result). If the kernel fails, it
    is tried again with a small fuzzy tolerance; if that fails too the volume is NaN (callers
    report it as not measured, never as no overlap)."""
    from OCP.collections import List_TopoDS_Shape

    for fuzzy in (0.0, FUZZY_MM):
        args, tools = List_TopoDS_Shape(), List_TopoDS_Shape()
        args.Append(unwrap(a))
        tools.Append(unwrap(b))
        op = BRepAlgoAPI_Common()
        op.SetArguments(args)
        op.SetTools(tools)
        op.SetUseOBB(True)
        if fuzzy:
            op.SetFuzzyValue(fuzzy)
        op.Build()
        if op.IsDone():
            s = op.Shape()
            return abs(volume(s)), s
    return float("nan"), None


def common_local(a, b, margin_mm: float = 1.0) -> tuple[float, TopoDS_Shape | None]:
    """common(a, b), or (0, None) when the boxes do not meet. (Cutting each shape to the box both
    share first was slower than common's oriented-box prefilter on every pair measured on a real
    robot, so it is no longer done.)"""
    la, ha = bbox(a, optimal=False)
    lb, hb = bbox(b, optimal=False)
    lo, hi = np.maximum(la, lb) - margin_mm, np.minimum(ha, hb) + margin_mm
    if np.any(hi <= lo):
        return 0.0, None
    return common(a, b)


def inside(solid, point) -> bool:
    """Is the point inside the solid (not on its surface)?"""
    from OCP.BRepClass3d import BRepClass3d_SolidClassifier
    from OCP.TopAbs import TopAbs_IN

    c = BRepClass3d_SolidClassifier(unwrap(solid), gp_Pnt(*map(float, point)), 1e-7)
    return c.State() == TopAbs_IN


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


def overlap_depth(a, b, overlap, *, tries: int = 6) -> Depth:
    """How far part A must move to clear part B (the smallest clearing translation found).

    Candidate directions are the robot axes and the normals of the overlap's flat and round faces.
    For each, the overlap's extent along the direction is the shortest move that could clear it;
    the move is accepted only if the exact overlap after it is empty. Directions are tried from the
    shortest extent up. If none clears, the smallest extent is returned with exact=False."""
    pts = mesh_points(overlap, 0.02)
    if len(pts) == 0:
        z = np.zeros(3)
        return Depth(0.0, np.array([0.0, 0.0, 1.0]), z, z, True)
    cands = [np.eye(3)[i] for i in range(3)] + planar_normals(overlap)
    for r in rounds(overlap):
        c = pts.mean(axis=0) - r.origin
        radial = c - (c @ r.axis) * r.axis
        cands.append(radial)
    dirs = _unit_dirs(cands)
    scored = []
    for d in dirs:
        proj = pts @ d
        scored.append((float(proj.max() - proj.min()), d, proj))
    scored.sort(key=lambda s: s[0])
    vol0 = volume(overlap)
    tol = max(VOLUME_TOL_MM3, 1e-6 * vol0)

    def clears(d, step) -> bool:
        v, _ = common(translated(a, d * step), b)
        return v <= tol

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
        (alo, ahi), (blo, bhi) = bbox(a), bbox(b)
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
        mid = volume_centroid(overlap)[1]
        mid = mid - ((mid - back[0]) @ d) * d
        p0 = mid if _point_on(overlap, mid) else back[int(np.argmin(np.linalg.norm(back - mid, axis=1)))]
        return Depth(move, d, p0, p0 + d * move, True)
    ext, d, proj = scored[0]
    p0 = pts[int(np.argmin(proj))]
    return Depth(ext, d, p0, p0 + d * ext, False)


def _point_on(shape, p, tol: float = 1e-3) -> bool:
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeVertex
    from OCP.gp import gp_Pnt

    v = BRepBuilderAPI_MakeVertex(gp_Pnt(*map(float, p))).Vertex()
    return distance(v, shape).distance_mm <= tol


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
