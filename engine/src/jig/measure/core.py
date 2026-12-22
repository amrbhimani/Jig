"""Exact measurement of solids. Every function returns a plain dict with unit-suffixed keys."""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any

from jig.core import JigError

EPS = 1e-6


# ---------- loading ----------

def load_shape(src: Any, overrides: dict | None = None):
    """A build123d shape from a shape, a .brep/.step file or a part .yaml (built natively)."""
    if hasattr(src, "wrapped"):
        return src
    p = Path(src)
    if not p.is_file():
        raise JigError("file_not_found", f"no file at {str(p)!r}", path=str(p))
    suf = p.suffix.lower()
    if suf in (".yaml", ".yml"):
        from jig.part import build

        return build(p, overrides).shape()
    if suf == ".brep":
        from build123d import import_brep

        return import_brep(str(p))
    if suf in (".step", ".stp"):
        from build123d import import_step

        return import_step(str(p))
    raise JigError("bad_file_type", f"{p.name}: give a .yaml part, .brep or .step file", path=str(p))


def _solids(shape):
    s = shape.solids()
    if not s:
        raise JigError("no_solid", "the shape has no solid body")
    return s


# ---------- basic ----------

def volume(shape) -> dict:
    return {"volume_mm3": sum(s.volume for s in _solids(shape))}


def bounding_box(shape) -> dict:
    bb = shape.bounding_box(optimal=True)
    mn, mx = [bb.min.X, bb.min.Y, bb.min.Z], [bb.max.X, bb.max.Y, bb.max.Z]
    return {"bbox_mm": {"min": mn, "max": mx, "size": [b - a for a, b in zip(mn, mx)]}}


def counts(shape) -> dict:
    return {"faces": len(shape.faces()), "edges": len(shape.edges()), "bodies": len(_solids(shape))}


def mass_properties(shape, density_g_cm3: float) -> dict:
    """Volume, mass, centre of mass and inertia about the centre of mass (g*mm^2)."""
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps

    if density_g_cm3 <= 0:
        raise JigError("bad_value", "density must be above 0 g/cm3", density_g_cm3=density_g_cm3)
    props = GProp_GProps()
    for s in _solids(shape):
        BRepGProp.VolumeProperties_s(s.wrapped, props)
    vol = props.Mass()
    rho = density_g_cm3 / 1000.0  # g/mm3
    c = props.CentreOfMass()
    m = props.MatrixOfInertia()
    inertia = [[m.Value(i, j) * rho for j in (1, 2, 3)] for i in (1, 2, 3)]
    return {
        "volume_mm3": vol,
        "density_g_cm3": density_g_cm3,
        "mass_g": vol * rho,
        "com_mm": [c.X(), c.Y(), c.Z()],
        "inertia_g_mm2": inertia,
    }


def centre_of_mass(shape) -> dict:
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps

    props = GProp_GProps()
    for s in _solids(shape):
        BRepGProp.VolumeProperties_s(s.wrapped, props)
    c = props.CentreOfMass()
    return {"com_mm": [c.X(), c.Y(), c.Z()]}


# ---------- distance and containment ----------

def min_distance(a, b) -> dict:
    """Closest distance between two shapes, with the two closest points. 0 when they touch or overlap."""
    from OCP.BRepExtrema import BRepExtrema_DistShapeShape

    d = BRepExtrema_DistShapeShape(a.wrapped, b.wrapped)
    if not d.IsDone() or d.NbSolution() == 0:
        raise JigError("distance_failed", "could not measure the distance between the shapes")
    p, q = d.PointOnShape1(1), d.PointOnShape2(1)
    out = {"distance_mm": d.Value(), "point_a_mm": [p.X(), p.Y(), p.Z()], "point_b_mm": [q.X(), q.Y(), q.Z()]}
    if d.Value() < EPS:
        out["overlap"] = _overlap_volume(a, b)
    return out


def copy_of(shape):
    """A copy of a shape to give to a build123d boolean: the kernel's booleans raise tolerances inside
    the shapes they are given, and the caller's shape is used again."""
    from build123d import Shape
    from OCP.BRepBuilderAPI import BRepBuilderAPI_Copy

    return Shape.cast(BRepBuilderAPI_Copy(getattr(shape, "wrapped", shape), True, False).Shape())


