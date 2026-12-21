"""Stage 1: part checks. Every part-level requirement against the built part, with jig.part
and jig.measure. Each result holds the measured value, the limit, pass or fail, and for a
failure one sentence with its numbers that a builder can act on."""

from __future__ import annotations

import math
from pathlib import Path

from jig.core import JigError

EPS_MM3 = 1e-3


def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _fmt(v) -> str:
    return " x ".join(f"{x:.2f}" for x in v)


def _res(r, part, status, measured, limit, message=None, **extra) -> dict:
    out = {"id": r.id, "kind": r.kind, "stage": "part", "parts": [part.id], "status": status,
           "measured": measured, "limit": limit}
    if status != "pass" and message:
        out["message"] = message
    out.update(extra)
    return out


def build_part(part, parts_dir: Path, cache=None):
    """Build a brief part from its file with the brief's parameter values."""
    from jig.part import build

    path = Path(parts_dir) / part.filename
    if not path.is_file():
        raise JigError("part_file_missing", f"part {part.id!r}: no file {part.filename!r} in {str(parts_dir)!r}", part=part.id,
                       fix=f"write the part file {part.filename!r}, or point --parts at the folder that holds it")
    if path.suffix.lower() in (".yaml", ".yml"):
        return build(path, {k: str(v) for k, v in part.params.items()} or None, cache=cache)
    if part.params:
        raise JigError("part_params_need_yaml", f"part {part.id!r}: the brief fixes parameters, so the part must be a .yaml part file", part=part.id,
                       fix="write the part as a .yaml part file, or remove params from the brief's part")
    return None


def effective_orientation(part, build_result=None):
    """(orientation, where from): the brief part's print_orientation, else the part file's
    (`print_orientation` at the top of the .yaml), else (None, None). Both have bed_normal and
    bed_x. The brief's wins: it is the approved contract."""
    if part.print_orientation is not None:
        return part.print_orientation, "brief"
    po = getattr(getattr(build_result, "part", None), "print_orientation", None)
    if po is not None:
        return po, "part file"
    return None, None


def _no_orientation(r, part, limit):
    return _res(r, part, "unknown", {"orientation_from": None}, limit,
                f"{r.id} {part.name}: no print orientation in the brief or the part file, so how it sits on the bed is not known.",
                fix=f"give parts[{part.id}].print_orientation in the brief, or print_orientation: {{bed_normal: [0, 0, -1]}} in the part file")


def axis_offset(point, center, axis) -> float:
    w = _sub(point, center)
    t = _dot(w, axis)
    return math.sqrt(max(0.0, _dot(w, w) - t * t))


def angle_deg(a, b) -> float:
    c = abs(_dot(a, b)) / math.sqrt(_dot(a, a) * _dot(b, b))
    return math.degrees(math.acos(min(1.0, c)))


def match_hole(holes: list[dict], point, axis) -> tuple[dict | None, float, float]:
    """Hole whose axis passes nearest the point among roughly parallel holes."""
    best, off, ang = None, math.inf, 90.0
    for h in holes:
        a = angle_deg(h["axis"], axis)
        if a > 10.0:
            continue
        o = axis_offset(point, h["center_mm"], h["axis"])
        if o < off:
            best, off, ang = h, o, a
    return best, off, ang


# ---------------------------------------------------------------- the checks

def check_bounding_box(r, part, shape, ctx):
    from jig import measure

    bb = measure.bounding_box(shape)["bbox_mm"]
    size = bb["size"]
    diffs = [s - w for s, w in zip(size, r.size_mm)]
    bad = [i for i, d in enumerate(diffs) if abs(d) > r.tolerance_mm]
    mdiffs = []
    if r.min_mm is not None:
        mdiffs = [m - w for m, w in zip(bb["min"], r.min_mm)]
        bad_m = [i for i, d in enumerate(mdiffs) if abs(d) > r.tolerance_mm]
    else:
        bad_m = []
    measured = {"size_mm": size, "min_mm": bb["min"]}
    limit = {"size_mm": list(r.size_mm), "tolerance_mm": r.tolerance_mm, **({"min_mm": list(r.min_mm)} if r.min_mm else {})}
    if not bad and not bad_m:
        return _res(r, part, "pass", measured, limit)
    axes = "xyz"
    words = [f"{axes[i]} is {abs(diffs[i]):.2f} mm {'over' if diffs[i] > 0 else 'under'}" for i in bad]
    words += [f"it starts {abs(mdiffs[i]):.2f} mm {'above' if mdiffs[i] > 0 else 'below'} {r.min_mm[i]:g} on {axes[i]}" for i in bad_m]
    msg = f"{r.id} {part.name}: bounding box is {_fmt(size)} mm; the brief asks {_fmt(r.size_mm)} ± {r.tolerance_mm:g} mm ({', '.join(words)})."
    return _res(r, part, "fail", measured, limit, msg)


