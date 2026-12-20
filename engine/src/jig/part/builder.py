"""Native build of a part file on build123d, one feature at a time, with a per-feature cache.

Each feature's result is cached under a key made from the previous feature's key, the feature's
own text, and the values of the parameters it mentions. Changing one fillet radius therefore
misses the cache at that fillet and at everything after it, and hits it for everything before.

Alongside the geometry, every feature records what the Fusion writer needs to make the same
feature in Fusion (expressions, and fingerprints of the faces and edges a rule picked), and the
volume, bounding box and face count after it, which the Fusion self-check compares against.
"""

from __future__ import annotations

import hashlib
import json
import math
import re
import time
from collections import OrderedDict
from dataclasses import dataclass, field
from typing import Any

from pydantic import BaseModel

from jig.core import JigError
from jig.part import expr as ex
from jig.part import selectors as sel
from jig.part.check import param_env
from jig.part.schema import Expr, PartFile, load_part
from jig.part.sketch import AXIS_VEC, SketchGeom, base_frame, build_sketch, face_frame, make_regions

# ---------- state ----------

@dataclass
class State:
    bodies: dict = field(default_factory=dict)  # name -> Solid (insertion ordered)
    sketches: dict = field(default_factory=dict)  # name -> SketchGeom
    planes: dict = field(default_factory=dict)  # name -> Frame
    groups: dict = field(default_factory=dict)  # feature -> {group: [tool faces]}
    tools: dict = field(default_factory=dict)  # feature -> [(op, body, shape)]

    def copy(self) -> State:
        return State(dict(self.bodies), dict(self.sketches), dict(self.planes), dict(self.groups),
                     dict(self.tools))


@dataclass
class FeatureResult:
    name: str
    kind: str
    key: str
    cached: bool
    time_s: float
    metrics: dict
    fusion: dict


@dataclass
class BuildResult:
    part: PartFile
    params: dict  # name -> value used
    state: State
    features: list[FeatureResult]
    time_s: float

    @property
    def bodies(self) -> dict:
        return self.state.bodies

    def shape(self):
        """All bodies as one shape (a Solid when there is one body)."""
        from build123d import Compound

        b = list(self.state.bodies.values())
        return b[0] if len(b) == 1 else Compound(b)

    @property
    def print_orientation(self) -> dict | None:
        """The part file's print orientation ({bed_normal, bed_x, reason}), or None."""
        po = self.part.print_orientation
        return None if po is None else po.model_dump(mode="json")

    def summary(self) -> dict:
        last = self.features[-1].metrics if self.features else {}
        return {
            "part": self.part.name,
            "bodies": list(self.state.bodies),
            **last,
            "features": len(self.features),
            "cached_features": sum(1 for f in self.features if f.cached),
            "print_orientation": self.print_orientation,
            "time_s": self.time_s,
        }


class Cache:
    """In-memory LRU of feature results. Keep one per process (the MCP server keeps it warm)."""

    def __init__(self, size: int = 512):
        self.size = size
        self.data: OrderedDict[str, tuple[State, dict, dict]] = OrderedDict()
        self.hits = 0
        self.misses = 0

    def get(self, key: str):
        v = self.data.get(key)
        if v is None:
            self.misses += 1
            return None
        self.hits += 1
        self.data.move_to_end(key)
        return v

    def put(self, key: str, value) -> None:
        self.data[key] = value
        self.data.move_to_end(key)
        while len(self.data) > self.size:
            self.data.popitem(last=False)


# ---------- helpers ----------

def _canon(obj: Any):
    if isinstance(obj, Expr):
        return {"expr": obj.text}
    if isinstance(obj, BaseModel):
        return {k: _canon(getattr(obj, k)) for k in type(obj).model_fields}
    if isinstance(obj, (list, tuple)):
        return [_canon(v) for v in obj]
    if isinstance(obj, dict):
        return {str(k): _canon(v) for k, v in obj.items()}
    return obj


