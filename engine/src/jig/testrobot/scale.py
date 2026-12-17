"""Scale variant: the robot plus filler parts on a rack beside it, to reach about N occurrences of
about 150 unique parts for the performance targets (spec section 10).

Filler parts are vendor-style hardware with realistic detail (channels with full hole grids,
screws, standoffs, shafts), placed in rows on a "Spares Rack" assembly well clear of the robot
(x > 700 mm) and tagged "reference", so they never touch the robot or each other.
"""

from __future__ import annotations

import math
from collections.abc import Iterator

import numpy as np

from jig.snapshot import transforms as tf
from jig.testrobot.definition import OccurrenceDef, PartDef, RobotDef
from jig.testrobot.recipes import BoxR, CutR, CylinderR, PrismR, SplineRevolveR, ThreadR, UnionR
from jig.testrobot.robot import (
    lowside_channel_part,
    rex_shaft_part,
    screw_part,
    standoff_part,
    u_channel_part,
)

RACK_X0 = 700.0
RACK_ROW_WIDTH = 2400.0
GAP = 10.0

STANDOFF_LENGTHS = [3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 14, 16, 18, 19, 20, 22, 24, 26, 27, 28, 30, 32, 34, 36, 38, 40, 42, 43, 44, 46, 48, 50, 52, 54, 56, 58, 60]


def _candidates() -> Iterator[PartDef]:
    """Filler parts in a fixed order, heavy channels first, then hardware."""
    for n in range(1, 18):
        yield u_channel_part(n)
    for n in range(1, 13):
        yield lowside_channel_part(n)
    for length in range(6, 42, 2):
        yield screw_part(length)
    for length in STANDOFF_LENGTHS:
        yield standoff_part(float(length))
    for length in range(32, 408, 8):
        yield rex_shaft_part(float(length))


def recipe_bounds(r) -> tuple[list[float], list[float]]:
    """Conservative axis-aligned bounds of a recipe in its part frame."""
    if isinstance(r, BoxR):
        return list(r.min_mm), list(r.max_mm)
    if isinstance(r, CylinderR):
        import numpy as np

        a = np.asarray(r.axis, dtype=float)
        a = a / np.linalg.norm(a)
        p0 = np.asarray(r.base_mm, dtype=float)
        p1 = p0 + a * r.length_mm
        ext = r.radius_mm * np.sqrt(np.clip(1 - a * a, 0, 1))
        return list(np.minimum(p0, p1) - ext), list(np.maximum(p0, p1) + ext)
    if isinstance(r, PrismR):
        us = [p[0] for p in r.points_mm]
        vs = [p[1] for p in r.points_mm]
        w0, w1 = min(r.from_mm, r.to_mm), max(r.from_mm, r.to_mm)
        if r.plane == "xy":
            return [min(us), min(vs), w0], [max(us), max(vs), w1]
        if r.plane == "yz":
            return [w0, min(us), min(vs)], [w1, max(us), max(vs)]
        return [min(us), w0, min(vs)], [max(us), w1, max(vs)]
    if isinstance(r, UnionR):
        bs = [recipe_bounds(i) for i in r.items]
        return [min(b[0][k] for b in bs) for k in range(3)], [max(b[1][k] for b in bs) for k in range(3)]
    if isinstance(r, CutR):
        return recipe_bounds(r.base)
    if isinstance(r, ThreadR):
        e = r.radius_mm + r.depth_mm + 0.5
        return [-e, -e, r.z0_mm - 0.5], [e, e, r.z0_mm + r.length_mm + 0.5]
    if isinstance(r, SplineRevolveR):
        e = max(p[0] for p in r.points_mm) + 1.0  # a spline may bulge past its points
        zs = [p[1] for p in r.points_mm]
        return [-e, -e, min(zs) - 1.0], [e, e, max(zs) + 1.0]
    raise TypeError(type(r).__name__)


def part_bounds(p: PartDef) -> tuple[list[float], list[float]]:
    bs = [recipe_bounds(b.solid) for b in p.bodies]
    return [min(b[0][k] for b in bs) for k in range(3)], [max(b[1][k] for b in bs) for k in range(3)]