def check_volume_range(r, part, shape, ctx):
    from jig import measure

    v = measure.volume(shape)["volume_mm3"]
    ok = r.min_mm3 <= v <= r.max_mm3
    msg = None if ok else (f"{r.id} {part.name}: volume is {v:.0f} mm³, outside {r.min_mm3:.0f} to {r.max_mm3:.0f} mm³ "
                           f"({'over by ' + format(v - r.max_mm3, '.0f') if v > r.max_mm3 else 'under by ' + format(r.min_mm3 - v, '.0f')} mm³).")
    return _res(r, part, "pass" if ok else "fail", {"volume_mm3": v}, {"min_mm3": r.min_mm3, "max_mm3": r.max_mm3}, msg)


def check_holes(r, part, shape, ctx):
    hl = ctx.holes()
    problems, rows = [], []
    if r.count is not None and len(hl) != r.count:
        problems.append(f"it has {len(hl)} round holes, the brief asks {r.count}")
    if r.diameter_mm is not None:
        for h in hl:
            if abs(h["diameter_mm"] - r.diameter_mm) > r.diameter_tolerance_mm:
                problems.append(f"{h['id']} at {_fmt(h['center_mm'])} is {h['diameter_mm']:.2f} mm, not {r.diameter_mm:g} ± {r.diameter_tolerance_mm:g}")
    for k, spec in enumerate(r.holes):
        label = spec.name or f"hole {k + 1}"
        h, off, ang = match_hole(hl, spec.point_mm, spec.axis)
        if h is None:
            problems.append(f"{label}: no hole along {list(spec.axis)} near {_fmt(spec.point_mm)}")
            rows.append({"name": label, "found": None})
            continue
        row = {"name": label, "hole": h["id"], "offset_mm": off, "angle_deg": ang, "diameter_mm": h["diameter_mm"], "through": h["through"]}
        rows.append(row)
        if off > r.position_tolerance_mm:
            problems.append(f"{label} ({h['id']}) axis is {off:.2f} mm from {_fmt(spec.point_mm)} (limit {r.position_tolerance_mm:g})")
        if ang > r.angle_tolerance_deg:
            problems.append(f"{label} ({h['id']}) is tilted {ang:.2f}° (limit {r.angle_tolerance_deg:g}°)")
        if abs(h["diameter_mm"] - spec.diameter_mm) > r.diameter_tolerance_mm:
            problems.append(f"{label} ({h['id']}) is {h['diameter_mm']:.2f} mm across, the brief asks {spec.diameter_mm:g} ± {r.diameter_tolerance_mm:g}")
        if spec.through is not None and h["through"] != spec.through:
            problems.append(f"{label} ({h['id']}) is {'through' if h['through'] else 'blind'}, the brief asks {'through' if spec.through else 'blind'}")
    measured = {"count": len(hl), "holes": rows}
    limit = {"count": r.count, "diameter_mm": r.diameter_mm, "position_tolerance_mm": r.position_tolerance_mm,
             "diameter_tolerance_mm": r.diameter_tolerance_mm, "angle_tolerance_deg": r.angle_tolerance_deg}
    if not problems:
        return _res(r, part, "pass", measured, limit)
    return _res(r, part, "fail", measured, limit, f"{r.id} {part.name}: " + "; ".join(problems) + ".")