def _overlap_volume(a, b) -> dict:
    """What two shapes at distance 0 share, by the rule every check uses (jig.audit.shared)."""
    from jig.audit import shared

    o = shared.between(a, b, volume_tol_mm3=EPS)
    if not o.measured:
        return {"overlap_volume_mm3": None, "reason": o.why, **({"overlap_at_most_mm": o.below_mm} if o.below_mm is not None else {})}
    return {"overlap_volume_mm3": o.volume_mm3, "touching_only": not o.overlapping,
            **({"approximate": True} if o.approximate and o.overlapping else {}),
            **({"overlap_below_mm": o.below_mm} if o.below_mm is not None else {})}


def point_inside(shape, point_mm) -> dict:
    from OCP.BRepClass3d import BRepClass3d_SolidClassifier
    from OCP.gp import gp_Pnt
    from OCP.TopAbs import TopAbs_IN, TopAbs_ON

    p = gp_Pnt(*[float(c) for c in point_mm])
    state = None
    for s in _solids(shape):
        cl = BRepClass3d_SolidClassifier(s.wrapped, p, 1e-7)
        st = cl.State()
        if st == TopAbs_IN:
            state = "inside"
            break
        if st == TopAbs_ON:
            state = "on_surface"
    state = state or "outside"
    return {"point_mm": list(point_mm), "where": state, "inside": state == "inside"}


# ---------- holes ----------

def _sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _along(p, loc, d):
    return _dot(_sub(p, loc), d)


def _off_axis(p, loc, d):
    t = _along(p, loc, d)
    q = (loc[0] + t * d[0], loc[1] + t * d[1], loc[2] + t * d[2])
    return math.dist(p, q)


def _round_faces(shape) -> list[dict]:
    """Concave cylinders and cones (hole walls), read analytically from the surfaces: axis, radius
    and the face's extent along the axis from its parameter bounds. No meshing."""
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.GeomAbs import GeomAbs_Cone, GeomAbs_Cylinder
    from OCP.gp import gp_Pnt, gp_Vec
    from OCP.TopAbs import TopAbs_REVERSED

    out = []
    for f in shape.faces():
        s = BRepAdaptor_Surface(f.wrapped)
        st = s.GetType()
        if st == GeomAbs_Cylinder:
            g = s.Cylinder()
            r, semi = g.Radius(), None
        elif st == GeomAbs_Cone:
            g = s.Cone()
            r, semi = g.RefRadius(), g.SemiAngle()
        else:
            continue
        ax = g.Axis()
        lp, dp = ax.Location(), ax.Direction()
        loc, d = (lp.X(), lp.Y(), lp.Z()), (dp.X(), dp.Y(), dp.Z())
        u0, u1 = s.FirstUParameter(), s.LastUParameter()
        v0, v1 = s.FirstVParameter(), s.LastVParameter()
        # concave (a hole) when the outward normal points toward the axis
        p, du, dv = gp_Pnt(), gp_Vec(), gp_Vec()
        s.D1((u0 + u1) / 2, (v0 + v1) / 2, p, du, dv)
        n = du.Crossed(dv)
        if f.wrapped.Orientation() == TopAbs_REVERSED:
            n.Reverse()
        pv = (p.X(), p.Y(), p.Z())
        t_ = _along(pv, loc, d)
        q = (loc[0] + t_ * d[0], loc[1] + t_ * d[1], loc[2] + t_ * d[2])
        if _dot((n.X(), n.Y(), n.Z()), _sub(q, pv)) <= 0:
            continue
        if semi is None:
            ts, rmax = (v0, v1), r
        else:
            c, sn = math.cos(semi), math.sin(semi)
            ts, rmax = (v0 * c, v1 * c), max(abs(r + v0 * sn), abs(r + v1 * sn))
        out.append({"type": "cylindrical" if semi is None else "conical", "loc": loc, "d": d, "r": r, "semi": semi,
                    "span": u1 - u0, "t0_own": min(ts), "t1_own": max(ts), "rmax": rmax})
    return out


def _axis_key(c: dict, q_mm: float = 1e-3) -> tuple:
    """Bucket of an axis line: direction with its largest component positive, and the axis point
    closest to the origin, both rounded."""
    d = c["d"]
    k = max(range(3), key=lambda i: abs(d[i]))
    if d[k] < 0:
        d = (-d[0], -d[1], -d[2])
    t = _dot(c["loc"], d)
    foot = tuple(c["loc"][i] - t * d[i] for i in range(3))
    return tuple(round(x * 1e4) for x in d), tuple(round(x / q_mm) for x in foot)


