"""Engineering style profile of a robot (spec 6.4) and a comparison of a new part with it.

Everything is read from the geometry and the snapshot's data, never from names alone: the hole
grid and pitch come from hole positions (nearest-neighbour spacing of equal holes), the typical
printed wall from measuring each printed part, mounting from exact contact with neighbours.
Fastener sizes come from vendor part names and from hole diameters.
"""

from __future__ import annotations

import math
import re
from collections import Counter

import numpy as np

FASTENER_HOLE_MAX_MM = 7.0  # largest hole read as a fastener hole (M6 clearance is 6.6)
PRINTED_FAMILIES = ("PLA", "PETG", "TPU", "ABS", "ASA", "PA6", "PA11", "PAHT", "NYLON", "PC")
CLEARANCE = {"M2": (2.0, 2.6), "M2.5": (2.5, 3.1), "M3": (2.95, 3.7), "M4": (3.95, 4.8), "M5": (4.95, 5.8), "M6": (5.95, 6.8)}
SCREW_RE = re.compile(r"\bM(\d+(?:\.\d+)?)\s*x\s*\d+", re.IGNORECASE)
AXES = np.eye(3)


def material_family(name: str | None) -> str | None:
    if not name:
        return None
    up = name.upper().replace("_", " ")
    for fam in sorted(PRINTED_FAMILIES, key=len, reverse=True):
        if re.search(rf"(^|[^A-Z]){fam}([^A-Z]|$)", up):
            return fam
    return None


def fastener_for(d: float) -> str | None:
    for size, (lo, hi) in CLEARANCE.items():
        if lo <= d <= hi:
            return size
    return None


# ---------------------------------------------------------------- hole grid

def _axis_key(a) -> tuple:
    a = np.asarray(a, dtype=float)
    k = int(np.argmax(np.abs(a)))
    if a[k] < 0:
        a = -a
    return tuple(round(float(x), 3) for x in a)


def hole_groups(holes: list[dict]) -> dict[tuple, list[dict]]:
    """Holes grouped by axis direction (either sign) and diameter (0.05 mm)."""
    g: dict[tuple, list[dict]] = {}
    for h in holes:
        g.setdefault((_axis_key(h["axis"]), round(h["diameter_mm"] / 0.05) * 0.05), []).append(h)
    return g


def _in_plane(c, axis):
    c = np.asarray(c, dtype=float)
    a = np.asarray(axis, dtype=float)
    return c - a * (c @ a), float(c @ a)


def nn_spacings(group: list[dict], axis) -> list[float]:
    """In-plane nearest-neighbour distance of each hole to a hole in the same plane."""
    pts = [_in_plane(h["center_mm"], axis) for h in group]
    out = []
    for i, (p, t) in enumerate(pts):
        best = math.inf
        for j, (q, s) in enumerate(pts):
            if i != j and abs(t - s) < 0.5:
                best = min(best, float(np.linalg.norm(p - q)))
        if math.isfinite(best):
            out.append(best)
    return out


def _frame_axes(axis) -> list[np.ndarray] | None:
    a = np.asarray(axis, dtype=float)
    k = int(np.argmax(np.abs(a)))
    if abs(abs(a[k]) - 1) > 1e-6:
        return None
    return [AXES[i] for i in range(3) if i != k]


def _residue(values: list[float], pitch: float) -> tuple[float, float]:
    """Circular mean of values mod pitch, and the fraction within 0.05 mm of it."""
    ang = np.array(values) * 2 * math.pi / pitch
    m = math.atan2(float(np.sin(ang).mean()), float(np.cos(ang).mean()))
    r = (m * pitch / (2 * math.pi)) % pitch
    if r > pitch - 1e-6:
        r = 0.0
    near = [abs(wrap(v - r, pitch)) < 0.05 for v in values]
    return r, sum(near) / len(near)


def wrap(d: float, pitch: float) -> float:
    """d folded into [-pitch/2, pitch/2)."""
    return (d + pitch / 2) % pitch - pitch / 2


def detect_pitch(all_nn: list[float]) -> tuple[float | None, int]:
    if not all_nn:
        return None, 0
    bins = Counter(round(d, 1) for d in all_nn if d > 1.0)
    if not bins:
        return None, 0
    mode, n = max(bins.items(), key=lambda kv: (kv[1], -kv[0]))
    sel = [d for d in all_nn if abs(d - mode) <= 0.1]
    return float(np.mean(sel)), n