def _nearest_face(shape, point):
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeVertex
    from OCP.BRepExtrema import BRepExtrema_DistShapeShape
    from OCP.gp import gp_Pnt

    v = BRepBuilderAPI_MakeVertex(gp_Pnt(*point)).Vertex()
    best = (math.inf, None, None)
    for f in shape.faces():
        d = BRepExtrema_DistShapeShape(v, f.wrapped)
        if d.IsDone() and d.NbSolution() and d.Value() < best[0]:
            p = d.PointOnShape2(1)
            best = (d.Value(), f, (p.X(), p.Y(), p.Z()))
    return best


def check_faces(r, part, shape, ctx):
    from jig.part.selectors import face_normal

    rows, problems = [], []
    for spec in r.faces:
        dist, face, p = _nearest_face(shape, spec.point_mm)
        if face is None or dist > r.point_tolerance_mm:
            problems.append(f"no face of the part at {_fmt(spec.point_mm)} for '{spec.name}' (nearest is {dist:.2f} mm away)")
            rows.append({"name": spec.name, "distance_mm": dist})
            continue
        n = face_normal(face, p)
        a = math.degrees(math.acos(max(-1.0, min(1.0, _dot(n, spec.normal)))))
        rows.append({"name": spec.name, "distance_mm": dist, "normal": list(n), "angle_deg": a})
        if a > r.angle_tolerance_deg:
            problems.append(f"face '{spec.name}' faces {_fmt(n)}, {a:.2f}° from the brief's {_fmt(spec.normal)}")
    limit = {"angle_tolerance_deg": r.angle_tolerance_deg, "point_tolerance_mm": r.point_tolerance_mm}
    if not problems:
        return _res(r, part, "pass", {"faces": rows}, limit)
    return _res(r, part, "fail", {"faces": rows}, limit, f"{r.id} {part.name}: " + "; ".join(problems) + ".")


def check_points(r, part, shape, ctx):
    from jig import measure

    rows, problems = [], []
    for k, spec in enumerate(r.points):
        w = measure.point_inside(shape, spec.point_mm)["where"]
        rows.append({"name": spec.name or f"point {k + 1}", "where": w, "want": spec.where})
        if w != spec.where:
            problems.append(f"{spec.name or 'point ' + str(k + 1)} at {_fmt(spec.point_mm)} is {w.replace('_', ' ')}, the brief asks {spec.where}")
    if not problems:
        return _res(r, part, "pass", {"points": rows}, {"points": len(rows)})
    return _res(r, part, "fail", {"points": rows}, {"points": len(rows)}, f"{r.id} {part.name}: " + "; ".join(problems) + ".")


def box_solid(lo, hi):
    from build123d import Box, Pos

    size = [b - a for a, b in zip(lo, hi)]
    return Pos(*[(a + b) / 2 for a, b in zip(lo, hi)]) * Box(*size)


def overlap_volume(a, b) -> float:
    """Volume shared by two shapes. A boolean the kernel could not compute is a JigError (the check
    becomes unknown), never 0: a keep-out or a screwdriver's path would otherwise pass unmeasured."""
    from build123d import Shape
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Common

    try:
        op = BRepAlgoAPI_Common(a.wrapped, b.wrapped)
        op.Build()
        ok = op.IsDone()
        common = Shape.cast(op.Shape()) if ok else None
    except Exception as e:  # noqa: BLE001 - an OpenCascade failure: unknown, not 0
        ok, common, why = False, None, f"{type(e).__name__}: {e}"
    else:
        why = "the boolean reported an error"
    if not ok:
        raise JigError("boolean_failed", f"the geometry kernel could not compute the shared volume ({why}), so it is not known",
                       fix="rebuild the part (a tiny sliver or a face that touches the box exactly can do this), or move the "
                           "box or the part by a little; then check again")
    return sum(sol.volume for sol in common.solids())


