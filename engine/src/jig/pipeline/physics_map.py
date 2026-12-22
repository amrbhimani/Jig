"""Stage 3 mapping: a load requirement -> jig.physics calculations on the measured part.

Loads, sizes of bought parts and safety factors come only from the brief. Geometry comes from
measuring the built part (jig.measure), the material from the brief's part entry, the layer
direction from the part's print orientation, and infill and walls from the team print settings.
Nothing else is filled in: a calculation that needs an input the brief does not give is a
validation error, never a default.
"""

from __future__ import annotations

import itertools
import json
import math
from typing import Any

# inputs the pipeline supplies itself; everything else a load_calc needs must be in the brief
FILLED = {"material", "direction", "infill_percent", "wall_count", "sustained_load", "temperature_C", "safety_factor"}
# inputs that already say what the material is (a TPU grade, a measured modulus or allowable)
OWN_STRENGTH = {"material", "allowable_MPa", "tpu_grade", "modulus_MPa"}
LOAD_WORDS = ("load_N", "torque_Nm", "force_N", "tension_N", "mass_g", "power_W")


def _materials() -> set[str]:
    from jig.physics import materials

    names = materials.material_names()
    return set(names["printed"]) | set(names["metal"])


def validate_load(r, part) -> list[dict]:
    """Problems with a load requirement that a planner can fix (no kernel needed)."""
    from jig.core import JigError
    from jig.physics import catalog

    out: list[dict] = []

    def add(problem: str, fix: str) -> None:
        out.append({"problem": problem, "fix": fix})

    for name in ("torque_Nm", "load_N"):
        v = getattr(r, name, None)
        if v is not None and v <= 0:
            add(f"{name} must be above 0", f"give the {name.split('_')[0]} the part must carry")
    if part is None:
        return out
    mats = _materials()
    if r.kind in ("load_hex_bore", "load_beam", "load_bolt_bearing") and part.material not in mats:
        add(f"part {part.id!r} material {part.material!r} is not a jig.physics material", f"use one of {sorted(mats)}")
    if r.kind == "load_insert_pullout":
        fam = part.material.lower()
        if part.material not in mats and not any(w in fam for w in ("pla", "petg")):
            add(f"part {part.id!r} material {part.material!r} is not a jig.physics material", f"use one of {sorted(mats)}")
    if r.kind == "load_calc":
        try:
            desc = catalog.describe(r.calc)
        except JigError as e:
            add(e.message, f"use one of {e.data.get('options')}")
            return out
        params = {i["name"]: i for i in desc["inputs"]}
        measured_top = {k.split(".")[0] for k in r.measure}
        unknown = sorted((set(r.inputs) | measured_top) - set(params))
        if unknown:
            add(f"calc {r.calc!r} has no inputs {unknown}", f"its inputs are {sorted(params)}")
        filled_given = sorted(set(r.inputs) & {"safety_factor"})
        if filled_given:
            add("safety_factor goes on the requirement, not in inputs", "move it to the requirement's safety_factor")
        both = sorted(set(flat_inputs(r.inputs)) & set(r.measure))
        if both:
            add(f"{both} are both typed in inputs and measured", "keep each in one place: measure (from the built part) or inputs")
        missing = sorted(n for n, i in params.items() if i["required"] and n not in r.inputs and n not in measured_top and n not in FILLED)
        if missing:
            add(f"calc {r.calc!r} needs {missing}; the pipeline never fills in a load or size", "give each one in inputs with its unit suffix")
        if "material" in params and not (OWN_STRENGTH & set(r.inputs)) and part.material not in mats:
            add(f"part {part.id!r} material {part.material!r} is not a jig.physics material", f"use one of {sorted(mats)} or give allowable_MPa")
    return out


def flat_inputs(inputs: dict, prefix: str = "") -> dict:
    """Inputs as dotted paths to their leaves: {"section": {"height_mm": 3}} -> {"section.height_mm": 3}."""
    out = {}
    for k, v in inputs.items():
        path = f"{prefix}{k}"
        if isinstance(v, dict):
            out.update(flat_inputs(v, path + "."))
        else:
            out[path] = v
    return out