def _group_by_axis(cyl: list[dict]) -> list[list[dict]]:
    """Faces on one axis line (parallel within 1e-7, coaxial within 1e-5 mm), in a hash of rounded
    axis keys (neighbouring buckets searched too), so it is linear in the number of faces."""
    import itertools

    groups: list[list[dict]] = []
    buckets: dict[tuple, list[int]] = {}
    for c in cyl:
        dk, fk = _axis_key(c)
        hit = None
        for off in itertools.product((-1, 0, 1), repeat=3):
            for gi in buckets.get((dk, tuple(a + b for a, b in zip(fk, off))), ()):
                h = groups[gi][0]
                if abs(abs(_dot(c["d"], h["d"])) - 1) < 1e-7 and _off_axis(c["loc"], h["loc"], h["d"]) < 1e-5:
                    hit = gi
                    break
            if hit is not None:
                break
        if hit is None:
            groups.append([c])
            buckets.setdefault((dk, fk), []).append(len(groups) - 1)
        else:
            groups[hit].append(c)
    return groups


def holes(shape, ends: bool = True) -> dict:
    """Round holes: full concave cylinders grouped by axis, with counterbores and countersinks.

    Each hole: id (H1, H2, ... by centre: x, then y, then z), entry point (position_mm), centre
    and both ends on the axis, axis pointing into the part, diameter, depth, through or blind.
    Non-round holes (hex bores, slots) are not listed; partial cylinders (slot ends, grooves,
    fillets) are not holes. Read analytically from the surfaces (no meshing): under half a second for a
    384 mm channel with 350 holes. ends=False skips the inside/outside tests that decide entry
    and through (axis, centre, diameter and depth only; the axis then points along the world
    axis it is closest to, positive)."""
    from OCP.BRepClass3d import BRepClass3d_SolidClassifier
    from OCP.gp import gp_Pnt
    from OCP.TopAbs import TopAbs_OUT

    solid_list = _solids(shape)
    classifiers = [BRepClass3d_SolidClassifier(s.wrapped) for s in solid_list] if ends else []

    def outside(p) -> bool:
        gp = gp_Pnt(*p)
        for cl in classifiers:
            cl.Perform(gp, 1e-7)
            if cl.State() != TopAbs_OUT:
                return False
        return True

    out = []
    for g in _group_by_axis(_round_faces(shape)):
        base = g[0]
        loc, d = base["loc"], base["d"]
        for c in g:  # every span measured along the first face's axis
            off, sgn = _along(c["loc"], loc, d), (1.0 if _dot(c["d"], d) > 0 else -1.0)
            a, b = off + sgn * c["t0_own"], off + sgn * c["t1_own"]
            c["t0"], c["t1"] = min(a, b), max(a, b)
        cyls = [c for c in g if c["type"] == "cylindrical"]
        if not cyls:
            continue
        rmin = min(c["r"] for c in cyls)
        main = [c for c in cyls if abs(c["r"] - rmin) < 1e-6]
        if sum(c["span"] for c in main) < 2 * math.pi - 1e-6:
            continue  # a partial cylinder: slot end, groove or fillet, not a round hole
        t0 = min(c["t0"] for c in g)
        t1 = max(c["t1"] for c in g)

        def pt(t, loc=loc, d=d):
            return (loc[0] + t * d[0], loc[1] + t * d[1], loc[2] + t * d[2])

        bigger = [c for c in g if c not in main]
        k = max(range(3), key=lambda i: abs(d[i]))
        if not ends:
            through, entry_hi = None, d[k] < 0
        else:
            lo_open, hi_open = outside(pt(t0 - 0.01)), outside(pt(t1 + 0.01))
            if lo_open and hi_open:
                through = True
                if bigger:  # enter from the counterbore / countersink end
                    mid_big = sum((c["t0"] + c["t1"]) / 2 for c in bigger) / len(bigger)
                    entry_hi = mid_big > (t0 + t1) / 2
                else:  # enter from the higher end along the main world axis
                    entry_hi = d[k] > 0
            else:
                through = False
                entry_hi = hi_open
        entry_t = t1 if entry_hi else t0
        axis = tuple(-c for c in d) if entry_hi else d
        exit_t = t0 if entry_hi else t1
        hole = {
            "position_mm": list(pt(entry_t)),
            "center_mm": list(pt((t0 + t1) / 2)),
            "ends_mm": [list(pt(entry_t)), list(pt(exit_t))],
            "axis": list(axis),
            "diameter_mm": 2 * rmin,
            "depth_mm": t1 - t0,
            "through": through,
        }
        for c in bigger:
            depth = (t1 - c["t0"]) if entry_hi else (c["t1"] - t0)
            if c["type"] == "cylindrical":
                hole["counterbore"] = {"diameter_mm": 2 * c["r"], "depth_mm": depth}
            else:
                hole["countersink"] = {"diameter_mm": 2 * c["rmax"], "angle_deg": 2 * math.degrees(abs(c["semi"]))}
        out.append(hole)
    # H1, H2, ... by hole centre sorted by x, then y, then z (0.001 mm), the order jig.render's
    # drawings use for their hole labels
    out.sort(key=lambda h: tuple(round(v, 3) for v in h["center_mm"]))
    out = [{"id": f"H{i}", **h} for i, h in enumerate(out, 1)]
    return {"holes": out, "count": len(out), "note": "round holes only"}


