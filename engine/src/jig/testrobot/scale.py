"""Scale variant: the robot plus filler parts on a rack beside it, to reach about N occurrences of
about 150 unique parts for the performance targets (spec section 10).

Filler parts are vendor-style hardware with realistic detail (channels with full hole grids,
screws, standoffs, shafts), placed in rows on a "Spares Rack" assembly well clear of the robot
(x > 700 mm) and tagged "reference", so they never touch the robot or each other.
"""

from __future__ import annotations

from collections.abc import Iterator

from jig.snapshot import transforms as tf
from jig.testrobot.definition import OccurrenceDef, PartDef, RobotDef
from jig.testrobot.recipes import BoxR, CutR, CylinderR, PrismR, UnionR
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