def set_input(inputs: dict, path: str, value) -> None:
    """Set a dotted path in nested inputs, making the dicts on the way (copies, not the brief's)."""
    keys = path.split(".")
    node = inputs
    for k in keys[:-1]:
        node[k] = dict(node.get(k) or {})
        node = node[k]
    node[keys[-1]] = value


# ---------------------------------------------------------------- geometry helpers

def _v(a) -> tuple[float, float, float]:
    return (float(a[0]), float(a[1]), float(a[2]))


def _dot(a, b) -> float:
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _norm(a):
    n = math.sqrt(_dot(a, a))
    return (a[0] / n, a[1] / n, a[2] / n)


def _perp_basis(axis):
    a = _norm(axis)
    ref = (1.0, 0.0, 0.0) if abs(a[0]) < 0.9 else (0.0, 1.0, 0.0)
    u = _norm(_cross(a, ref))
    v = _cross(a, u)
    return u, v


def line_inside_intervals(shape, origin, direction, half_length_mm: float) -> list[tuple[float, float]]:
    """Parameter intervals (mm from origin along direction) where the line is inside material."""
    from OCP.BRepClass3d import BRepClass3d_SolidClassifier
    from OCP.BRepIntCurveSurface import BRepIntCurveSurface_Inter
    from OCP.gp import gp_Dir, gp_Lin, gp_Pnt
    from OCP.TopAbs import TopAbs_IN

    d = _norm(direction)
    o = (origin[0] - d[0] * half_length_mm, origin[1] - d[1] * half_length_mm, origin[2] - d[2] * half_length_mm)
    inter = BRepIntCurveSurface_Inter()
    inter.Init(shape.wrapped, gp_Lin(gp_Pnt(*o), gp_Dir(*d)), 1e-7)
    ws = []
    while inter.More():
        w = inter.W()
        if 0.0 <= w <= 2 * half_length_mm:
            ws.append(w)
        inter.Next()
    ws = sorted({round(w, 9) for w in ws})
    cuts = [0.0, *ws, 2 * half_length_mm]
    out = []
    for a, b in itertools.pairwise(cuts):
        if b - a < 1e-6:
            continue
        m = (a + b) / 2
        p = gp_Pnt(o[0] + d[0] * m, o[1] + d[1] * m, o[2] + d[2] * m)
        inside = False
        for s in shape.solids():
            if BRepClass3d_SolidClassifier(s.wrapped, p, 1e-7).State() == TopAbs_IN:
                inside = True
                break
        if inside:
            a0, b0 = a - half_length_mm, b - half_length_mm
            if out and abs(out[-1][1] - a0) < 1e-6:
                out[-1] = (out[-1][0], b0)
            else:
                out.append((a0, b0))
    return out


def _union(iv):
    iv = sorted(iv)
    out = []
    for a, b in iv:
        if out and a <= out[-1][1] + 1e-6:
            out[-1] = (out[-1][0], max(out[-1][1], b))
        else:
            out.append((a, b))
    return out


def _subtract(iv, cut):
    out = []
    for a, b in iv:
        segs = [(a, b)]
        for c, d in cut:
            nxt = []
            for x, y in segs:
                if d <= x or c >= y:
                    nxt.append((x, y))
                else:
                    if c > x:
                        nxt.append((x, c))
                    if d < y:
                        nxt.append((d, y))
            segs = nxt
        out += segs
    return [s for s in out if s[1] - s[0] > 1e-6]


def hex_engagement(shape, axis_point, axis, across_flats_mm: float, rays: int = 24) -> dict:
    """Length of a hex bore that grips the shaft: along the axis, where the axis itself is in
    the bore (no material) and material lies inside the shaft's corner circle (radius s/sqrt3),
    sampled on a ring just outside the flats (radius s/2 + 0.15 mm)."""
    bb = shape.bounding_box()
    half = bb.diagonal + 10.0
    axis = _norm(axis)
    u, v = _perp_basis(axis)
    r = across_flats_mm / 2 + 0.15
    if r >= across_flats_mm / math.sqrt(3):
        r = (across_flats_mm / 2 + across_flats_mm / math.sqrt(3)) / 2
    core = line_inside_intervals(shape, axis_point, axis, half)
    ring = []
    hits = 0
    for k in range(rays):
        t = 2 * math.pi * k / rays
        off = (u[0] * math.cos(t) + v[0] * math.sin(t), u[1] * math.cos(t) + v[1] * math.sin(t), u[2] * math.cos(t) + v[2] * math.sin(t))
        o = (axis_point[0] + r * off[0], axis_point[1] + r * off[1], axis_point[2] + r * off[2])
        iv = line_inside_intervals(shape, o, axis, half)
        if iv:
            hits += 1
        ring += iv
    grip = _subtract(_union(ring), core)
    length = sum(b - a for a, b in grip)
    return {
        "engagement_mm": length,
        "segments_mm": [[a, b] for a, b in grip],
        "ring_radius_mm": r,
        "rays_touching": hits,
        "rays": rays,
        "method": "ring of lines parallel to the bore axis just outside the flats; material there while the axis is clear",
    }