# ---------- minimum wall ----------

def _face_samples(face, spacing: float, cap: int):
    """Points on a face (exactly on its surface) with outward normals, on a (u, v) grid."""
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.BRepClass import BRepClass_FaceClassifier
    from OCP.BRepTools import BRepTools
    from OCP.gp import gp_Pnt, gp_Pnt2d, gp_Vec
    from OCP.TopAbs import TopAbs_IN, TopAbs_REVERSED

    surf = BRepAdaptor_Surface(face.wrapped)
    u0, u1, v0, v1 = BRepTools.UVBounds_s(face.wrapped)
    n = max(3, min(int(math.sqrt(cap)), math.ceil(math.sqrt(max(face.area, 1e-9)) / spacing) + 2))
    rev = face.wrapped.Orientation() == TopAbs_REVERSED
    out = []
    for i in range(n):
        for j in range(n):
            u = u0 + (u1 - u0) * (i + 0.5) / n
            v = v0 + (v1 - v0) * (j + 0.5) / n
            if BRepClass_FaceClassifier(face.wrapped, gp_Pnt2d(u, v), 1e-9).State() != TopAbs_IN:
                continue
            p, du, dv = gp_Pnt(), gp_Vec(), gp_Vec()
            surf.D1(u, v, p, du, dv)
            nv = du.Crossed(dv)
            if nv.Magnitude() < 1e-12:
                continue
            nv.Normalize()
            if rev:
                nv.Reverse()
            out.append(((p.X(), p.Y(), p.Z()), (nv.X(), nv.Y(), nv.Z())))
    return out, n


def min_wall(shape, spacing_mm: float = 1.0, max_samples_per_face: int = 2500, refine: int = 12) -> dict:
    """Thinnest wall: rays cast inward along the surface normal from a grid of points on every
    face (about `spacing_mm` apart, at most `max_samples_per_face` per face) find the thin
    places; then, for the `refine` thinnest pairs of faces (where the ray starts, where it ends)
    that do not touch each other, the exact distance between the two faces replaces the ray's
    length. A sample grid alone gives an upper bound (the minimum can sit between samples); the
    refined value is the exact local wall between those faces.

    Next to an edge where two faces meet at an angle, the ray can cross the neighbouring face:
    that is a real wedge of thin material and is reported as such (those faces touch, so that
    value is not refined).
    """
    from OCP.BRepExtrema import BRepExtrema_DistShapeShape
    from OCP.BRepIntCurveSurface import BRepIntCurveSurface_Inter
    from OCP.gp import gp_Dir, gp_Lin, gp_Pnt

    best = (math.inf, None, None)
    pairs: dict[tuple[int, int], tuple[float, object, object]] = {}
    faces = list(shape.faces())
    index = {}
    n_samples = 0
    grid = 0.0
    for fi, f in enumerate(faces):
        index[f.wrapped.__hash__()] = fi
    for fi, f in enumerate(faces):
        samples, n = _face_samples(f, spacing_mm, max_samples_per_face)
        grid = max(grid, math.sqrt(max(f.area, 0.0)) / n)
        for p, nv in samples:
            inter = BRepIntCurveSurface_Inter()
            inter.Init(shape.wrapped, gp_Lin(gp_Pnt(*p), gp_Dir(-nv[0], -nv[1], -nv[2])), 1e-7)
            n_samples += 1
            near = None
            while inter.More():  # hits come unordered and on both sides: keep the nearest ahead
                w = inter.W()
                if w > 1e-5 and (near is None or w < near[0]):
                    q = inter.Pnt()
                    near = (w, (q.X(), q.Y(), q.Z()), inter.Face())
                inter.Next()
            if near is None:
                continue
            w, q, hit = near
            if w < best[0]:
                best = (w, p, q)
            hj = index.get(hit.__hash__())
            if hj is not None:
                key = (min(fi, hj), max(fi, hj))
                if key not in pairs or w < pairs[key][0]:
                    pairs[key] = (w, p, q)
    if best[1] is None:
        return {"min_wall_mm": None, "reason": "no inward ray hit the far side"}
    sampled = best[0]
    refined = False
    for (i, j), (w, _p, _q) in sorted(pairs.items(), key=lambda kv: kv[1][0])[:max(0, refine)]:
        if i == j:
            continue
        d = BRepExtrema_DistShapeShape(faces[i].wrapped, faces[j].wrapped)
        if not d.IsDone() or d.NbSolution() == 0:
            continue
        v = d.Value()
        if v <= 1e-5:  # the faces touch: a wedge at an edge, keep the ray's value
            continue
        if v < best[0]:
            a, b = d.PointOnShape1(1), d.PointOnShape2(1)
            best = (v, (a.X(), a.Y(), a.Z()), (b.X(), b.Y(), b.Z()))
            refined = True
    return {
        "min_wall_mm": best[0],
        "from_mm": list(best[1]),
        "to_mm": list(best[2]),
        "samples": n_samples,
        "sample_spacing_mm": grid,
        "sampled_min_wall_mm": sampled,
        "refined": refined,
        "method": ("inward normal rays from a grid on every face, the thinnest face pairs refined by their exact distance"
                   if refined else "inward normal rays from a grid on every face; approximate (upper bound)"),
    }