# ---------------------------------------------------------------- printed-part habits

def edge_habits(shape) -> dict:
    """Fillets (convex partial round faces, r <= 10 mm) and chamfers (flat faces not square to
    the part frame that face open space: a ray out along the normal never re-enters the part,
    so the flats of a hex bore or a polygon pocket do not count) of a part."""
    from jig.part.selectors import face_normal, face_type
    from jig.pipeline.physics_map import line_inside_intervals

    size = shape.bounding_box().size
    reach = 2.0 * max(size.X, size.Y, size.Z) + 1.0

    def faces_open_space(f, n) -> bool:
        c = f.center()
        start = (c.X + n[0] * 0.01, c.Y + n[1] * 0.01, c.Z + n[2] * 0.01)
        mid = tuple(start[i] + n[i] * reach / 2 for i in range(3))
        return not line_inside_intervals(shape, mid, n, reach / 2)

    fillets, chamfers = [], []
    for f in shape.faces():
        t = face_type(f)
        if t in ("cylindrical", "toroidal"):
            from OCP.BRepAdaptor import BRepAdaptor_Surface

            s = BRepAdaptor_Surface(f.wrapped)
            if t == "cylindrical":
                r = s.Cylinder().Radius()
                span = s.LastUParameter() - s.FirstUParameter()
                ax = s.Cylinder().Axis()
                loc, d = ax.Location(), ax.Direction()
                c = f.center()
                w = np.array([c.X - loc.X(), c.Y - loc.Y(), c.Z - loc.Z()])
                dd = np.array([d.X(), d.Y(), d.Z()])
                radial = w - dd * (w @ dd)
                n = np.array(face_normal(f))
                convex = float(radial @ n) > 0
            else:
                r = s.Torus().MinorRadius()
                span, convex = 0.0, True
            if convex and r <= 10.0 and span < 2 * math.pi - 1e-6:
                fillets.append(r)
        elif t == "planar":
            nn = np.array(face_normal(f))
            n = np.abs(nn)
            if n.max() < 1 - 1e-6 and f.area < 400 and faces_open_space(f, nn.tolist()):
                ang = math.degrees(math.acos(min(1.0, float(n.max()))))
                chamfers.append(ang)
    return {"fillets": len(fillets), "fillet_radii_mm": sorted({round(r, 2) for r in fillets}),
            "chamfers": len(chamfers), "chamfer_angles_deg": sorted({round(a, 1) for a in chamfers})}



# ---------------------------------------------------------------- fast round-hole scan

def round_holes(shape) -> list[dict]:
    """Round holes (concave cylinders that close a full turn, coaxial pieces merged): centre,
    axis and diameter only, read analytically from the surfaces. jig.measure.holes gives the
    full description (ends, depth, through, counterbores) but takes about 20 s on a 384 mm
    channel with 160 holes; the style profile and the interface check need only these three."""
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.BRepGProp import BRepGProp
    from OCP.GeomAbs import GeomAbs_Cylinder
    from OCP.gp import gp_Pnt, gp_Vec
    from OCP.GProp import GProp_GProps
    from OCP.TopAbs import TopAbs_REVERSED

    groups: dict[tuple, dict] = {}
    for f in shape.faces():
        s = BRepAdaptor_Surface(f.wrapped)
        if s.GetType() != GeomAbs_Cylinder:
            continue
        cyl = s.Cylinder()
        ax = cyl.Axis()
        loc, d = ax.Location(), ax.Direction()
        dv = np.array([d.X(), d.Y(), d.Z()])
        k = int(np.argmax(np.abs(dv)))
        if dv[k] < 0:
            dv = -dv
        lv = np.array([loc.X(), loc.Y(), loc.Z()])
        foot = lv - dv * (lv @ dv)  # axis point closest to the origin
        u0, u1 = s.FirstUParameter(), s.LastUParameter()
        v0, v1 = s.FirstVParameter(), s.LastVParameter()
        p, du, dvv = gp_Pnt(), gp_Vec(), gp_Vec()
        s.D1((u0 + u1) / 2, (v0 + v1) / 2, p, du, dvv)
        n = du.Crossed(dvv)
        if f.wrapped.Orientation() == TopAbs_REVERSED:
            n.Reverse()
        pv = np.array([p.X(), p.Y(), p.Z()])
        radial = (pv - lv) - dv * ((pv - lv) @ dv)
        if float(radial @ np.array([n.X(), n.Y(), n.Z()])) >= 0:
            continue  # convex: a boss or a shaft, not a hole
        props = GProp_GProps()
        BRepGProp.SurfaceProperties_s(f.wrapped, props)
        c = props.CentreOfMass()
        t = float(np.array([c.X(), c.Y(), c.Z()]) @ dv)
        r = cyl.Radius()
        key = (tuple(np.round(dv, 6)), tuple(np.round(foot, 4)), round(r, 4))
        g = groups.setdefault(key, {"span": 0.0, "t": [], "axis": dv, "foot": foot, "r": r, "area": 0.0})
        g["span"] += u1 - u0
        g["t"].append(t)
    out = []
    for g in groups.values():
        if g["span"] < 2 * math.pi - 1e-6:
            continue
        t = float(np.mean(g["t"]))
        out.append({"center_mm": (g["foot"] + g["axis"] * t).tolist(), "axis": g["axis"].tolist(), "diameter_mm": 2 * g["r"]})
    out.sort(key=lambda h: tuple(round(v, 3) for v in h["center_mm"]))
    return [{"id": f"H{i}", **h} for i, h in enumerate(out, 1)]