def root_section(shape, root_point, beam_axis, load_direction) -> dict:
    """Second moment and extreme fibre of the root cut for bending by a load in load_direction,
    from jig.measure.section (I about the neutral axis = J - d.M.d)."""
    from build123d import Face, Plane

    from jig import measure

    n = _norm(beam_axis)
    d0 = _v(load_direction)
    d = _sub_proj(d0, n)
    sec = measure.section(shape, tuple(root_point), n)
    if sec.get("area_mm2", 0.0) <= 0:
        return {"ok": False, "reason": "the cut at the root point does not cross the part"}
    if sec["pieces"] != 1:
        return {"ok": False, "reason": f"the cut at the root crosses {sec['pieces']} separate pieces; give a root point where only the beam is cut"}
    u, v = sec["u"], sec["v"]
    cu, cv = _dot(d, u), _dot(d, v)
    dMd = cu * cu * sec["I_u_mm4"] + cv * cv * sec["I_v_mm4"] - 2 * cu * cv * sec["I_uv_mm4"]
    i_bend = sec["J_mm4"] - dMd
    # extreme fibre: farthest point of the cut from the neutral axis, along d
    bb = shape.bounding_box()
    size = 4 * bb.diagonal + 10
    pl = Plane(origin=tuple(root_point), x_dir=tuple(u), z_dir=n)
    from jig.measure.core import copy_of

    cut = copy_of(shape).intersect(Face.make_rect(size, size, pl))  # a copy: the kernel's booleans alter what they are given
    c = sec["centroid_mm"]
    pts = [v_ for f in cut.faces() for v_ in f.vertices()]
    c_mm = max(abs((p.X - c[0]) * d[0] + (p.Y - c[1]) * d[1] + (p.Z - c[2]) * d[2]) for p in pts)
    depth = c_mm * 2
    return {
        "ok": True,
        "area_mm2": sec["area_mm2"],
        "I_mm4": i_bend,
        "c_mm": c_mm,
        "depth_along_load_mm": depth,
        "centroid_mm": c,
    }


def _sub_proj(d, n):
    k = _dot(d, n)
    return _norm((d[0] - k * n[0], d[1] - k * n[1], d[2] - k * n[2]))


# ---------------------------------------------------------------- running

def _direction(axis, orient, parallel_means_along: bool) -> tuple[str, str]:
    if orient is None:
        return "across", "no print orientation given: strength across the layers assumed"
    up = tuple(-c for c in orient.bed_normal)  # layers stack away from the bed
    c = abs(_dot(_norm(axis), up))
    if parallel_means_along:
        if c > 0.9:
            return "along", "loaded in the plane of the layers (axis stands up from the bed)"
        return "across", "load direction not in the plane of the layers: across the layers"
    if c < 0.1:
        return "along", "beam lies flat in the layers: bending stress along the layers"
    return "across", "beam rises from the bed: bending stress across the layers"


def _compact(res: dict) -> dict:
    keep = ("calc", "status", "governing", "unit", "value", "limit", "safety_factor", "required_safety_factor",
            "formula", "values", "checks", "assumptions", "warnings", "unknowns", "inputs")
    return {k: res[k] for k in keep if k in res}