# ---------- sections ----------

AXIS_FRAMES = {"X": ((0, 1, 0), (0, 0, 1)), "Y": ((1, 0, 0), (0, 0, 1)), "Z": ((1, 0, 0), (0, 1, 0))}


def section(shape, origin_mm=(0, 0, 0), normal=(0, 0, 1)) -> dict:
    """Area, centroid and second moments of the cut through a plane.

    Moments are about the section's centroid: I_u_mm4 about the in-plane u axis (resists bending
    that curls v), I_v_mm4 about v, I_uv_mm4 the product, J_mm4 the polar moment about the normal.
    u, v are (Y, Z) for a cut normal to X, (X, Z) normal to Y, (X, Y) normal to Z.
    """
    from build123d import Face, Plane
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps

    nlen = math.sqrt(_dot(normal, normal))
    if nlen < EPS:
        raise JigError("bad_value", "section normal is zero")
    n = tuple(c / nlen for c in normal)
    u = v = None
    for name, (uu, vv) in AXIS_FRAMES.items():
        a = {"X": (1, 0, 0), "Y": (0, 1, 0), "Z": (0, 0, 1)}[name]
        if abs(abs(_dot(n, a)) - 1) < 1e-9:
            u, v = uu, vv
    if u is None:
        pl = Plane(origin=origin_mm, z_dir=n)
        u = (pl.x_dir.X, pl.x_dir.Y, pl.x_dir.Z)
        v = (pl.y_dir.X, pl.y_dir.Y, pl.y_dir.Z)
    bb = shape.bounding_box()
    size = 4 * (bb.diagonal + math.dist(origin_mm, (bb.center().X, bb.center().Y, bb.center().Z))) + 10
    pl = Plane(origin=origin_mm, x_dir=u, z_dir=n)
    big = Face.make_rect(size, size, pl)
    cut = copy_of(shape).intersect(big)
    faces = cut.faces() if cut is not None else []
    if not faces:
        return {"area_mm2": 0.0, "origin_mm": list(origin_mm), "normal": list(n), "pieces": 0}
    props = GProp_GProps()
    for f in faces:
        BRepGProp.SurfaceProperties_s(f.wrapped, props)
    c = props.CentreOfMass()
    m = props.MatrixOfInertia()
    M = [[m.Value(i, j) for j in (1, 2, 3)] for i in (1, 2, 3)]

    def quad(a, b):
        return sum(a[i] * M[i][j] * b[j] for i in range(3) for j in range(3))

    return {
        "origin_mm": list(origin_mm),
        "normal": list(n),
        "u": list(u),
        "v": list(v),
        "area_mm2": props.Mass(),
        "centroid_mm": [c.X(), c.Y(), c.Z()],
        "I_u_mm4": quad(u, u),
        "I_v_mm4": quad(v, v),
        "I_uv_mm4": -quad(u, v),
        "J_mm4": quad(n, n),
        "pieces": len(faces),
    }


def summary(shape, density_g_cm3: float | None = None) -> dict:
    out = {**volume(shape), **bounding_box(shape), **counts(shape)}
    if density_g_cm3:
        mp = mass_properties(shape, density_g_cm3)
        out.update(mass_g=mp["mass_g"], com_mm=mp["com_mm"], inertia_g_mm2=mp["inertia_g_mm2"],
                   density_g_cm3=density_g_cm3)
    else:
        out.update(centre_of_mass(shape))
    return out