# ---------------------------------------------------------------- extraction

def extract(snap, *, wall_spacing_mm: float = 2.0) -> dict:
    """Style profile of a loaded snapshot (or overlay; new parts are left out)."""
    from build123d import Shape

    from jig import measure

    skip_tags = {"field", "reference", "new"}
    occ_by_comp: dict[str, list] = {}
    for o in snap.structure.occurrences:
        if set(o.tags) & skip_tags:
            continue
        occ_by_comp.setdefault(o.component, []).append(o)
    comps = [snap.components[c] for c in sorted(occ_by_comp) if snap.components[c].geometry is not None]
    holes_by_comp: dict[str, list[dict]] = {}
    all_nn: list[float] = []
    for c in comps:
        try:
            hl = round_holes(Shape.cast(snap.local_shape(c.id)))
        except Exception:  # noqa: BLE001 - a part the hole finder cannot read is skipped, and counted
            hl = None
        holes_by_comp[c.id] = hl or []
        for (axis, _d), grp in hole_groups(hl or []).items():
            if len(grp) >= 4:
                all_nn += nn_spacings(grp, axis)
    pitch, support = detect_pitch(all_nn)
    grids = []
    if pitch:
        for c in comps:
            for (axis, d), grp in hole_groups(holes_by_comp[c.id]).items():
                if len(grp) < 6:
                    continue
                fa = _frame_axes(axis)
                if fa is None:
                    continue
                res, fracs = [], []
                for a in fa:
                    r, frac = _residue([float(np.asarray(h["center_mm"]) @ a) for h in grp], pitch)
                    res.append(r)
                    fracs.append(frac)
                if min(fracs) >= 0.8:
                    grids.append({"component": c.id, "name": c.name, "axis_local": list(axis), "diameter_mm": d,
                                  "frame_axes": [a.tolist() for a in fa], "residues_mm": res, "holes": len(grp),
                                  "on_grid_fraction": min(fracs)})
    # fasteners
    by_name: Counter = Counter()
    for c in comps:
        m = SCREW_RE.search(c.name)
        if m:
            by_name[f"M{m.group(1)}"] += len(occ_by_comp[c.id])
    by_hole: Counter = Counter()
    for g in grids:
        size = fastener_for(g["diameter_mm"])
        if size:
            by_hole[size] += g["holes"] * len(occ_by_comp[g["component"]])
    sizes = sorted(set(by_name) | set(by_hole))
    # materials and printed parts
    mats: Counter = Counter()
    printed = []
    for c in comps:
        n = len(occ_by_comp[c.id])
        for b in c.bodies:
            mats[b.material or "none"] += n
        fams = {material_family(b.material) for b in c.bodies} - {None}
        if not fams:
            continue
        shape = Shape.cast(snap.local_shape(c.id))
        mw = measure.min_wall(shape, spacing_mm=wall_spacing_mm, max_samples_per_face=400).get("min_wall_mm")
        habits = edge_habits(shape)
        occ = occ_by_comp[c.id][0].id
        touching = []
        for other in snap.near_occurrence(occ, 0.5):
            if set(snap.occurrences[other].tags) & skip_tags:
                continue
            d = measure.min_distance(snap.shape(occ), snap.shape(other))["distance_mm"]
            if d < 0.05:
                touching.append(snap.occurrences[other].name)
        printed.append({"component": c.id, "name": c.name, "material": min(fams), "min_wall_mm": mw,
                        "holes": len(holes_by_comp[c.id]), "touches": sorted(touching), **habits})
    walls = [p["min_wall_mm"] for p in printed if p["min_wall_mm"] is not None]
    return {
        "hole_grid": {"pitch_mm": pitch, "support_holes": support, "grids": grids,
                      "method": "most common nearest-neighbour spacing of equal holes, then the lattice offset per part"},
        "fasteners": {"sizes": sizes, "from_part_names": dict(sorted(by_name.items())), "from_grid_holes": dict(sorted(by_hole.items()))},
        "printed_wall": {"min_mm": min(walls) if walls else None, "median_mm": float(np.median(walls)) if walls else None,
                         "parts": len(walls), "method": "jig.measure.min_wall, approximate"},
        "materials": {"by_occurrences": dict(sorted(mats.items())), "printed_families": sorted({p["material"] for p in printed})},
        "printed_parts": printed,
        "mounting": {p["name"]: p["touches"] for p in printed},
        "edges": {"printed_parts_with_fillets": sum(1 for p in printed if p["fillets"]),
                  "printed_parts_with_chamfers": sum(1 for p in printed if p["chamfers"]),
                  "fillet_radii_mm": sorted({r for p in printed for r in p["fillet_radii_mm"]}),
                  "printed_parts": len(printed)},
        "components_examined": len(comps),
    }