def run_load(r, part, brief, shape, orientation=None, build=None) -> dict:
    """One load requirement on the built part (part frame). Returns the check result dict.
    `orientation`: the print orientation to use when the brief part gives none (the part file's).
    `build`: the part file's BuildResult, for sizes of named features (load_calc)."""
    from jig.core import JigError
    from jig.physics import catalog

    settings = brief.team.print_settings
    orient = part.print_orientation if part.print_orientation is not None else orientation
    measured: dict[str, Any] = {}
    matched: dict[str, dict] = {}
    unmeasured: dict[str, dict] = {}
    notes: list[str] = []
    base: dict[str, Any] = {"safety_factor": r.safety_factor}
    if r.sustained_load:
        base["sustained_load"] = True
    if r.temperature_C is not None:
        base["temperature_C"] = r.temperature_C

    def infill(params) -> dict:
        out = {}
        if settings.infill_percent is not None and "infill_percent" in params:
            out["infill_percent"] = settings.infill_percent
        if settings.wall_count is not None and "wall_count" in params:
            out["wall_count"] = settings.wall_count
        return out

    if r.kind == "load_hex_bore":
        eng = hex_engagement(shape, r.axis_point_mm, r.axis, r.across_flats_mm)
        measured = {"engagement_mm": eng["engagement_mm"], "rays_touching": eng["rays_touching"], "method": eng["method"]}
        if eng["engagement_mm"] <= 1e-6:
            return _unknown(r, part, measured, f"no hex bore of {r.across_flats_mm} mm across flats found on the axis through {list(r.axis_point_mm)}")
        direction, why = _direction(r.axis, orient, parallel_means_along=True)
        notes.append(why)
        calc = "hex_bore_printed"
        inputs = {"across_flats_mm": r.across_flats_mm, "engagement_mm": eng["engagement_mm"], "torque_Nm": r.torque_Nm,
                  "material": part.material, "direction": direction, **base, **infill({"infill_percent"})}
    elif r.kind == "load_beam":
        sec = root_section(shape, r.root_point_mm, r.beam_axis, r.load_direction)
        if not sec["ok"]:
            return _unknown(r, part, {}, sec["reason"])
        measured = {k: sec[k] for k in ("area_mm2", "I_mm4", "c_mm", "depth_along_load_mm")}
        direction, why = _direction(r.beam_axis, orient, parallel_means_along=False)
        notes.append(why)
        calc = "beam"
        inputs = {"support": r.support, "load_type": "point", "length_mm": r.length_mm, "load_N": r.load_N,
                  "section": {"shape": "general", "area_mm2": sec["area_mm2"], "I_mm4": sec["I_mm4"], "c_mm": sec["c_mm"]},
                  "material": part.material, "direction": direction, **base, **infill({"infill_percent"})}
        if r.max_deflection_mm is not None:
            inputs["max_deflection_mm"] = r.max_deflection_mm
    elif r.kind == "load_bolt_bearing":
        from jig import measure

        hl = measure.holes(shape)["holes"]
        best = _nearest_hole(hl, r.hole_point_mm)
        if best is None or best[0] > 0.5:
            return _unknown(r, part, {}, f"no round hole passes within 0.5 mm of {list(r.hole_point_mm)}")
        h = best[1]
        measured = {"hole": h["id"], "hole_diameter_mm": h["diameter_mm"], "thickness_mm": h["depth_mm"]}
        direction, why = _direction(h["axis"], orient, parallel_means_along=True)
        notes.append(why)
        calc = "bolt_bearing_printed"
        inputs = {"load_N": r.load_N, "bolt_diameter_mm": r.bolt_diameter_mm, "thickness_mm": h["depth_mm"],
                  "material": part.material, "direction": direction, **base, **infill({"infill_percent"})}
    elif r.kind == "load_insert_pullout":
        calc = "insert_pullout"
        inputs = {"size": r.size, "method": r.method, "material": part.material, "load_N": r.load_N,
                  "safety_factor": r.safety_factor, **infill({"infill_percent"})}
    else:  # load_calc
        calc = r.calc
        params = {i["name"] for i in catalog.describe(calc)["inputs"]}
        inputs = json.loads(json.dumps(r.inputs))
        for name, mspec in r.measure.items():
            got, why = _measure(shape, mspec, build)
            if got is None:
                return _unknown(r, part, measured, f"{name}: {why}")
            set_input(inputs, name, got)
            measured[name] = got
        if not r.sizes_from_brief_ok:
            typed = {k: float(v) for k, v in flat_inputs(r.inputs).items()
                     if k.endswith("_mm") and isinstance(v, (int, float)) and not isinstance(v, bool)
                     and k.split(".")[-1] not in NOT_PART_SIZES}
            # a hex engagement measured on the part found a bore of that size across flats
            seen_af = {m.across_flats_mm for m in r.measure.values() if m.what == "hex_engagement"}
            if typed.get("across_flats_mm") in seen_af:
                typed.pop("across_flats_mm")
            if typed and build is not None:
                found, missing = match_typed_sizes(build, typed, r.calc)
                for name, f in found.items():
                    set_input(inputs, name, f["value"])
                    measured[name] = f["value"]
                matched = found
                unmeasured = missing
            else:
                unmeasured = {k: {"typed": v, "nearest": []} for k, v in typed.items()}
        inputs["safety_factor"] = r.safety_factor
        if "material" in params and not (OWN_STRENGTH & set(inputs)) and part.material in _materials():
            inputs["material"] = part.material
        for k in ("sustained_load", "temperature_C"):
            if k in base and k in params:
                inputs[k] = base[k]
        inputs.update({k: v for k, v in infill(params).items() if k not in inputs})
        if "safety_factor" not in params:
            inputs.pop("safety_factor")
    try:
        res = catalog.run(calc, inputs).to_dict()
    except JigError as e:
        return _unknown(r, part, measured, f"{calc}: {e.message}")
    status = res.get("status", "unknown")
    out = {
        "id": r.id,
        "kind": r.kind,
        "stage": "physics",
        "parts": [part.id],
        "status": status,
        "measured": measured,
        "calc": calc,
        "margin": {"safety_factor": res.get("safety_factor"), "required_safety_factor": res.get("required_safety_factor"),
                   "governing": res.get("governing"), "value": res.get("value"), "limit": res.get("limit"), "unit": res.get("unit")},
        "assumptions": [
            *(["measured on the built part: " + ", ".join(f"{k} {v:.2f}" for k, v in measured.items() if isinstance(v, float))]
              if any(isinstance(v, float) for v in measured.values()) else []),
            *notes, *res.get("assumptions", [])],
        "result": _compact(res),
        "to_reviewer": status in ("fail", "borderline", "unknown"),
    }
    if matched:
        out["matched_sizes"] = matched
        out["assumptions"].insert(0, "typed sizes found on the built part: " + ", ".join(
            f"{k} {f['value']:.2f} ({f['feature']} along {f['along']}{', free' if f['free'] else ''})" for k, f in matched.items()))
    if unmeasured and status in ("pass", "borderline"):
        extent = EXTENT_INPUTS.get(r.calc, ())

        def one(k, u):
            if build is None:
                why = "the part file could not be rebuilt to measure it"
            elif k in extent:
                why = "no feature of the built part has these sizes together, each along its own axis"
            else:
                why = "not the size of a piece of material, so only load_calc.measure can measure it"
            near = "; nearest feature sizes " + ", ".join(f"{n['feature']} {n['size_mm']:.2f} along {n['along']}" for n in u["nearest"]) if u["nearest"] else ""
            return f"{k} {u['typed']:g} ({why}{near})"

        sizes = "; ".join(one(k, u) for k, u in unmeasured.items())
        out.update(status="unknown", to_reviewer=True, unmeasured_sizes={k: u["typed"] for k, u in unmeasured.items()},
                   calc_status=status,
                   message=(f"{r.id} {part.name}: {calc} gives {status}, but these sizes typed into the brief could not be measured "
                            f"on the built part: {sizes}."),
                   fix="name where to measure each with load_calc.measure (feature_size of a part feature, hex_engagement, "
                       "hole_depth, hole_diameter) or correct the typed size; if a size belongs to another part, set "
                       "sizes_from_brief_ok: true")
        return out
    if status in ("fail", "borderline"):
        m = out["margin"]
        geo = ", ".join(f"{k} {v:.2f}" for k, v in measured.items() if isinstance(v, float))
        out["message"] = (
            f"{r.id} {part.name}: {m['governing']} {m['value']:.2f} {m['unit']} against {m['limit']:.2f} {m['unit']} allowed "
            f"gives a safety factor of {m['safety_factor']:.2f}, {_against(status, m, res)}"
            + (f" (measured {geo})" if geo else "") + "."
        )
    return out