_WORD = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")


def feature_key(prev: str, feature, env: dict) -> str:
    text = json.dumps(_canon(feature), sort_keys=True, default=str)
    used = {w: env[w] for w in sorted(set(_WORD.findall(text))) if w in env}
    h = hashlib.sha256()
    h.update(prev.encode())
    h.update(text.encode())
    h.update(json.dumps(used, sort_keys=True).encode())
    return h.hexdigest()[:24]


def vjson(v: ex.Value) -> dict:
    """A value for the Fusion plan: number, its expression, and the expression of its magnitude."""
    return {"v": v.value, "e": v.text, "abs": v.abs_text}


def _vec(p) -> list[float]:
    return [float(p.X), float(p.Y), float(p.Z)]


def edge_fp(e) -> dict:
    t = sel.edge_type(e)
    fp: dict[str, Any] = {"type": t, "length_mm": e.length}
    if t == "circle":
        from OCP.BRepAdaptor import BRepAdaptor_Curve

        c = BRepAdaptor_Curve(e.wrapped).Circle()
        loc, d = c.Location(), c.Axis().Direction()
        fp.update(center_mm=[loc.X(), loc.Y(), loc.Z()], r_mm=c.Radius(), axis=[d.X(), d.Y(), d.Z()])
    else:
        fp.update(ends_mm=[_vec(e.position_at(0)), _vec(e.position_at(1))], mid_mm=_vec(e.position_at(0.5)))
    return fp


def face_fp(f) -> dict:
    from build123d import CenterOf

    fp = {"type": sel.face_type(f), "area_mm2": f.area, "centroid_mm": _vec(f.center(CenterOf.MASS))}
    if fp["type"] == "planar":
        fp["normal"] = list(sel.face_normal(f))
    return fp


def metrics(bodies: dict) -> dict:
    from build123d import BoundBox

    if not bodies:
        return {"volume_mm3": 0.0, "bbox_mm": None, "faces": 0, "bodies": 0}
    vol = sum(b.volume for b in bodies.values())
    box = None
    for b in bodies.values():
        bb = b.bounding_box(optimal=True)
        box = bb if box is None else box.add(bb)
    assert isinstance(box, BoundBox)
    return {
        "volume_mm3": vol,
        "bbox_mm": [box.min.X, box.min.Y, box.min.Z, box.max.X, box.max.Y, box.max.Z],
        "faces": sum(len(b.faces()) for b in bodies.values()),
        "bodies": len(bodies),
    }


def _one_solid(shape, where: str, feature: str):
    solids = shape.solids()
    if not solids:
        raise JigError("empty_result", f"{where} leaves nothing of the body", feature=feature)
    if len(solids) > 1:
        vols = sorted((round(s.volume, 3) for s in solids), reverse=True)
        raise JigError("split_body", f"{where} leaves {len(solids)} separate pieces (volumes {vols} mm3); "
                       "pieces that do not touch must be separate bodies", feature=feature, pieces=len(solids))
    return solids[0]


def boolean(op: str, a, b, where: str, feature: str):
    if op == "join":
        r = a.fuse(b)
    elif op == "cut":
        r = a.cut(b)
    elif op == "intersect":
        r = a.intersect(b)
    else:
        raise ValueError(op)
    return _one_solid(r.clean(), where, feature)


def _union(shapes):
    if len(shapes) == 1:
        return shapes[0]
    return shapes[0].fuse(*shapes[1:]).clean()


# ---------- the builder ----------

