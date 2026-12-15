"""Sketches: entities in a 2D (u, v) frame, turned into outlines, regions and points.

Frames: a sketch on XY uses (u, v) = (X, Y) and its normal is +Z; on XZ, (X, Z) and +Y; on YZ,
(Y, Z) and +X. A sketch on a flat face uses the same pair for the axis the face is perpendicular to,
with absolute model coordinates, and its normal is the face's outward normal.

Rules (each matches what Fusion would make of the same sketch):
- every line and arc must be part of a closed outline;
- outlines may sit inside one another but may not touch or cross;
- an extrude takes the regions an even number of outlines deep (a plate with holes in it, and an
  island inside a hole), as Fusion profiles.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from jig.core import JigError
from jig.part.expr import Value

TOL = 1e-7

AXIS_VEC = {"X": (1.0, 0.0, 0.0), "Y": (0.0, 1.0, 0.0), "Z": (0.0, 0.0, 1.0)}
# (u axis, v axis, normal) for each base plane / face axis
PLANE_AXES = {
    "XY": ("X", "Y", "Z"),
    "XZ": ("X", "Z", "Y"),
    "YZ": ("Y", "Z", "X"),
}
AXIS_PLANE = {"Z": "XY", "Y": "XZ", "X": "YZ"}


@dataclass(frozen=True)
class Frame:
    origin: tuple[float, float, float]
    u: tuple[float, float, float]
    v: tuple[float, float, float]
    n: tuple[float, float, float]

    def to3d(self, uv: tuple[float, float]) -> tuple[float, float, float]:
        a, b = uv
        o, u, v = self.origin, self.u, self.v
        return (o[0] + a * u[0] + b * v[0], o[1] + a * u[1] + b * v[1], o[2] + a * u[2] + b * v[2])

    def to_dict(self) -> dict:
        return {"origin_mm": list(self.origin), "u": list(self.u), "v": list(self.v), "normal": list(self.n)}


def base_frame(plane: str, offset: float = 0.0) -> Frame:
    ua, va, na = PLANE_AXES[plane]
    n = AXIS_VEC[na]
    return Frame((n[0] * offset, n[1] * offset, n[2] * offset), AXIS_VEC[ua], AXIS_VEC[va], n)


def face_frame(normal: tuple[float, float, float], point: tuple[float, float, float], feature: str) -> Frame:
    axis = None
    for name, vec in AXIS_VEC.items():
        d = sum(a * b for a, b in zip(normal, vec))
        if abs(abs(d) - 1) < 1e-9:
            axis = name
            break
    if axis is None:
        raise JigError(
            "face_not_square",
            f"sketch {feature!r}: the face must face along X, Y or Z in version 0 (its normal is "
            f"{tuple(round(c, 4) for c in normal)})",
            feature=feature,
        )
    ua, va, _ = PLANE_AXES[AXIS_PLANE[axis]]
    a = AXIS_VEC[axis]
    k = sum(p * c for p, c in zip(point, a))
    return Frame((a[0] * k, a[1] * k, a[2] * k), AXIS_VEC[ua], AXIS_VEC[va], tuple(float(c) for c in normal))


# ---------- 2D curves with expressions ----------

VPt = tuple[Value, Value]  # a point whose coordinates carry their expressions


def _xy(p: VPt) -> tuple[float, float]:
    return (p[0].value, p[1].value)


@dataclass
class Curve:
    kind: str  # line | arc | circle
    a: VPt | None = None  # line start / arc start
    b: VPt | None = None  # line end / arc end
    c: VPt | None = None  # arc / circle centre
    r: Value | None = None  # circle radius (arcs: from the points)
    diameter: Value | None = None  # circle: dimension as a diameter
    entity: int = 0  # index of the entity it came from
    role: str = ""  # slot / rect / polygon part, for the Fusion writer

    def ends(self):
        if self.kind == "circle":
            return None
        return _xy(self.a), _xy(self.b)


@dataclass
class SketchGeom:
    name: str
    frame: Frame
    curves: list[Curve] = field(default_factory=list)
    points: list[VPt] = field(default_factory=list)
    entities: list[dict] = field(default_factory=list)  # resolved entities for the Fusion writer
    loops: list = field(default_factory=list)  # list[list[Curve]] in order
    depths: list[int] = field(default_factory=list)
    regions: list = field(default_factory=list)  # build123d Faces, even depth, 3D
    on_face: dict | None = None  # fingerprint of the face it sits on
    plane: str | None = None


def _close(p, q) -> bool:
    return abs(p[0] - q[0]) < 1e-6 and abs(p[1] - q[1]) < 1e-6


def build_sketch(name: str, frame: Frame, entities: list, val) -> SketchGeom:
    """Resolve parsed entities into curves and points. `val(expr, kind)` gives a Value."""
    sk = SketchGeom(name, frame)

    def P(pt) -> VPt:
        return (val(pt[0], "length"), val(pt[1], "length"))

    for i, ent in enumerate(entities):
        kind = next(iter(type(ent).model_fields))
        e = getattr(ent, kind)
        where = f"sketch {name!r}: {kind} {i + 1}"
        if kind == "point":
            p = P(e)
            sk.points.append(p)
            sk.entities.append({"kind": "point", "at": p})
        elif kind == "line":
            a, b = P(e.from_), P(e.to)
            if _close(_xy(a), _xy(b)):
                raise JigError("bad_entity", f"{where} has zero length", feature=name, entity=i + 1)
            sk.curves.append(Curve("line", a=a, b=b, entity=i))
            sk.entities.append({"kind": "line", "from": a, "to": b})
        elif kind == "arc":
            a, b, c = P(e.from_), P(e.to), P(e.center)
            ra = math.dist(_xy(a), _xy(c))
            rb = math.dist(_xy(b), _xy(c))
            if ra < 1e-6 or abs(ra - rb) > 1e-6:
                raise JigError(
                    "bad_entity",
                    f"{where}: 'from' and 'to' must be the same distance from 'center' "
                    f"({ra:.4f} mm and {rb:.4f} mm)",
                    feature=name, entity=i + 1, from_radius_mm=ra, to_radius_mm=rb,
                )
            if _close(_xy(a), _xy(b)):
                raise JigError("bad_entity", f"{where}: 'from' and 'to' are the same point; use a circle",
                               feature=name, entity=i + 1)
            sk.curves.append(Curve("arc", a=a, b=b, c=c, entity=i))
            sk.entities.append({"kind": "arc", "from": a, "to": b, "center": c})
        elif kind == "circle":
            c = P(e.center)
            if e.d is not None:
                dv = val(e.d, "length")
                r = dv.half()
            else:
                r = val(e.r, "length")
                dv = None
            if r.value <= 0:
                raise JigError("bad_entity", f"{where}: size must be above 0", feature=name, entity=i + 1)
            sk.curves.append(Curve("circle", c=c, r=r, diameter=dv, entity=i))
            sk.entities.append({"kind": "circle", "center": c, "r": r, "d": dv})
        elif kind == "rect":
            w, h = val(e.size[0], "length"), val(e.size[1], "length")
            if w.value <= 0 or h.value <= 0:
                raise JigError("bad_entity", f"{where}: size must be above 0 (got {w.value}, {h.value})",
                               feature=name, entity=i + 1)
            if e.center is not None:
                cx, cy = P(e.center)
                x0, y0 = cx - w.half(), cy - h.half()
            else:
                x0, y0 = P(e.corner)
            x1, y1 = x0 + w, y0 + h
            pts = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
            for k in range(4):
                sk.curves.append(Curve("line", a=pts[k], b=pts[(k + 1) % 4], entity=i, role="rect"))
            sk.entities.append({"kind": "rect", "corner": (x0, y0), "size": (w, h)})
        elif kind == "slot":
            a, b = P(e.from_), P(e.to)
            w = val(e.width, "length")
            r = w.half()
            L = math.dist(_xy(a), _xy(b))
            if L < 1e-6 or w.value <= 0:
                raise JigError("bad_entity", f"{where}: needs two different centres and a width above 0",
                               feature=name, entity=i + 1)
            dx, dy = (b[0].value - a[0].value) / L, (b[1].value - a[1].value) / L
            nx, ny = -dy, dx  # left normal
            # Corner points: centre +- r * normal. Only axis-aligned slots keep exact expressions.
            a_l, a_r, b_l, b_r = (_offset(a, r, 1, nx, ny), _offset(a, r, -1, nx, ny),
                                  _offset(b, r, 1, nx, ny), _offset(b, r, -1, nx, ny))
            sk.curves.append(Curve("line", a=a_r, b=b_r, entity=i, role="slot"))
            sk.curves.append(Curve("arc", a=b_r, b=b_l, c=b, entity=i, role="slot"))
            sk.curves.append(Curve("line", a=b_l, b=a_l, entity=i, role="slot"))
            sk.curves.append(Curve("arc", a=a_l, b=a_r, c=a, entity=i, role="slot"))
            sk.entities.append({"kind": "slot", "from": a, "to": b, "width": w})
        elif kind == "polygon":
            c = P(e.center)
            n = e.sides
            if e.across_flats is not None:
                size = val(e.across_flats, "length")
                k_r = 1.0 / (2 * math.cos(math.pi / n))  # corner radius per across-flats
            else:
                size = val(e.d, "length")
                k_r = 0.5
            if size.value <= 0:
                raise JigError("bad_entity", f"{where}: size must be above 0", feature=name, entity=i + 1)
            pts = []
            for k in range(n):
                t = math.radians(e.angle + 360.0 * k / n)
                cu, su = math.cos(t) * k_r, math.sin(t) * k_r
                pu = c[0] + size.scale(_clean(cu)) if abs(cu) > 1e-12 else c[0]
                pv = c[1] + size.scale(_clean(su)) if abs(su) > 1e-12 else c[1]
                pts.append((pu, pv))
            for k in range(n):
                sk.curves.append(Curve("line", a=pts[k], b=pts[(k + 1) % n], entity=i, role="polygon"))
            sk.entities.append({"kind": "polygon", "center": c, "sides": n, "size": size, "points": pts})
    _find_loops(sk)
    return sk


def _offset(p: VPt, r: Value, s: float, nx: float, ny: float) -> VPt:
    """p + s * r * (nx, ny), keeping exact expressions for axis-aligned offsets."""
    return (p[0] + r.scale(_clean(s * nx)) if abs(nx) > 1e-12 else p[0],
            p[1] + r.scale(_clean(s * ny)) if abs(ny) > 1e-12 else p[1])


def _clean(x: float) -> float:
    """Round a trig constant so 0.5 prints as 0.5, keeping full precision otherwise."""
    r = round(x, 12)
    return r if abs(r - x) < 1e-14 else x


# ---------- loops and regions ----------

def _find_loops(sk: SketchGeom) -> None:
    open_curves = [c for c in sk.curves if c.kind != "circle"]
    loops = [[c] for c in sk.curves if c.kind == "circle"]
    # vertex -> curves
    verts: list[tuple[float, float]] = []

    def vid(p):
        for k, q in enumerate(verts):
            if _close(p, q):
                return k
        verts.append(p)
        return len(verts) - 1

    ends = []
    adj: dict[int, list[int]] = {}
    for idx, c in enumerate(open_curves):
        p, q = c.ends()
        a, b = vid(p), vid(q)
        ends.append((a, b))
        adj.setdefault(a, []).append(idx)
        adj.setdefault(b, []).append(idx)
    for v, cs in adj.items():
        if len(cs) != 2:
            p = verts[v]
            what = "an open end" if len(cs) == 1 else f"{len(cs)} lines or arcs meeting"
            raise JigError(
                "sketch_not_closed",
                f"sketch {sk.name!r}: {what} at ({p[0]:.4f}, {p[1]:.4f}); every line and arc must be part of "
                "one closed outline",
                feature=sk.name, at_mm=[p[0], p[1]],
            )
    used = [False] * len(open_curves)
    for start in range(len(open_curves)):
        if used[start]:
            continue
        loop = []
        cur = start
        a, b = ends[cur]
        at = b
        while True:
            used[cur] = True
            loop.append(open_curves[cur])
            nxt = [k for k in adj[at] if k != cur]
            cur = nxt[0]
            if used[cur]:
                break
            a, b = ends[cur]
            at = b if a == at else a
        loops.append(loop)
    sk.loops = loops


def _edge3d(c: Curve, fr: Frame):
    from build123d import Edge, Plane

    if c.kind == "line":
        return Edge.make_line(fr.to3d(_xy(c.a)), fr.to3d(_xy(c.b)))
    if c.kind == "circle":
        pl = Plane(origin=fr.to3d(_xy(c.c)), x_dir=fr.u, z_dir=_cross(fr.u, fr.v))
        return Edge.make_circle(c.r.value, pl)
    # arc: counter-clockwise from a to b in (u, v)
    cx, cy = _xy(c.c)
    ax, ay = _xy(c.a)
    bx, by = _xy(c.b)
    r = math.dist((ax, ay), (cx, cy))
    t0 = math.atan2(ay - cy, ax - cx)
    t1 = math.atan2(by - cy, bx - cx)
    if t1 <= t0:
        t1 += 2 * math.pi
    tm = (t0 + t1) / 2
    m = (cx + r * math.cos(tm), cy + r * math.sin(tm))
    return Edge.make_three_point_arc(fr.to3d((ax, ay)), fr.to3d(m), fr.to3d((bx, by)))


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def make_regions(sk: SketchGeom) -> list:
    """Even-depth regions as 3D faces (outline minus the outlines directly inside it)."""
    from build123d import Face, Vertex, Wire

    if sk.regions or not sk.loops:
        return sk.regions
    fr = sk.frame
    wires = []
    for loop in sk.loops:
        edges = [_edge3d(c, fr) for c in loop]
        wires.append(Wire(edges))
    faces = [Face(w) for w in wires]
    n = len(wires)
    for i in range(n):
        for j in range(i + 1, n):
            if wires[i].distance_to(wires[j]) < 1e-6:
                raise JigError(
                    "outlines_touch",
                    f"sketch {sk.name!r}: outlines {i + 1} and {j + 1} touch or cross; outlines may sit inside "
                    "one another but not overlap (use separate sketches, or one combined outline)",
                    feature=sk.name, outlines=[i + 1, j + 1],
                )
    inside = [[False] * n for _ in range(n)]  # inside[i][j]: loop i lies inside loop j
    for i in range(n):
        p = wires[i].edges()[0].position_at(0)
        for j in range(n):
            if i != j and faces[j].area > faces[i].area:
                inside[i][j] = faces[j].distance_to(Vertex(p)) < 1e-9
    depth = [sum(inside[i]) for i in range(n)]
    sk.depths = depth
    regions = []
    for i in range(n):
        if depth[i] % 2:
            continue
        holes = [wires[j] for j in range(n) if inside[j][i] and depth[j] == depth[i] + 1]
        f = Face(wires[i], holes) if holes else faces[i]
        regions.append(f)
    sk.regions = regions
    return regions