def _measure(shape, m, build=None) -> tuple[float | None, str | None]:
    """One load_calc size measured on the built part (see brief.Measure): (value, why not)."""
    if m.what == "feature_size":
        if build is None:
            return None, f"feature {m.feature!r} cannot be measured: the part file could not be rebuilt (not a part file?)"
        if m.feature not in build.state.tools:
            names = [f.name for f in build.features if f.name in build.state.tools]
            return None, f"the part file has no solid feature named {m.feature!r} (it has {names})"
        v = feature_size(build, m.feature, m.direction, m.free)
        if v is None or v <= 1e-6:
            return None, f"feature {m.feature!r} leaves no material{' of its own' if m.free else ''} on the built part"
        return v, None
    if m.what == "hex_engagement":
        eng = hex_engagement(shape, m.point_mm, m.axis, m.across_flats_mm)["engagement_mm"]
        return (eng, None) if eng > 1e-6 else (None, f"no hex bore of {m.across_flats_mm} mm across flats on the axis through {list(m.point_mm)}")
    from jig import measure

    best = _nearest_hole(measure.holes(shape)["holes"], m.point_mm)
    if best is None or best[0] > 0.5:
        return None, f"no round hole passes within 0.5 mm of {list(m.point_mm)}"
    return best[1]["depth_mm" if m.what == "hole_depth" else "diameter_mm"], None


