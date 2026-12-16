"""The meshing implementation of jig.measure.holes as it was before the analytic rewrite, kept
only as a test oracle: the fast version must give the same answers."""

from __future__ import annotations

import math

from jig.measure.core import _solids, point_inside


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