def add_filler(robot: RobotDef, target_occurrences: int, target_unique: int = 150) -> tuple[RobotDef, dict]:
    """Return a copy of the robot with filler added, and counts of what was added."""
    parts = list(robot.parts)
    have = {p.id for p in parts}
    unique_now = sum(1 for p in parts if p.bodies)
    filler: list[PartDef] = []
    for cand in _candidates():
        if unique_now + len(filler) >= target_unique:
            break
        if cand.id in have:
            continue
        have.add(cand.id)
        filler.append(cand)
    rack = PartDef(id="spares-rack", name="Spares Rack")
    parts += [rack, *filler]
    occ = list(robot.occurrences)
    rack_id = "Spares Rack:1"
    occ.append(OccurrenceDef(id=rack_id, name=rack_id, part=rack.id, placement=tf.to_flat(tf.translation(0, 0, 0)), tags=["reference"]))
    n_needed = max(len(filler), target_occurrences - len(occ))
    counts = {p.id: 1 for p in filler}
    cheap = [p.id for p in filler if p.id.startswith(("screw-", "standoff-"))] or [p.id for p in filler]
    k = 0
    while sum(counts.values()) < n_needed and cheap:
        counts[cheap[k % len(cheap)]] += 1
        k += 1
    x, y, row_depth = RACK_X0, -1000.0, 0.0
    for p in filler:
        lo, hi = part_bounds(p)
        size = [hi[i] - lo[i] for i in range(3)]
        for n in range(1, counts[p.id] + 1):
            if x + size[0] > RACK_X0 + RACK_ROW_WIDTH:
                x = RACK_X0
                y += row_depth + GAP
                row_depth = 0.0
            m = tf.translation(x - lo[0], y - lo[1], -lo[2])
            name = f"{p.name}:{n}"
            occ.append(OccurrenceDef(id=f"{rack_id}+{name}", name=name, part=p.id, parent=rack_id, placement=tf.to_flat(m), tags=["reference"]))
            x += size[0] + GAP
            row_depth = max(row_depth, size[1])
    out = robot.model_copy(update={"parts": parts, "occurrences": occ})
    return out, {"unique": len(filler), "occurrences": sum(counts.values())}


# ---------------------------------------------------------------- dense variant
#
# The filler above sits apart on a rack, so the audit's pair stage has nothing to do with it. A
# real robot is the opposite: about 4 part pairs per occurrence whose boxes touch, fasteners in
# holes, and freeform faces (threads, tyres) whose exact distance is slow. The dense variant adds
# modules built that way, each a plate on two channels with screws and nuts, a standoff-mounted
# second plate, tapped blocks with threaded screws, and a shaft in bearings carrying a hub with a
# freeform tyre. Fasteners turn by a different angle in every module, as they do on a real robot,
# so no two modules are the same pairs over again. Nothing is tagged: the audit checks it all.

DENSE_X0 = 700.0
DENSE_PITCH = 300.0  # modules on a grid this far apart, well clear of one another (turned)