def check_keep_out_part(r, part, shape, ctx):
    from jig import measure

    zone = box_solid(r.box.min_mm, r.box.max_mm)
    v = overlap_volume(shape, zone)
    d = measure.min_distance(shape, zone)["distance_mm"]
    limit = {"overlap_volume_mm3": 0.0, "min_mm": r.min_mm}
    box = f"the keep-out box {_fmt(r.box.min_mm)} to {_fmt(r.box.max_mm)} mm (part frame)"
    if v > EPS_MM3:
        return _res(r, part, "fail", {"overlap_volume_mm3": v, "distance_mm": 0.0}, limit,
                    f"{r.id} {part.name}: {v:.1f} mm³ of the part is inside {box}; none is allowed.")
    if d < r.min_mm - 1e-9:
        return _res(r, part, "fail", {"overlap_volume_mm3": v, "distance_mm": d}, limit,
                    f"{r.id} {part.name}: the part comes {d:.2f} mm from {box}; it must stay {r.min_mm:g} mm away.")
    return _res(r, part, "pass", {"overlap_volume_mm3": v, "distance_mm": d}, limit)


def orient_matrix(orient):
    """3x3 rotation taking part-frame directions to bed-frame (bed_normal -> -Z, bed_x -> +X)."""
    import numpy as np

    z = -np.asarray(orient.bed_normal, dtype=float)
    if orient.bed_x is not None:
        x = np.asarray(orient.bed_x, dtype=float)
    else:
        ref = np.array([1.0, 0, 0]) if abs(z[0]) < 0.9 else np.array([0, 1.0, 0])
        x = ref - z * (ref @ z)
        x /= np.linalg.norm(x)
    y = np.cross(z, x)
    return np.stack([x, y, z])  # rows: bed axes in part coordinates


def _part_points(shape):
    import numpy as np

    from jig.snapshot import geometry as geo

    v, _ = geo.mesh(shape.wrapped, 0.01, 5.0)
    return np.asarray(v, dtype=float)


def check_bed_fit(r, part, shape, ctx):

    bed = r.bed_mm or ctx.brief.team.printer.bed_mm
    limit0 = {"bed_mm": list(bed), "margin_mm": r.margin_mm, "allow_rotation": r.allow_rotation}
    orient, orient_from = ctx.orientation
    if orient is None:
        return _no_orientation(r, part, limit0)
    if not r.allow_rotation and orient.bed_x is None:
        return _res(r, part, "unknown", {"orientation_from": orient_from}, limit0,
                    f"{r.id} {part.name}: the layout on the bed is fixed (allow_rotation false) but the print orientation has no bed_x, so which way the part lies is not known.",
                    fix="give print_orientation.bed_x, or allow rotation on the bed")
    R = orient_matrix(orient)
    pts = _part_points(shape) @ R.T
    height = float(pts[:, 2].max() - pts[:, 2].min())
    avail = [bed[0] - 2 * r.margin_mm, bed[1] - 2 * r.margin_mm, bed[2]]
    angles = [0.0] if not r.allow_rotation else [a * 0.25 for a in range(360)]
    best = None
    for a in angles:
        t = math.radians(a)
        c, s = math.cos(t), math.sin(t)
        x = pts[:, 0] * c - pts[:, 1] * s
        y = pts[:, 0] * s + pts[:, 1] * c
        w, h = float(x.max() - x.min()), float(y.max() - y.min())
        over = max(w - avail[0], h - avail[1])
        if best is None or over < best[0] - 1e-9:
            best = (over, a, w, h)
    over_xy, ang, w, h = best
    over_z = height - avail[2]
    measured = {"footprint_mm": [w, h], "height_mm": height, "rotation_on_bed_deg": ang, "orientation_from": orient_from}
    limit = limit0
    if over_xy <= 1e-6 and over_z <= 1e-6:
        return _res(r, part, "pass", measured, limit)
    parts_ = []
    if over_xy > 1e-6:
        parts_.append(f"footprint {w:.2f} x {h:.2f} mm{' at its best angle (' + format(ang, 'g') + '°)' if r.allow_rotation else ''} "
                      f"is {over_xy:.2f} mm too big for the {avail[0]:g} x {avail[1]:g} mm bed")
    if over_z > 1e-6:
        parts_.append(f"height {height:.2f} mm is {over_z:.2f} mm over the {avail[2]:g} mm build height")
    return _res(r, part, "fail", measured, limit, f"{r.id} {part.name}: printed {'with a fixed layout' if not r.allow_rotation else 'as oriented'}, " + " and ".join(parts_) + ".",
                over_by_mm=max(over_xy, over_z))


