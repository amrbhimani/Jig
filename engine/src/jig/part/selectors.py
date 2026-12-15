"""Geometry rules: pick faces and edges by what they are, never by index.

    Plate.top                         faces a feature made, facing +Z (also bottom, left, right,
                                      front, back, start, end, sides, walls, faces)
    faces(cylindrical, r=2.2)         every cylindrical face of radius 2.2
    faces(normal=+Z, max=Z)           flat faces facing +Z, keeping the highest
    edges(parallel=Z, of=Plate.sides) straight edges along Z that touch a side face of Plate
    edges(circle, d=hole_d)           full circles of diameter hole_d
    edges(within=Plate.top)           edges whose faces all belong to Plate.top

Filters: planar, cylindrical, conical (faces); line, circle, arc (edges); type=...; parallel=AXIS;
perpendicular=AXIS; normal=+AXIS (flat faces); r=, d= (radius, diameter; expressions allowed);
of=GROUP; within=GROUP; max=AXIS; min=AXIS. A list of rules in YAML is their union.
Directions: top +Z, bottom -Z, right +X, left -X, back +Y, front -Y.
"""

from __future__ import annotations

import re

from jig.core import JigError
from jig.part import expr as ex

DIR_GROUPS = {
    "top": (0, 0, 1), "bottom": (0, 0, -1), "right": (1, 0, 0), "left": (-1, 0, 0),
    "back": (0, 1, 0), "front": (0, -1, 0),
}
AXES = {"X": (1, 0, 0), "Y": (0, 1, 0), "Z": (0, 0, 1)}
_CALL_RE = re.compile(r"^\s*(faces|edges)\s*\((.*)\)\s*$", re.DOTALL)
TOL = 1e-6


def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _axis(text: str, signed: bool, where: str):
    t = text.strip().upper()
    sign = 1
    if t[:1] in "+-":
        sign = -1 if t[0] == "-" else 1
        t = t[1:]
    if t not in AXES or (not signed and text.strip()[:1] in "+-"):
        raise JigError("bad_selector", f"{where}: {text!r} is not an axis (use X, Y or Z{', with + or -' if signed else ''})")
    v = AXES[t]
    return (v[0] * sign, v[1] * sign, v[2] * sign)


# ---------- geometry probes ----------

def face_point(face):
    """A point strictly inside a face (centroid of its largest mesh triangle)."""
    verts, tris = face.tessellate(0.05, 0.2)
    best, area = None, -1.0
    for a, b, c in tris:
        pa, pb, pc = verts[a], verts[b], verts[c]
        ar = ((pb - pa).cross(pc - pa)).length
        if ar > area:
            area, best = ar, (pa + pb + pc) / 3
    if best is None:
        return face.center()
    return best


def face_normal(face, p=None):
    from build123d import Vector

    p = p if p is not None else face_point(face)
    n = face.normal_at(Vector(p))
    return (n.X, n.Y, n.Z)


def face_type(face) -> str:
    t = face.geom_type
    name = getattr(t, "name", str(t)).lower()
    return {"plane": "planar", "cylinder": "cylindrical", "cone": "conical", "sphere": "spherical",
            "torus": "toroidal"}.get(name, name)


def edge_type(edge) -> str:
    t = getattr(edge.geom_type, "name", str(edge.geom_type)).lower()
    if t == "circle":
        return "circle" if edge.is_closed else "arc"
    return t


def lies_on(face, tool_faces) -> bool:
    """True when `face` lies on the surface of one of `tool_faces` (the whole surface, not just the
    original patch, so a face merged with a flush neighbour still counts)."""
    from OCP.BRep import BRep_Tool
    from OCP.GeomAPI import GeomAPI_ProjectPointOnSurf
    from OCP.gp import gp_Pnt

    p = face_point(face)
    gp = gp_Pnt(p.X, p.Y, p.Z)
    ft = face_type(face)
    for t in tool_faces:
        if face_type(t) != ft:
            continue
        proj = GeomAPI_ProjectPointOnSurf(gp, BRep_Tool.Surface_s(t.wrapped))
        on_surface = proj.NbPoints() and proj.LowerDistance() < 1e-5
        if on_surface and (ft != "planar" or abs(abs(_dot(face_normal(face, p), face_normal(t))) - 1) < 1e-6):
            return True
    return False