def _dense_parts() -> dict[str, PartDef]:
    from jig.testrobot.definition import BodyDef
    from jig.testrobot.recipes import SplineRevolveR, ThreadR, box, cut, cyl_y, cyl_z, prism, union
    from jig.testrobot.robot import (
        bearing_part,
        rex_shaft_part,
        screw_part,
        standoff_part,
        u_channel_part,
    )

    holes = [cyl_z(-1, 4, x, y, 2.1) for x in range(-88, 89, 8) for y in range(-40, 41, 8)]
    plate = PartDef(id="dense-plate", name="Dense Grid Plate (192 x 96mm, 253 Holes)",
                    bodies=[BodyDef(name="Body1", material="Aluminum 6061", solid=cut(box((-96, -48, 0), (96, 48, 3)), *holes))])
    hexagon = [(4.04 * math.cos(math.radians(30 + 60 * k)), 4.04 * math.sin(math.radians(30 + 60 * k))) for k in range(6)]
    nut = PartDef(id="dense-nut-m4", name="M4 Hex Nut", bodies=[BodyDef(name="Body1", material="Steel, Alloy", solid=cut(prism("xy", hexagon, 0, 3.2), cyl_z(-1, 5, 0, 0, 1.75)))])
    threaded = PartDef(id="dense-screw-m4x9-threaded", name="M4 x 9mm Socket Head Screw (modelled thread)",
                       bodies=[BodyDef(name="Body1", material="Steel, Alloy", solid=union(cyl_z(0, 4, 0, 0, 3.5), ThreadR(radius_mm=1.62, length_mm=9.0, pitch_mm=0.7, depth_mm=0.38, z0_mm=-9.0)))])
    block = PartDef(id="dense-tapped-block", name="Tapped Block (12 x 12 x 10mm, M4)",
                    bodies=[BodyDef(name="Body1", material="Aluminum 6061", solid=cut(box((-6, -6, 0), (6, 6, 10)), cyl_z(-1, 11, 0, 0, 1.75)))])
    hub = PartDef(id="dense-hub", name="Wheel Hub (48mm)",
                  bodies=[BodyDef(name="Body1", material="Aluminum 6061", solid=cut(cyl_z(-8, 8, 0, 0, 24.0), cyl_z(-9, 9, 0, 0, 4.0)))])
    tyre_pts = ((23.95, -8.0), (30.0, -9.0), (34.0, -6.5), (35.2, 0.0), (34.0, 6.5), (30.0, 9.0), (23.95, 8.0))
    tyre = PartDef(id="dense-tyre", name="Wheel Tyre (70mm, freeform)",
                   bodies=[BodyDef(name="Body1", material="Neoprene", solid=SplineRevolveR(points_mm=tyre_pts))])
    # a cover (top and end walls) and a tray (bottom and side walls, a hole for the axle): each one's
    # box holds everything in the module, as a robot's frame and covers hold its hardware
    cover = PartDef(id="dense-cover", name="Module Cover",
                    bodies=[BodyDef(name="Body1", material="Polycarbonate", solid=union(
                        box((-101.5, -54, 31), (101.5, 54, 32.5)), box((-101.5, -54, -60.5), (-100, 54, 31)), box((100, -54, -60.5), (101.5, 54, 31))))])
    axle_hole = [cyl_y(-55, -51, 0, -24, 6.0), cyl_y(51, 55, 0, -24, 6.0)]
    tray = PartDef(id="dense-tray", name="Module Tray",
                   bodies=[BodyDef(name="Body1", material="Aluminum 6061", solid=cut(union(
                       box((-101.5, -54, -62), (101.5, 54, -60.5)), box((-100, -54, -60.5), (100, -52.5, 31)), box((-100, 52.5, -60.5), (100, 54, 31))),
                       *axle_hole))])
    washer = PartDef(id="dense-washer-m4", name="M4 Washer (9mm)",
                     bodies=[BodyDef(name="Body1", material="Steel, Alloy", solid=cut(cyl_z(0, 0.8, 0, 0, 4.5), cyl_z(-1, 2, 0, 0, 2.15)))])
    spacer = PartDef(id="dense-spacer-8", name="Shaft Spacer (8mm)",
                     bodies=[BodyDef(name="Body1", material="Nylon", solid=cut(cyl_z(0, 8, 0, 0, 6.0), cyl_z(-1, 9, 0, 0, 4.0)))])
    out = {p.id: p for p in (plate, nut, threaded, block, hub, tyre, cover, tray, washer, spacer)}
    for p in (u_channel_part(5), screw_part(8), screw_part(10), standoff_part(20.0), bearing_part(), rex_shaft_part(132.0)):
        out[p.id] = p
    return out