def check_parameter_drives(r, part, shape, ctx):
    from jig.part import build

    res = ctx.build_result
    if res is None:
        return _res(r, part, "fail", {}, {}, f"{r.id} {part.name}: the part is not a .yaml part file, so parameter {r.param!r} cannot drive anything.")
    names = [p.name for p in res.part.params]
    if r.param not in names:
        return _res(r, part, "fail", {"params": names}, {"param": r.param}, f"{r.id} {part.name}: the part file has no parameter {r.param!r}; add it and use it in feature {r.feature!r}.")
    fnames = [f.name for f in res.features]
    if r.feature not in fnames:
        return _res(r, part, "fail", {"features": fnames}, {"feature": r.feature}, f"{r.id} {part.name}: the part file has no feature {r.feature!r}.")
    overrides = {k: str(v) for k, v in part.params.items()}
    overrides[r.param] = str(r.test_value)
    alt = build(ctx.part_path, overrides, cache=ctx.cache)
    k = fnames.index(r.feature)

    def delta(br):
        after = br.features[k].metrics["volume_mm3"]
        before = br.features[k - 1].metrics["volume_mm3"] if k else 0.0
        return after - before

    d0, d1 = delta(res), delta(alt)
    base_value = res.params.get(r.param)
    changed = abs(d1 - d0) > 1e-6 * max(1.0, abs(d0))
    measured = {"feature_volume_change_mm3": {"base": d0, "test": d1}, "param_values": {"base": base_value, "test": r.test_value}}
    problems = []
    if not changed:
        problems.append(f"changing {r.param} from {base_value:g} to {r.test_value:g} left feature '{r.feature}' unchanged "
                        f"(its volume change stayed {d0:.3f} mm³); the feature must use {r.param}")
    if r.expect_hole_diameter_mm is not None:
        from jig import measure

        ds = sorted({round(h["diameter_mm"], 4) for h in measure.holes(alt.shape())["holes"]})
        measured["hole_diameters_at_test_mm"] = ds
        if not any(abs(d - r.expect_hole_diameter_mm) < 1e-3 for d in ds):
            problems.append(f"with {r.param} = {r.test_value:g} no hole is {r.expect_hole_diameter_mm:g} mm (diameters {ds})")
    limit = {"param": r.param, "feature": r.feature, "test_value": r.test_value}
    if not problems:
        return _res(r, part, "pass", measured, limit)
    return _res(r, part, "fail", measured, limit, f"{r.id} {part.name}: " + "; ".join(problems) + ".")


def check_mass_limit(r, part, shape, ctx):
    from jig import measure

    v = measure.volume(shape)["volume_mm3"]
    rho, src = part.density()
    m = v * rho / 1000.0
    ok = m <= r.max_g
    msg = None if ok else f"{r.id} {part.name}: mass is {m:.1f} g at {rho:g} g/cm³ ({v:.0f} mm³), {m - r.max_g:.1f} g over the {r.max_g:g} g limit."
    return _res(r, part, "pass" if ok else "fail", {"mass_g": m, "volume_mm3": v, "density_source": src}, {"max_g": r.max_g, "density_g_cm3": rho}, msg)


def material_family(name: str | None) -> tuple[str | None, str | None]:
    """(family, the data entry's key or None) for a material name: a key of the printed or TPU
    data (bambu_petg_basic), its display name (Bambu PETG Basic), or a family itself (PETG)."""
    if name is None or not name.strip():
        return None, None
    from jig.physics._base import data

    n = name.strip()
    pm = data("printed_materials")["materials"]
    tpu = data("tpu")["grades"]
    for key, e in pm.items():
        if n.lower() in (key.lower(), str(e.get("name", "")).lower()):
            return e["family"].upper(), key
    for key, e in tpu.items():
        if n.lower() in (key.lower(), str(e.get("name", "")).lower()):
            return "TPU", key
    families = {e["family"].upper() for e in pm.values()} | {"TPU"}
    if n.upper() in families:
        return n.upper(), None
    first = n.split()[0].upper()  # "TPU 95A" is TPU; "PETG-CF" is not PETG
    return (first if first in families else n.upper()), None