# ---------- parsing ----------

def _split_args(text: str) -> list[str]:
    return [a.strip() for a in text.split(",") if a.strip()]


def resolve_group(ref: str, shape, groups: dict, where: str):
    """Faces of `shape` in a feature group like 'Plate.top'."""
    if "." not in ref:
        raise JigError("bad_selector", f"{where}: {ref!r} should look like Feature.group (e.g. Plate.top)")
    feat, grp = ref.rsplit(".", 1)
    feat, grp = feat.strip(), grp.strip()
    if feat not in groups:
        raise JigError("bad_selector", f"{where}: {feat!r} is not an earlier feature that made faces",
                       ref=ref, features=sorted(groups))
    fg = groups[feat]
    if grp in DIR_GROUPS:
        tool = fg.get("faces", [])
        want = DIR_GROUPS[grp]
        out = []
        for f in shape.faces():
            if face_type(f) != "planar":
                continue
            n = face_normal(f)
            if _dot(n, want) > 1 - 1e-6 and lies_on(f, tool):
                out.append(f)
        return out
    if grp not in fg:
        raise JigError("bad_selector", f"{where}: {feat!r} has no face group {grp!r}; it has "
                       f"{', '.join(sorted(set(fg) | set(DIR_GROUPS)))}", ref=ref)
    tool = fg[grp]
    return [f for f in shape.faces() if lies_on(f, tool)]


def select(rule: str | list[str], shape, groups: dict, env: dict, units: dict, where: str, want: str):
    """Faces or edges (`want`) of `shape` matching a rule or list of rules, in a stable order."""
    rules = rule if isinstance(rule, list) else [rule]
    picked = []
    for r in rules:
        for s in _select_one(r, shape, groups, env, units, where, want):
            if not any(s.is_same(q) for q in picked):
                picked.append(s)
    return sorted(picked, key=lambda s: tuple(round(c, 6) for c in s.center()))


def _select_one(rule: str, shape, groups, env, units, where, want):
    m = _CALL_RE.match(rule)
    if m is None:
        faces = resolve_group(rule, shape, groups, where)
        if want == "faces":
            return faces
        raise JigError("bad_selector", f"{where}: {rule!r} picks faces; for edges write edges(of={rule}) "
                       f"or edges(within={rule})", rule=rule)
    what, args = m.group(1), _split_args(m.group(2))
    if what != want:
        raise JigError("bad_selector", f"{where}: this field needs {want}(...), not {what}(...)", rule=rule)
    items = list(shape.faces() if what == "faces" else shape.edges())
    extreme = []
    for a in args:
        key, has_eq, value = a.partition("=")
        key = key.strip().lower()
        value = value.strip()
        if not has_eq or key == "type":
            t = value.lower() if has_eq else key
            items = _type_filter(items, t, what, where)
            continue
        if key in ("parallel", "perpendicular"):
            ax = _axis(value, False, where)
            items = [it for it in items if _dir_test(it, ax, key == "parallel", what)]
        elif key == "normal":
            ax = _axis(value, True, where)
            items = [it for it in items if what == "faces" and face_type(it) == "planar"
                     and _dot(face_normal(it), ax) > 1 - 1e-6]
        elif key in ("r", "d"):
            try:
                node = ex.parse(value)
                x = ex.evaluate(node, env, units, "length")
            except ValueError as err:
                raise JigError("bad_selector", f"{where}: {key}={value!r}: {err}") from None
            radius = x if key == "r" else x / 2
            items = [it for it in items if _radius(it) is not None and abs(_radius(it) - radius) < 1e-4]
        elif key in ("of", "within"):
            gf = resolve_group(value, shape, groups, where)
            if what == "faces":
                items = [it for it in items if any(it.is_same(g) for g in gf)]
            else:
                items = [it for it in items if _edge_in(it, gf, shape, key == "within")]
        elif key in ("max", "min"):
            extreme.append((key, _axis(value, False, where)))
        else:
            raise JigError("bad_selector", f"{where}: unknown filter {key!r} in {rule!r}")
    for key, ax in extreme:
        if not items:
            break
        vals = [_dot(tuple(it.center()), ax) for it in items]
        target = max(vals) if key == "max" else min(vals)
        items = [it for it, v in zip(items, vals) if abs(v - target) < 1e-6]
    return items