def _dense_module(parts: dict[str, PartDef], k: int, origin: tuple[float, float, float], rng) -> list[tuple[str, str, np.ndarray]]:
    """(name, part id, placement) of one module's occurrences."""
    from jig.testrobot.robot import _grid_points

    # each module turned about z by its own angle, as angled mechanisms are: its parts' world boxes
    # grow and take in neighbours they do not touch, as on a real robot
    O = tf.compose(tf.translation(*origin), _rz(math.radians(20.0 + 9.0 * (k % 5))))
    out: list[tuple[str, str, np.ndarray]] = []

    def put(name, pid, m):
        out.append((name, pid, tf.compose(O, m)))

    def turn(x, y, z, flip=False):
        a = float(rng.uniform(0, 2 * math.pi))
        r = tf.compose(tf.translation(x, y, z), _rz(a))
        return tf.compose(r, _rx(math.pi)) if flip else r

    put("Module Cover:1", "dense-cover", np.eye(4))
    put("Module Tray:1", "dense-tray", np.eye(4))
    put("Dense Grid Plate:1", "dense-plate", np.eye(4))
    put("Dense Grid Plate:2", "dense-plate", tf.translation(0, 0, 23))
    ch = parts["u-channel-144"].id
    _, grid = _grid_points(144.0, 5)
    n_screw = 0
    for side, cy in enumerate((-24.0, 24.0), 1):
        put(f"Channel:{side}", ch, tf.compose(tf.translation(0, cy, 0), _rx(math.pi)))
        chosen: list[tuple[float, float]] = []
        for u, v in grid:
            x, y = u, cy - v
            if abs(x) > 64 or any(math.hypot(x - a, y - b) < 12 for a, b in chosen):
                continue
            chosen.append((x, y))
        for x, y in chosen[:8]:
            n_screw += 1
            # a washer under the head and another under the nut, as hardware is usually modelled
            put(f"M4 Washer:{2 * n_screw - 1}", "dense-washer-m4", turn(x, y, 3.0))
            put(f"M4 x 10mm Screw:{n_screw}", "screw-m4x10", turn(x, y, 3.8))
            put(f"M4 Washer:{2 * n_screw}", "dense-washer-m4", turn(x, y, -2.5, flip=True))
            put(f"M4 Hex Nut:{n_screw}", "dense-nut-m4", turn(x, y, -3.3, flip=True))
    for n, (x, y) in enumerate(((-88, -16), (-88, 16), (88, -16), (88, 16)), 1):
        put(f"Standoff:{n}", "standoff-m4-200", turn(x, y, 3.0))
        n_screw += 1
        put(f"M4 x 8mm Screw:{n_screw}", "screw-m4x8", turn(x, y, 26.0))
    for n, (x, y) in enumerate(((-82, -40), (-82, 40), (82, -40), (82, 40)), 1):
        put(f"Tapped Block:{n}", "dense-tapped-block", turn(x, y, 3.0))
        put(f"Threaded Screw:{n}", "dense-screw-m4x9-threaded", turn(x, y, 13.0))
    along_y = _ry_to(np.array([0.0, 1.0, 0.0]))
    put("Shaft:1", "rex-shaft-1320", tf.compose(tf.translation(0, -52, -24), along_y))
    put("Bearing:1", "bearing-1611-rex", tf.compose(tf.translation(0, 48, -24), along_y))
    put("Bearing:2", "bearing-1611-rex", tf.compose(tf.translation(0, -48, -24), _ry_to(np.array([0.0, -1.0, 0.0]))))
    for n in range(11):  # spacers filling the axle between the bearings
        put(f"Shaft Spacer:{n + 1}", "dense-spacer-8", tf.compose(tf.translation(0, -44 + 8 * n, -24), along_y))
    put("Wheel Hub:1", "dense-hub", tf.compose(tf.translation(0, 64, -24), along_y))
    put("Wheel Tyre:1", "dense-tyre", tf.compose(tf.translation(0, 64, -24), along_y))
    return out


def _rx(a: float) -> np.ndarray:
    c, s = math.cos(a), math.sin(a)
    m = np.eye(4)
    m[1:3, 1:3] = [[c, -s], [s, c]]
    return m


def _rz(a: float) -> np.ndarray:
    c, s = math.cos(a), math.sin(a)
    m = np.eye(4)
    m[:2, :2] = [[c, -s], [s, c]]
    return m


def _ry_to(z_to: np.ndarray) -> np.ndarray:
    """A rotation taking the part's +z to z_to (a unit vector along a robot axis)."""
    z = z_to / np.linalg.norm(z_to)
    x = np.array([1.0, 0.0, 0.0]) if abs(z[0]) < 0.9 else np.array([0.0, 0.0, 1.0])
    y = np.cross(z, x)
    m = np.eye(4)
    m[:3, 0], m[:3, 1], m[:3, 2] = x, y, z
    return m


def add_dense(robot: RobotDef, target_occurrences: int, seed: int = 1) -> tuple[RobotDef, dict]:
    """Return a copy of the robot with dense modules added beside it to reach about
    target_occurrences, and counts of what was added."""
    rng = np.random.default_rng(seed)
    parts = list(robot.parts)
    have = {p.id for p in parts}
    new = _dense_parts()
    rack = PartDef(id="dense-rack", name="Dense Modules")
    parts += [rack, *[p for p in new.values() if p.id not in have]]
    occ = list(robot.occurrences)
    rack_id = "Dense Modules:1"
    occ.append(OccurrenceDef(id=rack_id, name=rack_id, part=rack.id, placement=tf.to_flat(np.eye(4))))
    k = 0
    while len(occ) < target_occurrences:
        k += 1
        origin = (DENSE_X0 + DENSE_PITCH * ((k - 1) % 6), -700.0 + DENSE_PITCH * ((k - 1) // 6), 100.0)
        mod_id = f"{rack_id}+Module:{k}"
        mod = PartDef(id=f"dense-module-{k}", name="Module")
        parts.append(mod)
        occ.append(OccurrenceDef(id=mod_id, name=f"Module:{k}", part=mod.id, parent=rack_id, placement=tf.to_flat(np.eye(4))))
        for name, pid, m in _dense_module(new, k, origin, rng):
            occ.append(OccurrenceDef(id=f"{mod_id}+{name}", name=name, part=pid, parent=mod_id, placement=tf.to_flat(m)))
    out = robot.model_copy(update={"parts": parts, "occurrences": occ})
    return out, {"modules": k, "occurrences": len(occ) - len(robot.occurrences), "unique": len(new)}