# ---------------------------------------------------------------- comparison

def compare(profile: dict, shape, *, name: str, material: str | None, placement=None, attach_to: str | None = None,
            snap=None, grid_tolerance_mm: float = 0.1) -> dict:
    """Differences between a new part (part frame shape) and the profile, each with numbers."""
    from jig import measure

    diffs: list[dict] = []
    info: dict = {}
    holes = measure.holes(shape)["holes"]
    pitch = profile["hole_grid"]["pitch_mm"]
    tested: set[str] = set()
    P = None if placement is None else np.asarray(placement, dtype=float).reshape(4, 4)
    # holes against the grid of the part it mounts on
    if pitch and P is not None and attach_to is not None and snap is not None:
        comp = snap.occurrences[attach_to].component
        grids = [g for g in profile["hole_grid"]["grids"] if g["component"] == comp]
        if grids:
            M = snap.placement(attach_to)
            inv = np.linalg.inv(M) @ P  # new part frame -> mount part frame
            mount = snap.shape(attach_to)
            on_mount = []
            for h in holes:
                ends = [P[:3, :3] @ np.asarray(e) + P[:3, 3] for e in h["ends_mm"]]
                d = min(_point_distance(mount, e) for e in ends)
                if d < h["diameter_mm"] / 2 + 0.5:  # the end sits over the mount's own hole when aligned
                    on_mount.append(h)
            for h in on_mount:
                c = inv[:3, :3] @ np.asarray(h["center_mm"]) + inv[:3, 3]
                ax = _axis_key(inv[:3, :3] @ np.asarray(h["axis"]))
                g = next((g for g in grids if tuple(g["axis_local"]) == ax), None)
                if g is None:
                    continue
                tested.add(h["id"])
                offs = [wrap(float(c @ np.asarray(a)) - r, pitch) for a, r in zip(g["frame_axes"], g["residues_mm"])]
                off = math.hypot(*offs)
                if off > grid_tolerance_mm:
                    diffs.append({"item": "hole_grid", "hole": h["id"], "off_grid_mm": off, "offsets_mm": offs, "pitch_mm": pitch,
                                  "mount": snap.occurrences[attach_to].name,
                                  "text": f"{name} {h['id']} is {off:.2f} mm off the {pitch:.0f} mm grid of {snap.occurrences[attach_to].name}"})
            info["holes_on_mount_grid"] = sorted(tested)
    # spacing of the part's own holes
    if pitch:
        for (axis, _d), grp in hole_groups([h for h in holes if h["id"] not in tested]).items():
            fa = _frame_axes(axis)
            if fa is None or len(grp) < 2:
                continue
            for i in range(len(grp)):
                for j in range(i + 1, len(grp)):
                    dv = np.asarray(grp[j]["center_mm"]) - np.asarray(grp[i]["center_mm"])
                    for a in fa:
                        comp_ = float(dv @ a)
                        r = wrap(comp_, pitch)
                        if abs(r) > grid_tolerance_mm:
                            diffs.append({"item": "hole_grid", "holes": [grp[i]["id"], grp[j]["id"]], "spacing_mm": abs(comp_), "pitch_mm": pitch,
                                          "off_pitch_mm": abs(r),
                                          "text": f"{name} {grp[i]['id']}-{grp[j]['id']} spacing {abs(comp_):.2f} mm is {abs(r):.2f} mm off a multiple of the {pitch:.0f} mm pitch"})
    # fasteners
    sizes = profile["fasteners"]["sizes"]
    used = Counter()
    for h in holes:
        if h["diameter_mm"] > FASTENER_HOLE_MAX_MM:
            continue  # a bore or a relief, not a fastener hole
        used[fastener_for(h["diameter_mm"]) or f"unsized {h['diameter_mm']:.2f}"] += 1
    info["hole_sizes"] = dict(sorted(used.items()))
    for s, n in sorted(used.items()):
        if s.startswith("unsized") or s not in sizes:
            diffs.append({"item": "fasteners", "size": s, "holes": n, "robot_sizes": sizes,
                          "text": f"{name} has {n} hole(s) for {s}; the robot uses {', '.join(sizes) or 'no sized fasteners'}"})
    # wall
    fam = material_family(material)
    wall = profile["printed_wall"]
    if fam is not None and wall["min_mm"] is not None:
        mw = measure.min_wall(shape, spacing_mm=1.0).get("min_wall_mm")
        info["min_wall_mm"] = mw
        if mw is not None and mw < wall["min_mm"] - 1e-6:
            diffs.append({"item": "wall", "min_wall_mm": mw, "robot_min_mm": wall["min_mm"], "robot_median_mm": wall["median_mm"],
                          "text": f"{name} has a {mw:.2f} mm wall, thinner than any printed part on the robot ({wall['min_mm']:.2f} mm; median {wall['median_mm']:.2f})"})
    # material
    fams = profile["materials"]["printed_families"]
    if fam is not None and fams and fam not in fams:
        diffs.append({"item": "material", "material": fam, "robot_printed": fams,
                      "text": f"{name} is {fam}; the robot's printed parts are {', '.join(fams)}"})
    # fillets and chamfers
    if fam is not None:
        e = edge_habits(shape)
        info["edges"] = e
        prof = profile["edges"]
        n = prof["printed_parts"]
        for item, key, with_key in (("fillets", "fillets", "printed_parts_with_fillets"), ("chamfers", "chamfers", "printed_parts_with_chamfers")):
            if n == 0:
                continue
            robot_uses = prof[with_key] * 2 >= n
            if e[key] and prof[with_key] == 0:
                diffs.append({"item": item, "count": e[key], "robot_parts_with": 0, "robot_printed_parts": n,
                              "text": f"{name} has {e[key]} {item}; none of the robot's {n} printed parts have any"})
            elif not e[key] and robot_uses:
                diffs.append({"item": item, "count": 0, "robot_parts_with": prof[with_key], "robot_printed_parts": n,
                              "text": f"{name} has no {item}; {prof[with_key]} of the robot's {n} printed parts have them"})
    if attach_to is not None and snap is not None:
        info["mounts_to"] = snap.occurrences[attach_to].name
    return {"differences": diffs, "info": info}


def _point_distance(shape, p) -> float:
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeVertex
    from OCP.BRepExtrema import BRepExtrema_DistShapeShape
    from OCP.gp import gp_Pnt

    v = BRepBuilderAPI_MakeVertex(gp_Pnt(*[float(x) for x in p])).Vertex()
    d = BRepExtrema_DistShapeShape(v, shape.wrapped)
    return d.Value() if d.IsDone() and d.NbSolution() else math.inf