FACE_TYPES = ("planar", "cylindrical", "conical", "spherical", "toroidal")
EDGE_TYPES = ("line", "circle", "arc", "circular")


def _type_filter(items, t: str, what: str, where: str):
    if what == "faces":
        if t not in FACE_TYPES:
            raise JigError("bad_selector", f"{where}: unknown face type {t!r} ({', '.join(FACE_TYPES)})")
        return [it for it in items if face_type(it) == t]
    if t not in EDGE_TYPES:
        raise JigError("bad_selector", f"{where}: unknown edge type {t!r} ({', '.join(EDGE_TYPES)})")
    return [it for it in items if _etype_match(it, t)]


def _etype_match(edge, t: str) -> bool:
    et = edge_type(edge)
    if t == "circular":
        return et in ("circle", "arc")
    return et == t


def _dir_test(it, ax, parallel: bool, what: str) -> bool:
    if what == "edges":
        if edge_type(it) != "line":
            if edge_type(it) in ("circle", "arc"):
                n = _circle_axis(it)
                # a circle "parallel" to Z means it lies in a plane perpendicular to Z
                return abs(abs(_dot(n, ax)) - 1) < TOL if parallel else abs(_dot(n, ax)) < TOL
            return False
        d = it.tangent_at(0)
        d = (d.X, d.Y, d.Z)
        return abs(abs(_dot(d, ax)) - 1) < TOL if parallel else abs(_dot(d, ax)) < TOL
    ft = face_type(it)
    if ft == "planar":
        n = face_normal(it)
        return abs(abs(_dot(n, ax)) - 1) < TOL if parallel else abs(_dot(n, ax)) < TOL
    if ft in ("cylindrical", "conical"):
        a = _surface_axis(it)
        return abs(abs(_dot(a, ax)) - 1) < TOL if parallel else abs(_dot(a, ax)) < TOL
    return False


def _circle_axis(edge):
    from OCP.BRepAdaptor import BRepAdaptor_Curve

    c = BRepAdaptor_Curve(edge.wrapped).Circle()
    d = c.Axis().Direction()
    return (d.X(), d.Y(), d.Z())


def _surface_axis(face):
    from OCP.BRepAdaptor import BRepAdaptor_Surface

    s = BRepAdaptor_Surface(face.wrapped)
    t = face_type(face)
    ax = s.Cylinder().Axis() if t == "cylindrical" else s.Cone().Axis()
    d = ax.Direction()
    return (d.X(), d.Y(), d.Z())


def _radius(it):
    """Radius of a circular edge or a cylindrical face, else None."""
    from OCP.BRepAdaptor import BRepAdaptor_Curve, BRepAdaptor_Surface

    if hasattr(it, "tangent_at"):  # edge
        if edge_type(it) not in ("circle", "arc"):
            return None
        return BRepAdaptor_Curve(it.wrapped).Circle().Radius()
    if face_type(it) != "cylindrical":
        return None
    return BRepAdaptor_Surface(it.wrapped).Cylinder().Radius()


def _edge_in(edge, group_faces, shape, both: bool) -> bool:
    adj = [f for f in shape.faces() if any(edge.is_same(e) for e in f.edges())]
    hits = [any(f.is_same(g) for g in group_faces) for f in adj]
    return all(hits) and bool(hits) if both else any(hits)


def check_count(items: list, count: int, rule, feature: str, field: str) -> None:
    if not items:
        raise JigError("selector_no_match", f"feature {feature!r}: '{field}' rule {rule!r} matches nothing",
                       feature=feature, field=field, rule=rule, matched=0, expected=count)
    if len(items) != count:
        raise JigError(
            "selector_count",
            f"feature {feature!r}: '{field}' rule {rule!r} matches {len(items)}, but the file says count: {count}",
            feature=feature, field=field, rule=rule, matched=len(items), expected=count,
        )