def check_material(r, part, shape, ctx):
    """The part file's material against the brief's: a family (PETG) accepts any material of
    that family; a specific material (bambu_petg_basic) needs that material."""
    got = ctx.build_result.part.material if ctx.build_result is not None else None
    want_fam, want_key = material_family(r.material)
    got_fam, got_key = material_family(got)
    if want_key is not None:  # a specific filament
        ok = got_key == want_key
        rule = "the same material"
    else:
        ok = got_fam is not None and got_fam == want_fam
        rule = f"any {want_fam}"
    msg = None if ok else (f"{r.id} {part.name}: the part file says material {got!r}"
                           + (f" ({got_fam})" if got_fam and got_fam != (got or "").upper() else "")
                           + f"; the brief needs {rule} ({r.material!r}).")
    return _res(r, part, "pass" if ok else "fail", {"material": got, "family": got_fam},
                {"material": r.material, "family": want_fam, "match": "material" if want_key else "family"}, msg)


def check_print_orientation(r, part, shape, ctx):
    from jig.part.selectors import face_normal, face_type

    orient, orient_from = ctx.orientation
    if orient is None:
        return _no_orientation(r, part, {"min_contact_area_mm2": r.min_contact_area_mm2})
    n = tuple(orient.bed_normal)
    pts = _part_points(shape)
    extreme = float((pts @ __import__("numpy").asarray(n)).max())
    area = 0.0
    for f in shape.faces():
        if face_type(f) != "planar":
            continue
        fn = face_normal(f)
        if _dot(fn, n) < 1 - 1e-6:
            continue
        c = f.center()
        if abs(_dot((c.X, c.Y, c.Z), n) - extreme) < 1e-3:
            area += f.area
    ok = area >= r.min_contact_area_mm2
    msg = None if ok else (f"{r.id} {part.name}: only {area:.0f} mm² of flat face sits on the bed facing {list(n)}; "
                           f"the brief needs at least {r.min_contact_area_mm2:g} mm².")
    return _res(r, part, "pass" if ok else "fail", {"bed_contact_area_mm2": area, "orientation_from": orient_from},
                {"min_contact_area_mm2": r.min_contact_area_mm2}, msg)


def check_min_wall(r, part, shape, ctx):
    from jig import measure

    mw = measure.min_wall(shape, spacing_mm=1.0)
    w = mw.get("min_wall_mm")
    if w is None:
        return _res(r, part, "unknown", {"min_wall_mm": None}, {"min_mm": r.min_mm}, f"{r.id} {part.name}: wall could not be measured ({mw.get('reason')}).")
    ok = w >= r.min_mm
    msg = None if ok else f"{r.id} {part.name}: thinnest wall found is {w:.2f} mm (from {_fmt(mw['from_mm'])}), below the {r.min_mm:g} mm minimum."
    return _res(r, part, "pass" if ok else "fail", {"min_wall_mm": w, "method": mw["method"], "exact": mw["refined"]}, {"min_mm": r.min_mm}, msg)


CHECKS = {
    "bounding_box": check_bounding_box,
    "volume_range": check_volume_range,
    "holes": check_holes,
    "faces": check_faces,
    "points": check_points,
    "keep_out": check_keep_out_part,
    "bed_fit": check_bed_fit,
    "parameter_drives": check_parameter_drives,
    "mass_limit": check_mass_limit,
    "material": check_material,
    "print_orientation": check_print_orientation,
    "min_wall": check_min_wall,
}


class PartContext:
    def __init__(self, brief, part, part_path, build_result, shape, cache) -> None:
        self.brief, self.part, self.part_path = brief, part, part_path
        self.build_result, self.shape, self.cache = build_result, shape, cache
        self._holes = None

    @property
    def orientation(self):
        """(print orientation, "brief" | "part file" | None): see effective_orientation."""
        return effective_orientation(self.part, self.build_result)

    def holes(self):
        if self._holes is None:
            from jig import measure

            self._holes = measure.holes(self.shape)["holes"]
        return self._holes


def run_check(r, ctx: PartContext) -> dict:
    try:
        return CHECKS[r.kind](r, ctx.part, ctx.shape, ctx)
    except JigError as e:
        return _res(r, ctx.part, "unknown", {}, {}, f"{r.id} {ctx.part.name}: could not check: {e.message}", error=e.code)
