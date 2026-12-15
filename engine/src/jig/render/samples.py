"""Sample geometry for tests, benchmarks and demos (synthetic, nothing from a real robot).

- `bracket()`: an L bracket with holes and fillets.
- `assembly()`: eight named, coloured parts on a base plate.
- `robot_stress()`: about 1,000 placed instances of 150 unique simple shapes, as coarse meshes.
"""

from __future__ import annotations

import numpy as np

BRACKET_HOLE_DIAMETER_MM = 4.4


def bracket():
    """L bracket: 40 x 30 x 5 base with two 4.4 mm holes, a 30 mm tall wall with an 8 mm hole,
    a 3 mm fillet in the inside corner and 4 mm rounded outer corners. Base bottom at z = 0."""
    import build123d as bd

    base = bd.Box(40, 30, 5, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN))
    wall = bd.Pos(0, 12.5, 0) * bd.Box(40, 5, 30, align=(bd.Align.CENTER, bd.Align.CENTER,
                                                         bd.Align.MIN))
    part = base + wall
    inner = [e for e in part.edges().filter_by(bd.Axis.X)
             if abs(e.center().Y - 10) < 1e-6 and abs(e.center().Z - 5) < 1e-6]
    part = bd.fillet(inner, 3)
    corners = [e for e in part.edges().filter_by(bd.Axis.Z) if e.center().Y < -14]
    part = bd.fillet(corners, 4)
    r = BRACKET_HOLE_DIAMETER_MM / 2
    for x in (-12, 12):
        part -= bd.Pos(x, -4, 0) * bd.Cylinder(r, 5, align=(bd.Align.CENTER, bd.Align.CENTER,
                                                             bd.Align.MIN))
    part -= bd.Pos(0, 12.5, 20) * bd.Rot(90, 0, 0) * bd.Cylinder(4, 5)
    return part


PULLEY_MOTOR_GAP = ((4.0, 18.0, 34.0), (4.0, 22.0, 34.0))  # rim to motor face, 4 mm


def assembly() -> list[dict]:
    """Eight named parts with colours, placed in one frame (mm). The pulley rim is 4 mm from
    the motor (`PULLEY_MOTOR_GAP`)."""
    import build123d as bd

    C, MIN = bd.Align.CENTER, bd.Align.MIN
    plate = bd.Box(160, 100, 4, align=(C, C, MIN))
    for x in range(-64, 65, 32):
        for y in (-40, 40):
            plate -= bd.Pos(x, y, 0) * bd.Cylinder(2.2, 4, align=(C, C, MIN))
    parts = [("Base plate", plate, "#9aa3ad")]
    for i, x in enumerate((-50, 50)):
        block = bd.Pos(x, 0, 4) * bd.Box(16, 30, 40, align=(C, C, MIN))
        block -= bd.Pos(x, 0, 30) * bd.Rot(0, 90, 0) * bd.Cylinder(4, 16)
        parts.append((f"Bearing block {'LR'[i]}", block, "#4a6fa5"))
    shaft = bd.Pos(0, 0, 34) * bd.Rot(0, 90, 0) * bd.Cylinder(4, 130)
    parts.append(("Shaft", shaft, "#c0c0c0"))
    gear = bd.Pos(0, 0, 34) * bd.Rot(0, 90, 0) * bd.Cylinder(18, 8)
    gear -= bd.Pos(0, 0, 34) * bd.Rot(0, 90, 0) * bd.Cylinder(4, 8)
    parts.append(("Pulley", gear, "#e0a030"))
    motor = bd.Pos(0, 40, 4) * bd.Box(36, 36, 50, align=(C, C, MIN))  # 4 mm from the pulley
    parts.append(("Motor", motor, "#333840"))
    br = bracket()
    parts.append(("Bracket", bd.Pos(-30, -30, 4) * br, "#d9534f"))
    spacer = bd.Pos(40, -35, 4) * (bd.Cylinder(5, 12, align=(C, C, MIN))
                                   - bd.Cylinder(2.2, 12, align=(C, C, MIN)))
    parts.append(("Spacer", spacer, "#5cb85c"))
    return [{"name": n, "shape": s, "color": c} for n, s, c in parts]


def _unique_shape(i: int, rng: np.random.Generator):
    import build123d as bd

    C, MIN = bd.Align.CENTER, bd.Align.MIN
    kind = i % 5
    a, b, c = (float(x) for x in rng.uniform(8, 60, 3))
    if kind == 0:
        return bd.Box(a, b, c / 4 + 2, align=(C, C, MIN))
    if kind == 1:
        return bd.Cylinder(a / 6 + 2, c, align=(C, C, MIN))
    if kind == 2:  # plate with holes
        p = bd.Box(a + 20, b + 20, 4, align=(C, C, MIN))
        for x in (-(a + 20) / 2 + 6, (a + 20) / 2 - 6):
            p -= bd.Pos(x, 0, 0) * bd.Cylinder(2.2, 4, align=(C, C, MIN))
        return p
    if kind == 3:  # channel
        outer = bd.Box(a + 20, 24, 24, align=(C, C, MIN))
        return outer - bd.Pos(0, 0, 3) * bd.Box(a + 20, 18, 24, align=(C, C, MIN))
    return bd.Cylinder(b / 4 + 4, 6, align=(C, C, MIN)) - bd.Cylinder(3, 6, align=(C, C, MIN))


def robot_stress(unique: int = 150, instances: int = 1000, seed: int = 7,
                 tolerance_mm: float = 0.5) -> list[dict]:
    """Stand-in for a whole robot: `instances` placed copies of `unique` simple parts,
    each unique part meshed once (coarse), spread over a 450 x 450 x 400 mm envelope."""
    from jig.render.mesh import tessellate

    rng = np.random.default_rng(seed)
    meshes = [tessellate(_unique_shape(i, rng), tolerance_mm, 20.0) for i in range(unique)]
    palette = ["#9aa3ad", "#4a6fa5", "#c0c0c0", "#e0a030", "#333840", "#5cb85c", "#8a6d3b"]
    items = []
    for k in range(instances):
        u = k % unique
        ang = rng.uniform(0, 2 * np.pi, 3)
        cx, cy, cz = np.cos(ang)
        sx, sy, sz = np.sin(ang)
        rx = np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]])
        ry = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]])
        rz = np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]])
        m = np.eye(4)
        # most robot parts are square to the frame; rotate a quarter of them freely
        m[:3, :3] = rz @ ry @ rx if k % 4 == 0 else np.eye(3)
        m[:3, 3] = rng.uniform([-225, -225, 0], [225, 225, 400])
        items.append({"name": f"part{u:03d}:{k}", "mesh": meshes[u], "placement": m,
                      "color": palette[u % len(palette)]})
    return items
