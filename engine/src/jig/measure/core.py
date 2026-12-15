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


def _overlap_volume(a, b) -> dict:
    try:
        common = a.intersect(b)
        v = sum(s.volume for s in common.solids()) if common is not None else 0.0
    except Exception:  # noqa: BLE001 - kernel failure: say unknown, never guess
        return {"overlap_volume_mm3": None, "reason": "boolean failed"}
    return {"overlap_volume_mm3": v, "touching_only": v < EPS}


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

def _axis_of(face):
    from OCP.BRepAdaptor import BRepAdaptor_Surface

    from jig.part.selectors import face_type

    s = BRepAdaptor_Surface(face.wrapped)
    t = face_type(face)
    if t == "cylindrical":
        g = s.Cylinder()
        ax, r, semi = g.Axis(), g.Radius(), None
    elif t == "conical":
        g = s.Cone()
        ax, r, semi = g.Axis(), g.RefRadius(), g.SemiAngle()
    else:
        return None
    loc, d = ax.Location(), ax.Direction()
    return t, (loc.X(), loc.Y(), loc.Z()), (d.X(), d.Y(), d.Z()), r, semi, (s.FirstUParameter(), s.LastUParameter())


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


def holes(shape) -> dict:
    """Round holes: full concave cylinders grouped by axis, with counterbores and countersinks.

    Each hole: id (H1, H2, ... by centre: x, then y, then z), entry point (position_mm), centre
    and both ends on the axis, axis pointing into the part, diameter, depth, through or blind. Non-round holes (hex bores, slots) are not listed; partial cylinders (slot ends,
    grooves, fillets) are not holes.
    """
    from jig.part.selectors import face_normal, face_point

    solid_list = _solids(shape)
    cyl = []
    for f in shape.faces():
        info = _axis_of(f)
        if info is None:
            continue
        t, loc, d, r, semi, urange = info
        p = face_point(f)
        p = (p.X, p.Y, p.Z)
        n = face_normal(f)
        # concave (a hole) when the outward normal points toward the axis
        t_ = _along(p, loc, d)
        q = (loc[0] + t_ * d[0], loc[1] + t_ * d[1], loc[2] + t_ * d[2])
        if _dot(n, _sub(q, p)) <= 0:
            continue
        verts, _tris = f.tessellate(0.05, 0.2)
        pts = [(v.X, v.Y, v.Z) for v in verts]
        radii = [_off_axis(q, loc, d) for q in pts]
        cyl.append({"type": t, "loc": loc, "d": d, "r": r, "semi": semi, "span": urange[1] - urange[0],
                    "pts": pts, "rmax": max(radii)})
    # group by axis line
    groups: list[list[dict]] = []
    for c in cyl:
        for g in groups:
            h = g[0]
            if abs(abs(_dot(c["d"], h["d"])) - 1) < 1e-7 and _off_axis(c["loc"], h["loc"], h["d"]) < 1e-5:
                g.append(c)
                break
        else:
            groups.append([c])
    out = []
    for g in groups:
        base = g[0]
        loc, d = base["loc"], base["d"]
        for c in g:  # every span measured along the first face's axis
            ts = [_along(q, loc, d) for q in c["pts"]]
            c["t0"], c["t1"] = min(ts), max(ts)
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

        lo_open = point_inside(solid_list[0] if len(solid_list) == 1 else shape, pt(t0 - 0.01))["where"] == "outside"
        hi_open = point_inside(solid_list[0] if len(solid_list) == 1 else shape, pt(t1 + 0.01))["where"] == "outside"
        bigger = [c for c in g if c not in main]
        if lo_open and hi_open:
            through = True
            if bigger:  # enter from the counterbore / countersink end
                mid_big = sum((c["t0"] + c["t1"]) / 2 for c in bigger) / len(bigger)
                entry_hi = mid_big > (t0 + t1) / 2
            else:  # enter from the higher end along the main world axis
                k = max(range(3), key=lambda i: abs(d[i]))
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


def min_wall(shape, spacing_mm: float = 1.0, max_samples_per_face: int = 2500) -> dict:
    """Thinnest wall found by casting a ray inward along the surface normal from a grid of points
    on every face (about `spacing_mm` apart, at most `max_samples_per_face` per face).

    Approximate: the true minimum can sit between sample points, so the answer is an upper bound
    that is close on flat and gently curved walls. Next to an edge where two faces meet at an
    angle, the ray can cross the neighbouring face: that is a real wedge of thin material and is
    reported as such.
    """
    from OCP.BRepIntCurveSurface import BRepIntCurveSurface_Inter
    from OCP.gp import gp_Dir, gp_Lin, gp_Pnt

    best = (math.inf, None, None)
    n_samples = 0
    grid = 0.0
    for f in shape.faces():
        samples, n = _face_samples(f, spacing_mm, max_samples_per_face)
        grid = max(grid, math.sqrt(max(f.area, 0.0)) / n)
        for p, nv in samples:
            inter = BRepIntCurveSurface_Inter()
            inter.Init(shape.wrapped, gp_Lin(gp_Pnt(*p), gp_Dir(-nv[0], -nv[1], -nv[2])), 1e-7)
            n_samples += 1
            while inter.More():  # hits come unordered and on both sides: keep the nearest ahead
                w = inter.W()
                if 1e-5 < w < best[0]:
                    q = inter.Pnt()
                    best = (w, p, (q.X(), q.Y(), q.Z()))
                inter.Next()
    if best[1] is None:
        return {"min_wall_mm": None, "reason": "no inward ray hit the far side"}
    return {
        "min_wall_mm": best[0],
        "from_mm": list(best[1]),
        "to_mm": list(best[2]),
        "samples": n_samples,
        "sample_spacing_mm": grid,
        "method": "inward normal rays from a grid on every face; approximate (upper bound)",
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
    cut = shape.intersect(big)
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