class Builder:
    def __init__(self, part: PartFile, overrides: dict | None = None, cache: Cache | None = None):
        self.part = part
        self.env, self.units = param_env(part, overrides)
        self.cache = cache

    # values
    def val(self, e: Expr, kind: str = "length") -> ex.Value:
        try:
            return ex.Value(ex.evaluate(e.node, self.env, self.units, kind), e.node)
        except ValueError as err:
            raise JigError("bad_value", f"{e.raw!r}: {err}") from None

    def num(self, e: Expr | None, kind: str = "length", default: float | None = None) -> float:
        if e is None:
            if default is None:
                raise ValueError("missing value")
            return default
        return self.val(e, kind).value

    def count(self, e: Expr, fname: str, field_: str) -> int:
        v = self.num(e, "number")
        n = round(v)
        if abs(v - n) > 1e-9 or n < 1:
            raise JigError("bad_count", f"feature {fname!r}: '{field_}' must be a whole number of at least 1 "
                           f"(got {v})", feature=fname, field=field_, value=v)
        return n

    def build(self) -> BuildResult:
        t0 = time.perf_counter()
        state = State()
        key = "jig-part-0"
        results = []
        for f in self.part.features:
            key = feature_key(key, f, self.env)
            t1 = time.perf_counter()
            hit = self.cache.get(key) if self.cache else None
            if hit is not None:
                state, fusion, m = hit
                cached = True
            else:
                state = state.copy()
                fusion = getattr(self, "_" + f.kind)(f, state)
                fusion = {"kind": f.kind, "name": f.name, **fusion}
                m = metrics(state.bodies)
                if self.cache:
                    self.cache.put(key, (state, fusion, m))
                cached = False
            results.append(FeatureResult(f.name, f.kind, key, cached, time.perf_counter() - t1, m, fusion))
        return BuildResult(self.part, dict(self.env), state, results, time.perf_counter() - t0)

    # ----- body helpers -----
    def _target(self, f, state: State, name: str | None) -> str:
        if name is not None:
            if name not in state.bodies:
                raise JigError("unknown_body", f"feature {f.name!r}: no body called {name!r}; bodies: "
                               f"{', '.join(state.bodies) or 'none yet'}", feature=f.name, body=name)
            return name
        if len(state.bodies) == 1:
            return next(iter(state.bodies))
        if not state.bodies:
            raise JigError("no_body", f"feature {f.name!r} needs a body to work on, and there is none yet",
                           feature=f.name)
        raise JigError("which_body", f"feature {f.name!r}: there are several bodies ({', '.join(state.bodies)}); "
                       "say which with 'body:'", feature=f.name, bodies=list(state.bodies))

    def _apply(self, f, state: State, op: str, tool, body: str | None) -> str | None:
        """Apply a tool shape with an operation. Returns the body name changed or created."""
        if op == "new":
            if f.name in state.bodies:
                raise JigError("duplicate_body", f"feature {f.name!r}: a body with this name exists",
                               feature=f.name)
            state.bodies[f.name] = _one_solid(tool, f"feature {f.name!r}", f.name)
            return f.name
        target = self._target(f, state, body)
        state.bodies[target] = boolean(op, state.bodies[target], tool, f"feature {f.name!r} ({op})", f.name)
        return target

    def _default_op(self, f, state) -> str:
        return f.op or ("join" if state.bodies else "new")

    def _sketch_of(self, f, state, name) -> SketchGeom:
        sk = state.sketches[name]
        return sk

    def _faces_on(self, rule, state: State, f, field_: str):
        """Faces matching a face rule across all bodies, with the body each is on."""
        out = []
        for bname, body in state.bodies.items():
            for face in sel.select(rule, body, state.groups, self.env, self.units, f"feature {f.name!r}", "faces"):
                out.append((bname, face))
        return out

    # ----- features -----
    def _plane(self, f, state: State) -> dict:
        off = self.val(f.offset)
        state.planes[f.name] = base_frame(f.base, off.value)
        return {"base": f.base, "offset": vjson(off)}

    def _sketch(self, f, state: State) -> dict:
        face_info = None
        if f.on is not None:
            hits = self._faces_on(f.on, state, f, "on")
            if len(hits) != 1:
                raise JigError("selector_count" if hits else "selector_no_match",
                               f"sketch {f.name!r}: 'on' rule {f.on!r} must match exactly one flat face; it matches "
                               f"{len(hits)}", feature=f.name, field="on", matched=len(hits), expected=1)
            bname, face = hits[0]
            if sel.face_type(face) != "planar":
                raise JigError("face_not_flat", f"sketch {f.name!r}: the face {f.on!r} is not flat", feature=f.name)
            p = sel.face_point(face)
            frame = face_frame(sel.face_normal(face, p), (p.X, p.Y, p.Z), f.name)
            face_info = {"body": bname, **face_fp(face)}
            plane = None
        elif f.plane in ("XY", "XZ", "YZ"):
            frame = base_frame(f.plane)
            plane = f.plane
        else:
            frame = state.planes[f.plane]
            plane = f.plane
        sk = build_sketch(f.name, frame, f._parsed, self.val)
        sk.on_face = face_info
        sk.plane = plane
        make_regions(sk)
        state.sketches[f.name] = sk
        return {
            "plane": plane,
            "face": face_info,
            "frame": frame.to_dict(),
            "entities": [_entity_json(e) for e in sk.entities],
        }

    def _regions(self, f, sk: SketchGeom):
        regions = make_regions(sk)
        if not regions:
            raise JigError("no_profile", f"feature {f.name!r}: sketch {sk.name!r} has no closed outline to use",
                           feature=f.name, sketch=sk.name)
        return regions

    def _extrude_tool(self, regions, frame, dist: float, direction: str):
        from build123d import Vector, extrude

        n = Vector(*frame.n)
        if direction == "reverse":
            n = -n
        if direction == "symmetric":
            # one prism from -dist/2 to +dist/2: extrude(both=True) fuses two halves, and the seam
            # at the sketch plane survives clean() on curved faces (a cut's cylinder came out as
            # two faces where Fusion has one)
            parts = [extrude(r.translate(n * (-dist / 2)), dist, dir=n) for r in regions]
        else:
            parts = [extrude(r, dist, dir=n) for r in regions]
        return _union([p.solids()[0] if len(p.solids()) == 1 else p for p in parts])

    def _extrude_groups(self, tool, frame, dist: float, direction: str) -> dict:
        n = frame.n
        o = frame.origin
        h0 = sum(a * b for a, b in zip(o, n))
        groups: dict[str, list] = {"start": [], "end": [], "sides": [], "faces": list(tool.faces())}
        sign = -1 if direction == "reverse" else 1
        for face in tool.faces():
            if sel.face_type(face) == "planar" and abs(abs(sum(a * b for a, b in zip(sel.face_normal(face), n))) - 1) < 1e-6:
                h = sum(a * b for a, b in zip(sel.face_point(face), n)) - h0
                if direction == "symmetric":
                    groups["start" if h < 0 else "end"].append(face)
                elif abs(h) < 1e-6:
                    groups["start"].append(face)
                elif abs(h - sign * dist) < 1e-6:
                    groups["end"].append(face)
                else:
                    groups["sides"].append(face)
            else:
                groups["sides"].append(face)
        return groups

    def _extrude(self, f, state: State, op: str | None = None, through_all: bool = False) -> dict:
        sk = self._sketch_of(f, state, f.sketch)
        regions = self._regions(f, sk)
        op = op or self._default_op(f, state)
        direction = f.direction
        if through_all:
            dist = self._through_length(state, sk)
            dv = None
        else:
            dv = self.val(f.distance)
            dist = dv.value
            if dist <= 0:
                raise JigError("bad_value", f"feature {f.name!r}: 'distance' must be above 0 (got {dist}); use "
                               "direction: reverse to go the other way", feature=f.name, field="distance")
        tool = self._extrude_tool(regions, sk.frame, dist, direction)
        body = self._apply(f, state, op, tool, f.body)
        state.groups[f.name] = self._extrude_groups(tool, sk.frame, dist, direction)
        if op != "new":
            state.tools[f.name] = [(op, body, tool)]
        else:
            state.tools[f.name] = [("new", body, tool)]
        n = sk.frame.n
        dvec = [-c for c in n] if direction == "reverse" else list(n)
        return {
            "sketch": sk.name,
            "regions": [face_fp(r) for r in regions],
            "distance": vjson(dv) if dv is not None else None,
            "through_all": through_all,
            "direction": direction,
            "dir_vec": dvec,
            "op": op,
            "body": body,
        }

    def _through_length(self, state: State, sk: SketchGeom) -> float:
        m = metrics(state.bodies)
        if m["bbox_mm"] is None:
            raise JigError("no_body", f"sketch {sk.name!r}: through-all needs a body to cut", feature=sk.name)
        b = m["bbox_mm"]
        diag = math.dist(b[:3], b[3:])
        c = [(b[i] + b[i + 3]) / 2 for i in range(3)]
        return 2 * (diag + math.dist(c, sk.frame.origin)) + 10

    def _cut(self, f, state: State) -> dict:
        sk = state.sketches[f.sketch]
        direction = f.direction or ("reverse" if sk.on_face is not None else "normal")
        g = replace_feature(f, direction=direction)
        return self._extrude(g, state, op="cut", through_all=f.through_all)

    def _revolve(self, f, state: State) -> dict:
        from build123d import Axis, revolve

        sk = state.sketches[f.sketch]
        regions = self._regions(f, sk)
        av = self.val(f.angle, "angle") if f.angle is not None else ex.const(360)
        ang = av.value
        if not 0 < ang <= 360:
            raise JigError("bad_value", f"feature {f.name!r}: 'angle' must be above 0 and at most 360",
                           feature=f.name, field="angle")
        axis = {"X": Axis.X, "Y": Axis.Y, "Z": Axis.Z}[f.axis]
        parts = [revolve(r, axis, ang) for r in regions]
        tool = _union([p.solids()[0] for p in parts])
        op = self._default_op(f, state)
        body = self._apply(f, state, op, tool, f.body)
        state.groups[f.name] = {"faces": list(tool.faces())}
        state.tools[f.name] = [(op, body, tool)]
        return {"sketch": sk.name, "regions": [face_fp(r) for r in regions], "axis": f.axis,
                "angle": vjson(av), "op": op, "body": body}

    def _loft(self, f, state: State) -> dict:
        from build123d import Solid

        wires = []
        for s in f.sketches:
            regs = self._regions(f, state.sketches[s])
            if len(regs) != 1 or regs[0].inner_wires():
                raise JigError("bad_loft", f"feature {f.name!r}: each lofted sketch needs one outline with no holes",
                               feature=f.name, sketch=s)
            wires.append(regs[0].outer_wire())
        tool = Solid.loft(wires)
        op = self._default_op(f, state)
        body = self._apply(f, state, op, tool, f.body)
        state.groups[f.name] = {"faces": list(tool.faces())}
        state.tools[f.name] = [(op, body, tool)]
        return {"sketches": f.sketches, "op": op, "body": body, "fusion_supported": False}

    def _hole(self, f, state: State) -> dict:
        from build123d import Plane, Solid, Vector

        sk = state.sketches[f.sketch]
        if sk.on_face is None:
            raise JigError("hole_needs_face", f"hole {f.name!r}: sketch {sk.name!r} must sit on a face "
                           "(sketch 'on: Plate.top'), so the hole knows which way is into the part", feature=f.name)
        if not sk.points:
            raise JigError("no_points", f"hole {f.name!r}: sketch {sk.name!r} has no points; add '- point: [x, y]' "
                           "for each hole centre", feature=f.name)
        if sk.curves:
            raise JigError("hole_sketch_curves", f"hole {f.name!r}: sketch {sk.name!r} should hold only points",
                           feature=f.name)
        d = self.val(f.d)
        r = d.value / 2
        into = -Vector(*sk.frame.n)
        target = self._target(f, state, f.body if f.body else sk.on_face["body"])
        if f.through_all:
            depth = self._through_length(state, sk)
            depth_v = None
        else:
            depth_v = self.val(f.depth)
            depth = depth_v.value
        if r <= 0 or depth <= 0:
            raise JigError("bad_value", f"hole {f.name!r}: diameter and depth must be above 0", feature=f.name)
        tools = []
        extra: dict[str, Any] = {}
        for p in sk.points:
            o = Vector(*sk.frame.to3d((p[0].value, p[1].value)))
            pl = Plane(origin=o, z_dir=into)
            parts = [Solid.make_cylinder(r, depth, pl)]
            if f.counterbore is not None:
                cd, cdepth = self.val(f.counterbore.d), self.val(f.counterbore.depth)
                if cd.value <= d.value or cdepth.value <= 0:
                    raise JigError("bad_value", f"hole {f.name!r}: counterbore must be wider than the hole and "
                                   "deeper than 0", feature=f.name)
                parts.append(Solid.make_cylinder(cd.value / 2, cdepth.value, pl))
                extra["counterbore"] = {"d": vjson(cd), "depth": vjson(cdepth)}
            if f.countersink is not None:
                cs = self.val(f.countersink.d)
                ang = self.val(f.countersink.angle, "angle") if f.countersink.angle is not None else ex.const(90)
                h = (cs.value / 2 - r) / math.tan(math.radians(ang.value) / 2)
                if cs.value <= d.value or not 0 < ang.value < 180:
                    raise JigError("bad_value", f"hole {f.name!r}: countersink must be wider than the hole, angle "
                                   "between 0 and 180", feature=f.name)
                parts.append(Solid.make_cone(cs.value / 2, r, h, pl))
                extra["countersink"] = {"d": vjson(cs), "angle": vjson(ang)}
            tools.append(_union(parts))
        tool = _union(tools)
        state.bodies[target] = boolean("cut", state.bodies[target], tool, f"hole {f.name!r}", f.name)
        faces = list(tool.faces())
        state.groups[f.name] = {"faces": faces,
                                "walls": [x for x in faces if sel.face_type(x) in ("cylindrical", "conical")]}
        state.tools[f.name] = [("cut", target, tool)]
        return {"sketch": sk.name, "d": vjson(d), "depth": vjson(depth_v) if depth_v else None,
                "through_all": f.through_all, "body": target, "points": len(sk.points), **extra}

    def _edge_feature(self, f, state: State, kind: str) -> dict:
        target = self._target(f, state, f.body)
        body = state.bodies[target]
        edges = sel.select(f.edges, body, state.groups, self.env, self.units, f"feature {f.name!r}", "edges")
        sel.check_count(edges, f.count, f.edges, f.name, "edges")
        fps = [edge_fp(e) for e in edges]
        size = self.val(f.radius if kind == "fillet" else f.distance)
        if size.value <= 0:
            raise JigError("bad_value", f"feature {f.name!r}: size must be above 0", feature=f.name)
        try:
            new = body.fillet(size.value, edges) if kind == "fillet" else body.chamfer(size.value, None, edges)
        except Exception as err:  # noqa: BLE001 - the kernel's own failure, reported plainly
            raise JigError("kernel_failed", f"{kind} {f.name!r} of {size.value} mm failed on {len(edges)} edges "
                           f"({type(err).__name__}); try a smaller size or fewer edges", feature=f.name) from None
        new = _one_solid(new, f"{kind} {f.name!r}", f.name)
        old_faces = sel.Surfaces(body.faces())
        state.bodies[target] = new
        state.groups[f.name] = {"faces": [x for x in new.faces() if not sel.lies_on(x, old_faces)]}
        key = "radius" if kind == "fillet" else "distance"
        return {"edges": fps, key: vjson(size), "body": target}

    def _fillet(self, f, state):
        return self._edge_feature(f, state, "fillet")

    def _chamfer(self, f, state):
        return self._edge_feature(f, state, "chamfer")

    def _shell(self, f, state: State) -> dict:
        from build123d import Kind, offset

        target = self._target(f, state, f.body)
        body = state.bodies[target]
        faces = sel.select(f.faces, body, state.groups, self.env, self.units, f"feature {f.name!r}", "faces")
        sel.check_count(faces, f.count, f.faces, f.name, "faces")
        t = self.val(f.thickness)
        fps = [face_fp(x) for x in faces]
        try:
            new = offset(body, amount=-t.value, openings=faces, kind=Kind.INTERSECTION)
        except Exception as err:  # noqa: BLE001
            raise JigError("kernel_failed", f"shell {f.name!r} of {t.value} mm failed ({type(err).__name__}); "
                           "try a thinner wall", feature=f.name) from None
        new = _one_solid(new, f"shell {f.name!r}", f.name)
        old = sel.Surfaces(body.faces())
        state.bodies[target] = new
        state.groups[f.name] = {"faces": [x for x in new.faces() if not sel.lies_on(x, old)]}
        return {"faces": fps, "thickness": vjson(t), "body": target}

    # ----- patterns, mirror, combine -----
    def _copies(self, f, state: State, transforms: list, describe: dict) -> dict:
        """Apply transformed copies of features (re-applying their tools) or bodies."""
        if f.features:
            tools = []
            for name in f.features:
                if name not in state.tools:
                    raise JigError("not_patternable", f"feature {f.name!r}: {name!r} has no shape to copy",
                                   feature=f.name, ref=name)
                tools.extend(state.tools[name])
            new_tools = []
            faces = []
            for tr in transforms:
                for op, body, tool in tools:
                    moved = tr(tool)
                    if op == "new":
                        op_eff = "join"
                    else:
                        op_eff = op
                    if body not in state.bodies:
                        raise JigError("unknown_body", f"feature {f.name!r}: body {body!r} no longer exists",
                                       feature=f.name)
                    state.bodies[body] = boolean(op_eff, state.bodies[body], moved, f"feature {f.name!r}", f.name)
                    new_tools.append((op_eff, body, moved))
                    faces.extend(moved.faces())
            state.tools[f.name] = new_tools
            state.groups[f.name] = {"faces": faces}
            return {"features": f.features, **describe}
        from build123d import CenterOf

        made = []
        for bname in f.bodies:
            if bname not in state.bodies:
                raise JigError("unknown_body", f"feature {f.name!r}: no body called {bname!r}; bodies: "
                               f"{', '.join(state.bodies)}", feature=f.name, body=bname)
        src = {b: state.bodies[b] for b in f.bodies}
        k = 1
        for tr in transforms:
            for bname, shape in src.items():
                moved = tr(shape)
                if getattr(f, "join", False):
                    state.bodies[bname] = boolean("join", state.bodies[bname], moved, f"mirror {f.name!r}", f.name)
                else:
                    nm = f"{f.name} {k}" if len(transforms) * len(src) > 1 else f.name
                    state.bodies[nm] = _one_solid(moved, f"feature {f.name!r}", f.name)
                    made.append(nm)
                    k += 1
        fps = [{"name": nm, "volume_mm3": state.bodies[nm].volume,
                "centroid_mm": list(state.bodies[nm].center(CenterOf.MASS))} for nm in made]
        return {"bodies": f.bodies, "new_bodies": made, "new_body_fps": fps, **describe}

    def _pattern(self, f, state: State) -> dict:
        from build123d import Location

        n1 = self.count(f.count, f.name, "count")
        s1 = self.val(f.spacing)
        d1 = _signed(f.direction)
        n2, s2, d2 = 1, None, (0, 0, 0)
        if f.direction2 is not None:
            n2 = self.count(f.count2, f.name, "count2")
            s2 = self.val(f.spacing2)
            d2 = _signed(f.direction2)
        trs = []
        for i in range(n1):
            for j in range(n2):
                if i == 0 and j == 0:
                    continue
                off = [i * s1.value * d1[k] + j * (s2.value if s2 else 0) * d2[k] for k in range(3)]
                trs.append(lambda s, off=off: s.moved(Location(tuple(off))))
        desc = {"direction": f.direction, "count": vjson(self.val(f.count, "number")), "spacing": vjson(s1)}
        if f.direction2 is not None:
            desc.update(direction2=f.direction2, count2=vjson(self.val(f.count2, "number")), spacing2=vjson(s2))
        return self._copies(f, state, trs, desc)

    def _circular_pattern(self, f, state: State) -> dict:
        from build123d import Axis

        n = self.count(f.count, f.name, "count")
        av = self.val(f.angle, "angle") if f.angle is not None else ex.const(360)
        total = av.value
        if not 0 < total <= 360:
            raise JigError("bad_value", f"feature {f.name!r}: 'angle' must be above 0 and at most 360", feature=f.name)
        step = total / n if abs(total - 360) < 1e-9 else (total / (n - 1) if n > 1 else 0)
        axis = {"X": Axis.X, "Y": Axis.Y, "Z": Axis.Z}[f.axis]
        trs = [lambda s, a=k * step: s.rotate(axis, a) for k in range(1, n)]
        desc = {"axis": f.axis, "count": vjson(self.val(f.count, "number")), "angle": vjson(av)}
        return self._copies(f, state, trs, desc)

    def _mirror(self, f, state: State) -> dict:
        from build123d import Plane

        pl = {"XY": Plane.XY, "XZ": Plane.XZ, "YZ": Plane.YZ}[f.plane]
        return self._copies(f, state, [lambda s: s.mirror(pl)], {"plane": f.plane, "join": f.join})

    def _combine(self, f, state: State) -> dict:
        for b in [f.target, *f.tools]:
            if b not in state.bodies:
                raise JigError("unknown_body", f"combine {f.name!r}: no body called {b!r}; bodies: "
                               f"{', '.join(state.bodies)}", feature=f.name, body=b)
        if f.target in f.tools:
            raise JigError("bad_field", f"combine {f.name!r}: the target cannot also be a tool", feature=f.name)
        res = state.bodies[f.target]
        for t in f.tools:
            res = boolean(f.op, res, state.bodies[t], f"combine {f.name!r}", f.name)
        state.bodies[f.target] = res
        if not f.keep_tools:
            for t in f.tools:
                del state.bodies[t]
        return {"target": f.target, "tools": f.tools, "op": f.op, "keep_tools": f.keep_tools}


def _signed(axis: str):
    s = -1 if axis.startswith("-") else 1
    v = AXIS_VEC[axis.lstrip("+-")]
    return tuple(s * c for c in v)


def replace_feature(f, **changes):
    return f.model_copy(update=changes)


def _entity_json(e: dict) -> dict:
    def conv(x):
        if isinstance(x, ex.Value):
            return vjson(x)
        if isinstance(x, tuple):
            return [conv(v) for v in x]
        if isinstance(x, list):
            return [conv(v) for v in x]
        return x

    return {k: conv(v) for k, v in e.items()}


def build(source, overrides: dict | None = None, cache: Cache | None = None) -> BuildResult:
    """Load (if needed) and build a part. `overrides` maps parameter names to values or expressions."""
    part = source if isinstance(source, PartFile) else load_part(source)
    return Builder(part, overrides, cache).build()


__all__ = ["BuildResult", "Builder", "Cache", "FeatureResult", "State", "build", "metrics"]