# mm inputs that describe the load, the motion or a standard profile, not a size of the part
NOT_PART_SIZES = {"deflection_mm", "max_deflection_mm", "load_position_mm", "distance_mm", "stretched_length_mm",
                  "pitch_mm", "module_mm", "force_point_mm", "offset_mm"}
MATCH_TOL_MM = 0.05  # a typed size this close to a measured feature size is that size
# load_calc inputs that are the extent of a piece of material, which can be found on the built
# part from the brief's typed value (see match_typed_sizes); flat input paths
EXTENT_INPUTS = {
    "fin_bending": ("length_mm", "thickness_mm", "width_mm"),
    "beam": ("length_mm", "section.width_mm", "section.height_mm", "section.diameter_mm"),
    "section_rectangle": ("width_mm", "height_mm"),
}
AXES = {"x": (1.0, 0.0, 0.0), "y": (0.0, 1.0, 0.0), "z": (0.0, 0.0, 1.0)}
ADDITIVE = ("new", "join")


def extent_along(shape, direction) -> float | None:
    """How far a shape reaches along a direction (max - min of the projection), from a tight
    bounding box of the shape turned so the direction is z."""
    from OCP.Bnd import Bnd_Box
    from OCP.BRepBndLib import BRepBndLib
    from OCP.BRepBuilderAPI import BRepBuilderAPI_Transform
    from OCP.gp import gp_Ax3, gp_Dir, gp_Pnt, gp_Trsf

    if shape is None or not shape.solids():
        return None
    d = _norm(direction)
    t = gp_Trsf()
    t.SetTransformation(gp_Ax3(gp_Pnt(0, 0, 0), gp_Dir(*d)))  # world -> frame whose z is d
    moved = BRepBuilderAPI_Transform(shape.wrapped, t, True).Shape()
    box = Bnd_Box()
    BRepBndLib.AddOptimal_s(moved, box, False, False)
    if box.IsVoid():
        return None
    z0, z1 = box.CornerMin().Z(), box.CornerMax().Z()
    return z1 - z0


def feature_material(build, feature: str, free: bool = True):
    """The material of the built part that a feature made: its tool solid(s) common with the
    finished part (cut features: the tool clipped to the part's box). free: minus every other
    additive feature's tool, leaving the part of it that sticks out on its own."""
    import build123d as bd

    tools = build.state.tools.get(feature)
    if not tools:
        return None
    final = build.shape()
    add = [t for op, _, t in tools if op in ADDITIVE]
    if add:
        mat = final & _fuse(add)
        if free:
            others = [t for name, tl in build.state.tools.items() if name != feature for op, _, t in tl if op in ADDITIVE]
            if others:
                mat = mat - _fuse(others)
        return mat
    bb = final.bounding_box()
    box = bd.Pos(bb.center()) * bd.Box(bb.size.X + 1e-3, bb.size.Y + 1e-3, bb.size.Z + 1e-3)
    return _fuse([t for _, _, t in tools]) & box


def _fuse(shapes):
    out = shapes[0]
    for s in shapes[1:]:
        out = out + s
    return out


def feature_size(build, feature: str, direction, free: bool = True) -> float | None:
    mat = feature_material(build, feature, free)
    return extent_along(mat, direction)


def feature_sizes(build) -> list[dict]:
    """Every feature's size along the part axes: the material it made on its own (free) and
    all of it, for additive features; the clipped tool for cuts and holes."""
    out = []
    for name, tl in build.state.tools.items():
        additive = any(op in ADDITIVE for op, _, _ in tl)
        for free in ((True, False) if additive else (False,)):
            try:
                mat = feature_material(build, name, free)
            except Exception:  # noqa: BLE001, S112 - a boolean that fails just gives no size
                continue
            for ax, d in AXES.items():
                v = extent_along(mat, d)
                if v is not None and v > 1e-6:
                    out.append({"feature": name, "along": ax, "free": free, "size_mm": v})
    return out


def match_typed_sizes(build, typed: dict[str, float], calc: str) -> tuple[dict, dict]:
    """Look for typed sizes on the built part. Only inputs that are the extent of a piece of
    material (EXTENT_INPUTS: a fin's length, thickness and width; a beam's length and section)
    can be found this way, and only together: every one of them must be the free size of one
    feature, each along a different part axis. Anything else (a bore's grip, a hole) is never
    confirmed by a size that merely has the same value. Returns (found: input -> {value,
    feature, along, free}, missing: input -> {typed, nearest: [...]})."""
    sizes = feature_sizes(build)
    extent = [k for k in typed if k in EXTENT_INPUTS.get(calc, ())]
    found: dict[str, dict] = {}
    if extent:
        by_feature: dict[str, list] = {}
        for s in sizes:
            if s["free"]:
                by_feature.setdefault(s["feature"], []).append(s)
        for name, fs in by_feature.items():
            for axes in itertools.permutations(AXES, len(extent)):
                pick = {}
                for k, ax in zip(extent, axes):
                    s = next((s for s in fs if s["along"] == ax and abs(s["size_mm"] - typed[k]) <= MATCH_TOL_MM), None)
                    if s is None:
                        break
                    pick[k] = {"value": s["size_mm"], "feature": name, "along": ax, "free": True}
                if len(pick) == len(extent):
                    found = pick
                    break
            if found:
                break
    missing = {}
    for name, v in typed.items():
        if name in found:
            continue
        near = sorted((s for s in sizes if s["free"] or not any(t["feature"] == s["feature"] and t["free"] for t in sizes)),
                      key=lambda s: abs(s["size_mm"] - v))[:2]
        missing[name] = {"typed": v, "nearest": [{k: s[k] for k in ("feature", "along", "size_mm")} for s in near]}
    return found, missing


def _against(status: str, m: dict, res: dict) -> str:
    """How the safety factor stands against the required one, in words that match the numbers:
    below it (fail), within the borderline band above it, or above it but borderline because of
    a warning (creep, heat) the numbers do not include."""
    from jig.physics._base import BORDERLINE_BAND

    sf, req = m["safety_factor"], m["required_safety_factor"]
    if status == "fail":
        return f"below the required {req:g}"
    if sf is not None and req and sf < req * (1 + BORDERLINE_BAND):
        return f"within {BORDERLINE_BAND:.0%} above the required {req:g}"
    warn = "; ".join(res.get("warnings") or []) or "a warning in the calculation"
    return f"above the required {req:g}, but borderline because {warn[0].lower() + warn[1:] if warn else warn}"


def _unknown(r, part, measured, reason: str) -> dict:
    return {"id": r.id, "kind": r.kind, "stage": "physics", "parts": [part.id], "status": "unknown", "measured": measured,
            "reason": reason, "message": f"{r.id} {part.name}: could not compute: {reason}.", "to_reviewer": True}


def _nearest_hole(holes, point):
    best = None
    for h in holes:
        c, a = h["center_mm"], h["axis"]
        w = (point[0] - c[0], point[1] - c[1], point[2] - c[2])
        t = _dot(w, a)
        off = math.sqrt(max(0.0, _dot(w, w) - t * t))
        if best is None or off < best[0]:
            best = (off, h)
    return best
