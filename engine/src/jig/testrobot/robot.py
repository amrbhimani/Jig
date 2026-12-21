"""The synthetic FTC-style test robot, its planted faults and their ground truth.

Robot frame: mm, z up, floor (top of the field tiles) at z = 0, x across the robot (right is +x),
y from front (-) to back (+). Everything fits an 18 inch (457.2 mm) cube in the saved pose.
All geometry is our own simplified shapes; vendor-style names only carry the part numbers.

Layout (clean variant):
- Chassis: two 1120 U-channel rails (x 120..168, z 24..72, open inward), two cross channels on
  top (y 144..192, z 72..120, open up), 8 M4 screws, a 3 mm deck plate on top (z 120..123,
  hidden in the saved view) with a cut-out for the lift.
- Drive: four modules (5203 motor bolted to the rail with 4 M4 screws, 96 mm wheel on the motor
  shaft) with wheels at y = +-120, touching the tiles.
- Intake: two mount plates on the deck, a pivot shaft in two bearings at (y -190, z 150), two arms
  and a roller; revolute joint, 0 deg stowed (arms up) to 135 deg deployed (forward and down).
- Transfer: two 6 mm side plates (x +-44..50), three shafts A (y -60, z 70), B (y 40, z 70) and
  C (y -10, z 36) in flanged bearings, each with a hub and two surgical-tubing whips; 16T pulleys
  on A and B outboard of the right plate with a 56T HTD belt; a low-side channel brace above the
  belt; a Core Hex motor on A.
- Turret (linked from another document): bearing ring on the deck, a rotating plate, a cover
  (hidden in the saved view), a shooter hood, a flywheel on its own joint; motor on the deck.
- Lift: two goRAIL rails at the back, a carriage on a slider joint (0..300 mm), a top block,
  motor inside the back cross channel.
- Field: four 24 in tiles as the floor, tagged "field".
"""

from __future__ import annotations

import math

import numpy as np

from jig.snapshot import transforms as tf
from jig.snapshot.models import (
    Claim,
    Joint,
    NamedPose,
    RigidGroup,
    RotateDof,
    SlideDof,
    SourceDocument,
)
from jig.testrobot.definition import (
    BodyDef,
    ContactRule,
    FaultTruth,
    GroundTruth,
    MaterialDef,
    NoteDef,
    OccurrenceDef,
    PartDef,
    RobotDef,
)
from jig.testrobot.recipes import box, cut, cyl, cyl_x, cyl_z, prism, union

ROBOT_NAME = "jig-test-robot"
IMPORTED_AT = "2026-12-15T00:00:00Z"

FAULTS: dict[str, str] = {
    "shaft_off_bearing": "transfer shaft B sits 1.5 mm off its bearings' axis",
    "hidden_deck_hit": "the lift carriage hits the hidden deck partway up its travel",
    "belt_near_channel": "the transfer belt's upper run passes 1 mm under a channel",
    "whip_through_tiles": "long whips on shaft C reach 9.1 mm into the field tiles",
    "motor_count": "a ninth motor (second lift motor) against an 8-motor limit",
    "starting_size": "the lift top block stands 0.8 mm above the 18 in starting height",
    "stale_note": "the team notes give the transfer width as 146 mm; the CAD has 88 mm",
    "joint_no_limits": "the turret joint has no limits",
    "pose_not_modelled": "the intake joint is locked at 0 deg: the deployed angle is not modelled",
    "default_material": "the turret cover is left at the design's default material (Steel)",
    "duplicate_body": "the shooter hood has two identical bodies on top of each other",
    "floating_part": "the turret motor floats 2 mm above the deck, touching nothing",
    "combined_pose_clash": "the shooter hood and the lift carriage clash at turret 180 deg with the lift raised",
    "parts_mismatch": "the transfer pulleys are drawn without their 28 mm flanges (24 mm overall, the belt seat)",
}

RULES = {
    "motors_max": 8,
    "starting_size_mm": 457.2,
    "clearance_floor_mm": 3.0,
    "clearance_preferred_mm": 5.0,
    "source": "assumed FTC limits for this synthetic robot: 8 DC motors, 18 in starting cube",
}

MATERIALS = [
    MaterialDef(name="Steel", density_g_per_cm3=7.85),  # Fusion's default material
    MaterialDef(name="Aluminum 6061", density_g_per_cm3=2.70),
    MaterialDef(name="Steel, Alloy", density_g_per_cm3=7.85),
    MaterialDef(name="Stainless Steel", density_g_per_cm3=8.00),
    MaterialDef(name="PLA", density_g_per_cm3=1.24),
    MaterialDef(name="PETG", density_g_per_cm3=1.27),
    MaterialDef(name="TPU 95A", density_g_per_cm3=1.21),
    MaterialDef(name="Latex Rubber", density_g_per_cm3=0.93),
    MaterialDef(name="Polycarbonate", density_g_per_cm3=1.20),
    MaterialDef(name="EVA Foam", density_g_per_cm3=0.10),
    MaterialDef(name="Motor (lumped)", density_g_per_cm3=3.45),
    MaterialDef(name="Wheel (lumped)", density_g_per_cm3=0.60),
    MaterialDef(name="Neoprene", density_g_per_cm3=1.23),
    MaterialDef(name="Nylon", density_g_per_cm3=1.14),
]

# ---------------------------------------------------------------- dimensions (mm)

TILE = 609.6
TILE_T = 15.875
RAIL_X_OUT = 168.0  # rail base outer face
WHEEL_Y = 120.0
AXLE_Z = 48.0
WHEEL_R = 48.0
WHEEL_W = 38.0
WHEEL_X0 = 177.0  # wheel inner face (5 mm outside the motor screw heads)
CROSS_Y = 168.0
DECK_Z0, DECK_Z1 = 120.0, 123.0
DECK_CUT_X = 117.0
DECK_CUT_Y0_CLEAN, DECK_CUT_Y0_FAULT, DECK_CUT_Y1 = 95.0, 104.0, 149.0

INTAKE_PIVOT = (-190.0, 150.0)  # (y, z)
INTAKE_ARM_R = 70.0  # pivot to roller axis
INTAKE_LIMIT_DEG = 135.0

SHAFT_A = (-60.0, 70.0)
SHAFT_B = (40.0, 70.0)
SHAFT_C = (-10.0, 36.0)
PLATE_X_IN, PLATE_X_OUT = 44.0, 50.0
SHAFT_R = 4.0
HUB_R = 7.5
HUB_HALF = 36.0
WHIP_R = 3.175
WHIP_LONG = 37.5  # tip radius 45
WHIP_SHORT = 20.5  # tip radius 28
WHIP_TRIMMED = 36.5  # tip radius 44: shafts A and B from revision 2 (the 37.5 mm whip passed 4.89 mm from the deck)
REX_HEX_AF = 7.0  # goBILDA 8 mm REX: a 7 mm hex with its corners turned to an 8 mm round
REVISION = 3
# 1: the robot first built in the sandbox Fusion (round transfer shafts, 37.5 mm whips on A and B).
# 2: REX transfer shafts, whips on A and B trimmed; also built in Fusion.
# 3: bought parts drawn to their published sizes (28 mm pulley flanges, a 32 mm wide 3614 Rhino
#    wheel) and no made-up part numbers (goRAIL, belt and REX shaft lengths goBILDA does not sell are
#    named without one), so the parts check has nothing to report on the clean robot.
PULLEY_R = 12.0
PULLEY_X = 61.0
PULLEY_X_R2 = 62.0  # revision 2: 6 mm from the side plate (a REX-bored pulley is swept; at 5.0 mm it sat exactly on the preferred clearance)
PULLEY_HALF_W = 6.0
PULLEY_FLANGE_R = 14.0  # revision 3: Ø28 flanges (3417-4008-0016 drawing)
PULLEY_SEAT_HALF_W = 4.625  # revision 3: 9.25 mm between the flanges
WHEEL_W_R3, WHEEL_X0_R3 = 32.0, 183.0  # revision 3: 3614-0014-0096 is 32 mm wide; outer face kept at 215
REX_SOLD_MM = (48.0, 120.0)  # REX shaft lengths on the robot that goBILDA sells (2106-4008-0480, -1200)
BELT_T = 3.8
BELT_HALF_W = 4.5
BRACE_GAP_FAULT, BRACE_GAP_CLEAN = 1.0, 6.0
SHAFT_B_OFFSET = 1.5

TURRET_AXIS_Z = 131.0
HOOD_Z0, HOOD_Z1 = 199.0, 229.0
HOOD_HALF_W = 30.0
HOOD_LEN_CLEAN, HOOD_LEN_FAULT = 85.0, 110.0
FLYWHEEL_AXIS = (-40.0, 266.0)  # (y, z)

LIFT_LIMIT_MM = 300.0
CARRIAGE = ((-112.0, 100.0, 76.0), (112.0, 120.0, 116.0))
GORAIL_X = 100.0
GORAIL_Y = 132.0
GORAIL_Z0 = 76.0
GORAIL_LEN_CLEAN, GORAIL_LEN_FAULT = 360.0, 376.0
TOP_BLOCK_T = 6.0

MOTOR_RAISE_FAULT = 2.0
TURRET_MOTOR_Z = DECK_Z1 + 37.5 / 2  # can radius 18.75 resting on the deck
TURRET_MOTOR_FACE_Y = -30.0

R_X = np.array([[0, 0, 1, 0], [1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 0, 1]], dtype=float)  # part x->y, y->z, z->x


def _rot(x_to, y_to, z_to) -> np.ndarray:
    """Placement rotation from where the part's x, y, z axes go in the robot frame."""
    m = np.eye(4)
    m[:3, 0], m[:3, 1], m[:3, 2] = x_to, y_to, z_to
    if not tf.is_rigid(m):
        raise ValueError("axes do not form a right-handed frame")
    return m


def _place(rot: np.ndarray, x: float, y: float, z: float) -> np.ndarray:
    return tf.compose(tf.translation(x, y, z), rot)


# ---------------------------------------------------------------- vendor-style parts


def _grid_points(length: float, n_bores: int) -> tuple[list[float], list[tuple[float, float]]]:
    """Bore positions along a channel and grid hole (u, v) positions on one 48 mm face."""
    bores = [-(n_bores - 1) * 12.0 + 24.0 * k for k in range(n_bores)]
    holes = []
    m_lo = math.ceil((-length / 2 + 6 - bores[0]) / 8)
    m_hi = math.floor((length / 2 - 6 - bores[0]) / 8)
    for m in range(m_lo, m_hi + 1):
        u = bores[0] + 8.0 * m
        for v in (-16.0, -8.0, 0.0, 8.0, 16.0):
            d = min(math.hypot(u - b, v) for b in bores)
            if d > 1e-9 and d >= 10.0:
                holes.append((u, v))
    return bores, holes


def u_channel_part(n_bores: int) -> PartDef:
    """goBILDA-style 1120 U-channel (simplified). Part frame: length along x centred on 0, base
    z 0..2.5, walls at |y| 21.5..24 up to z 48, open toward +z. Bores 14 mm every 24 mm and 4 mm
    holes on the 8 mm grid on the base and both walls."""
    length = 48.0 + 24.0 * (n_bores - 1)
    L2 = length / 2
    body = union(
        box((-L2, -24, 0), (L2, 24, 2.5)),
        box((-L2, 21.5, 0), (L2, 24, 48)),
        box((-L2, -24, 0), (L2, -21.5, 48)),
    )
    bores, holes = _grid_points(length, n_bores)
    tools = []
    for b in bores:
        tools.append(cyl_z(-1, 3.5, b, 0, 7.0))
        tools.append(cyl((b, -25, 24), (0, 1, 0), 7.0, 50))
    for u, v in holes:
        tools.append(cyl_z(-1, 3.5, u, v, 2.0))
        tools.append(cyl((u, -25, 24 + v), (0, 1, 0), 2.0, 50))
    sku = f"1120-{n_bores:04d}-{int(length):04d}"
    return PartDef(
        id=f"u-channel-{int(length)}",
        name=f"{sku} U-Channel ({n_bores} Hole, {int(length)}mm)",
        bodies=[BodyDef(name="Body1", material="Aluminum 6061", solid=cut(body, *tools))],
    )


def lowside_channel_part(n_bores: int) -> PartDef:
    """goBILDA-style 1121 low-side U-channel: walls 12 mm high, holes on the base pattern and a
    row on each wall 8 mm above the base's outer face."""
    length = 48.0 + 24.0 * (n_bores - 1)
    L2 = length / 2
    body = union(
        box((-L2, -24, 0), (L2, 24, 2.5)),
        box((-L2, 21.5, 0), (L2, 24, 12)),
        box((-L2, -24, 0), (L2, -21.5, 12)),
    )
    bores, holes = _grid_points(length, n_bores)
    tools = [cyl_z(-1, 3.5, b, 0, 7.0) for b in bores]
    tools += [cyl_z(-1, 3.5, u, v, 2.0) for u, v in holes]
    m_lo = math.ceil((-L2 + 6 - bores[0]) / 8)
    m_hi = math.floor((L2 - 6 - bores[0]) / 8)
    tools += [cyl((bores[0] + 8.0 * m, -25, 8), (0, 1, 0), 2.0, 50) for m in range(m_lo, m_hi + 1)]
    sku = f"1121-{n_bores:04d}-{int(length):04d}"
    return PartDef(
        id=f"lowside-channel-{int(length)}",
        name=f"{sku} Low-Side U-Channel ({n_bores} Hole, {int(length)}mm)",
        bodies=[BodyDef(name="Body1", material="Aluminum 6061", solid=cut(body, *tools))],
    )


def yellow_jacket_part(ratio_code: str) -> PartDef:
    """5203 motor (simplified). Part frame: output axis +z, face at z 0, body toward -z, 8 mm shaft
    23.5 mm out of the face, four M4 holes 10 mm deep on the 16 mm pattern."""
    gearbox = {"0019": 41.6, "0005": 32.7}[ratio_code]
    length = {"0019": 116.4, "0005": 107.5}[ratio_code]
    rpm = {"0019": 312, "0005": 1150}[ratio_code]
    ratio = {"0019": "19.2:1", "0005": "5.2:1"}[ratio_code]
    solid = cut(
        union(cyl_z(-gearbox, 0, 0, 0, 18.0), cyl_z(-length, -gearbox, 0, 0, 18.75), cyl_z(0, 23.5, 0, 0, SHAFT_R)),
        *[cyl_z(-10, 0.5, sx * 8, sy * 8, 2.0) for sx in (-1, 1) for sy in (-1, 1)],
    )
    return PartDef(
        id=f"motor-5203-{ratio_code}",
        name=f"5203-2402-{ratio_code} Yellow Jacket Motor ({ratio}, {rpm} RPM)",
        bodies=[BodyDef(name="Body1", material="Motor (lumped)", solid=solid)],
    )


def core_hex_part() -> PartDef:
    """REV Core Hex motor as a box. Part frame: output axis +z, face at z 0, body z -34.5..0,
    long side toward +x, axis 16.48 mm above the bottom edge (-y)."""
    return PartDef(
        id="motor-core-hex",
        name="REV-41-1300 Core Hex Motor",
        bodies=[BodyDef(name="Body1", material="Motor (lumped)", solid=box((-18.0, -16.48, -34.5), (77.72, 19.99, 0.0)))],
    )


def screw_part(length: int) -> PartDef:
    """M4 socket head screw. Part frame: axis +z, head z 0..4 (7 mm), shank z -length..0 (4 mm)."""
    return PartDef(
        id=f"screw-m4x{length}",
        name=f"2800-0004-{length:04d} M4 x {length}mm Socket Head Screw",
        bodies=[BodyDef(name="Body1", material="Steel, Alloy", solid=union(cyl_z(0, 4, 0, 0, 3.5), cyl_z(-length, 0, 0, 0, 2.0)))],
    )


def standoff_part(length_mm: float) -> PartDef:
    code = round(length_mm * 10)
    return PartDef(
        id=f"standoff-m4-{code}",
        name=f"1501-0006-{code:04d} M4 Standoff (6mm OD, {length_mm:g}mm)",
        bodies=[BodyDef(name="Body1", material="Aluminum 6061", solid=cut(cyl_z(0, length_mm, 0, 0, 3.0), cyl_z(-1, length_mm + 1, 0, 0, 1.7)))],
    )


def bearing_part() -> PartDef:
    """1611 flanged bearing, 8 mm REX bore (drawn round). Part frame: axis +z, flange z 0..1
    (15 mm), body z -4..0 (14 mm), bore 8 mm."""
    return PartDef(
        id="bearing-1611-rex",
        name="1611-0514-4008 Flanged Ball Bearing (8mm REX ID, 14mm OD)",
        bodies=[BodyDef(name="Body1", material="Stainless Steel", solid=cut(union(cyl_z(0, 1, 0, 0, 7.5), cyl_z(-4, 0, 0, 0, 7.0)), cyl_z(-5, 2, 0, 0, SHAFT_R)))],
    )


def _rex_name(length_mm: float, revision: int) -> str:
    """Revision 3 gives a part number only to lengths goBILDA sells."""
    code = round(length_mm * 10)
    if revision >= 3 and length_mm not in REX_SOLD_MM:
        return f"8mm REX Shaft ({length_mm:g}mm, cut to length)"
    return f"2106-4008-{code:04d} 8mm REX Shaft ({length_mm:g}mm)"


def rex_shaft_part(length_mm: float, revision: int = 2) -> PartDef:
    """8 mm REX shaft, drawn as an 8 mm round bar. Part frame: axis +z from 0 to length."""
    code = round(length_mm * 10)
    return PartDef(
        id=f"rex-shaft-{code}",
        name=_rex_name(length_mm, revision),
        bodies=[BodyDef(name="Body1", material="Stainless Steel", solid=cyl_z(0, length_mm, 0, 0, SHAFT_R))],
    )


def rex_section(z0: float, z1: float):
    """The 8 mm REX profile along z from z0 to z1: a 7 mm across-flats hex whose corners are an
    8 mm round (radius SHAFT_R). Flats face 0, 60, ..., 300 deg in the part's xy plane, so a corner
    points along +y (robot +z for a shaft placed with R_X). Drawn as an 8 mm round with the six
    regions beyond the flats cut away, so it is built from box, cylinder and prism recipes only."""
    h = REX_HEX_AF / 2
    tools = []
    for k in range(6):
        a = math.radians(60.0 * k)
        n = (math.cos(a), math.sin(a))
        t = (-math.sin(a), math.cos(a))
        quad = [(n[0] * d + t[0] * s, n[1] * d + t[1] * s) for d, s in ((h, -5.0), (h, 5.0), (6.0, 5.0), (6.0, -5.0))]
        tools.append(prism("xy", quad, z0 - 1, z1 + 1))
    return cut(cyl_z(z0, z1, 0, 0, SHAFT_R), *tools)


def rex_hex_shaft_part(length_mm: float, revision: int = 2) -> PartDef:
    """8 mm REX shaft drawn with its real profile (rex_section). Part frame: axis +z, 0 to length."""
    code = round(length_mm * 10)
    return PartDef(
        id=f"rex-hex-shaft-{code}",
        name=_rex_name(length_mm, revision),
        bodies=[BodyDef(name="Body1", material="Stainless Steel", solid=rex_section(0, length_mm))],
    )


def pulley_part(rex_bore: bool = False, flanged: bool = False) -> PartDef:
    """16T HTD pulley, 12 mm wide: the belt seat (radius PULLEY_R), and with flanged its two Ø28
    flanges either side of a 9.25 mm seat. Part frame: axis +z, centred."""
    bore = rex_section(-7, 7) if rex_bore else cyl_z(-7, 7, 0, 0, SHAFT_R)
    body = cyl_z(-PULLEY_HALF_W, PULLEY_HALF_W, 0, 0, PULLEY_R)
    if flanged:
        body = union(body, cyl_z(-PULLEY_HALF_W, -PULLEY_SEAT_HALF_W, 0, 0, PULLEY_FLANGE_R),
                     cyl_z(PULLEY_SEAT_HALF_W, PULLEY_HALF_W, 0, 0, PULLEY_FLANGE_R))
    return PartDef(
        id=("pulley-htd-16t-rex" if rex_bore else "pulley-htd-16t") + ("-flanged" if flanged else ""),
        name="3417-4008-0016 5mm HTD Pinion Pulley (16 Tooth, 8mm REX Bore)",
        bodies=[BodyDef(name="Body1", material="Aluminum 6061", solid=cut(body, bore))],
    )


def belt_part(revision: int = 2) -> PartDef:
    """56T HTD belt as a plain band (teeth not drawn). Part frame: loop around y = +-50 in the yz
    plane, inner radius 12 (pulley seat), 3.8 thick, 9 wide along x."""
    c = 50.0
    ro, ri = PULLEY_R + BELT_T, PULLEY_R
    w = BELT_HALF_W
    outer = union(box((-w, -c, -ro), (w, c, ro)), cyl_x(-w, w, -c, 0, ro), cyl_x(-w, w, c, 0, ro))
    inner = union(box((-w - 1, -c, -ri), (w + 1, c, ri)), cyl_x(-w - 1, w + 1, -c, 0, ri), cyl_x(-w - 1, w + 1, c, 0, ri))
    return PartDef(
        id="belt-htd-56t",
        name=("5mm HTD Belt (56 Tooth, 9mm Width)" if revision >= 3 else "3412-0009-0280 5mm HTD Belt (56 Tooth, 9mm Width)"),
        bodies=[BodyDef(name="Body1", material="Neoprene", solid=cut(outer, inner))],
    )


def wheel_part(revision: int = 2) -> PartDef:
    """96 mm wheel as a solid disc. Revision 3: the 3614 Rhino wheel's published 32 mm width."""
    w = WHEEL_W_R3 if revision >= 3 else WHEEL_W
    return PartDef(
        id="wheel-96" if revision < 3 else "wheel-96-rhino",
        name="3614-0014-0096 Rhino Wheel (96mm, 30A)" if revision >= 3 else "3614-0014-0096 Grip Wheel (96mm)",
        bodies=[BodyDef(name="Body1", material="Wheel (lumped)", solid=cut(cyl_z(-w / 2, w / 2, 0, 0, WHEEL_R), cyl_z(-20, 20, 0, 0, SHAFT_R)))],
    )


def gorail_part(length_mm: float, revision: int = 2) -> PartDef:
    """goRAIL drawn as a 24 mm square tube. Part frame: along +z from 0 to length. goBILDA sells
    neither length the robot uses, so revision 3 names it without a part number."""
    return PartDef(
        id=f"gorail-{int(length_mm)}",
        name=(f"goRAIL ({int(length_mm)}mm, cut to length)" if revision >= 3 else f"1109-0024-{int(length_mm):04d} goRAIL ({int(length_mm)}mm)"),
        bodies=[BodyDef(name="Body1", material="Aluminum 6061", solid=cut(box((-12, -12, 0), (12, 12, length_mm)), box((-9.5, -9.5, -1), (9.5, 9.5, length_mm + 1))))],
    )


# ---------------------------------------------------------------- assembly builder


class _Asm:
    def __init__(self) -> None:
        self.parts: dict[str, PartDef] = {}
        self.occ: list[OccurrenceDef] = []
        self._count: dict[tuple, int] = {}
        self._occ_part: dict[str, str] = {}
        self._first: dict[str, str] = {}
        self._children: dict[str, list[tuple[str, str]]] = {}
        self._next_child: dict[str, int] = {}

    def _name(self, pid: str, name: str, parent: str | None) -> str:
        """Occurrence names as Fusion gives them: numbered per component across the whole design
        (and per document), and a repeated sub-assembly shows the same children in every copy."""
        if parent is not None:
            cpid = self._occ_part[parent]
            first = self._first.setdefault(cpid, parent)
            if first != parent:
                i = self._next_child.get(parent, 0)
                self._next_child[parent] = i + 1
                kids = self._children[first]
                if i >= len(kids) or kids[i][0] != pid:
                    raise ValueError(f"{parent}: a repeated sub-assembly must have the same children as its first copy")
                return kids[i][1]
        doc = self.parts[pid].document
        n = self._count.get((doc, pid), 0) + 1
        self._count[(doc, pid)] = n
        out = f"{name}:{n}"
        if parent is not None:
            self._children.setdefault(parent, []).append((pid, out))
        return out

    def part(self, p: PartDef) -> str:
        if p.id not in self.parts:
            self.parts[p.id] = p
        return p.id

    def add(self, part: PartDef | str, placement=None, parent: str | None = None, *, hidden=False, grounded=False, tags=()) -> str:
        pid = self.part(part) if isinstance(part, PartDef) else part
        pdef = self.parts[pid]
        name = self._name(pid, pdef.name, parent)
        oid = f"{parent}+{name}" if parent else name
        self._occ_part[oid] = pid
        m = np.eye(4) if placement is None else placement
        self.occ.append(
            OccurrenceDef(id=oid, name=name, part=pid, parent=parent, placement=tf.to_flat(m), hidden=hidden, grounded=grounded, tags=list(tags))
        )
        return oid

    def container(self, pid: str, name: str, parent: str | None = None, *, document="root", linked=False, hidden=False, placement=None) -> str:
        if pid not in self.parts:
            self.parts[pid] = PartDef(id=pid, name=name, document=document, linked=linked)
        return self.add(pid, placement, parent, hidden=hidden)


def _rot_dof(axis, origin, lo, hi, value=0.0) -> RotateDof:
    limits = "both" if lo is not None and hi is not None else "none" if lo is None and hi is None else ("min_only" if hi is None else "max_only")
    return RotateDof(axis=axis, origin_mm=origin, value_deg=value, min_deg=lo, max_deg=hi, limits=limits)


def _slide_dof(axis, lo, hi, value=0.0) -> SlideDof:
    return SlideDof(axis=axis, value_mm=value, min_mm=lo, max_mm=hi, limits="both")


def _revolute(name, one, two, axis, origin, lo, hi) -> Joint:
    return Joint(name=name, type="revolute", occurrence_one=one, occurrence_two=two, dofs=[_rot_dof(axis, origin, lo, hi)])


def _rigid(name, one, two) -> Joint:
    return Joint(name=name, type="rigid", occurrence_one=one, occurrence_two=two)


def _as_built_where_needed(joints: list[Joint], occurrences: list[OccurrenceDef]) -> list[Joint]:
    """Mark a joint as-built when its two parts' z axes differ, as a team would in Fusion.

    A Fusion joint made from two points takes each side's orientation from that part's own z axis
    and aligns them, moving occurrence one. Where the z axes differ, only an as-built joint keeps
    both parts where they are.
    """
    zaxis = {o.id: np.asarray(o.placement, float).reshape(4, 4)[:3, 2] for o in occurrences}
    out = []
    for j in joints:
        if not j.as_built and not np.allclose(zaxis[j.occurrence_one], zaxis[j.occurrence_two], atol=1e-9):
            j = j.model_copy(update={"as_built": True})
        out.append(j)
    return out


def lens_area(r: float, d: float) -> float:
    """Area shared by two circles of radius r whose centres are d apart."""
    if d >= 2 * r:
        return 0.0
    return 2 * r * r * math.acos(d / (2 * r)) - (d / 2) * math.sqrt(4 * r * r - d * d)


def _polygon_area(p: np.ndarray) -> float:
    x, y = p[:, 0], p[:, 1]
    return 0.5 * abs(float(np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1))))


def _ray_to_rex(p: np.ndarray, u: np.ndarray, rex: bool) -> np.ndarray:
    """Distance from point p (inside) along unit directions u (n, 2) to the boundary of the 8 mm
    round (rex=False) or of the REX section (rex=True), both centred on the origin."""
    pu = u @ p
    t = -pu + np.sqrt(pu * pu - p @ p + SHAFT_R**2)
    if rex:
        flats = np.radians(60.0 * np.arange(6))
        n = np.stack([np.cos(flats), np.sin(flats)], axis=1)  # (6, 2)
        nu = u @ n.T  # (len(u), 6)
        with np.errstate(divide="ignore", invalid="ignore"):
            tf_ = np.where(nu > 1e-12, (REX_HEX_AF / 2 - n @ p)[None, :] / nu, np.inf)
        t = np.minimum(t, tf_.min(axis=1))
    return t


def rex_polygon(n: int = 6000, centre=(0.0, 0.0)) -> np.ndarray:
    """The REX section (rex_section) as a fine counter-clockwise polygon, independent of the kernel."""
    th = np.linspace(0.0, 2 * math.pi, n, endpoint=False)
    u = np.stack([np.cos(th), np.sin(th)], axis=1)
    r = _ray_to_rex(np.zeros(2), u, True)
    return u * r[:, None] + np.asarray(centre, dtype=float)


def rex_outside_area(offset_mm: float, bore: str, n: int = 400_000) -> float:
    """Area of a REX shaft section lying outside a bore whose centre is offset_mm away along the
    shaft's corner direction (+y): bore "round" (8 mm) or "rex" (the same REX profile).

    Both sections are convex and contain the shaft's centre, so their common part is star-shaped
    about it: area = 1/2 integral of min(r_shaft, r_bore)^2 over the angle (midpoint rule,
    400,000 angles; agrees with an OpenCascade boolean to 5e-7 relative)."""
    th = (np.arange(n) + 0.5) * (2 * math.pi / n)
    u = np.stack([np.cos(th), np.sin(th)], axis=1)
    r_shaft = _ray_to_rex(np.zeros(2), u, True)
    r_bore = _ray_to_rex(np.array([0.0, -offset_mm]), u, bore == "rex")  # the bore seen from the shaft's centre
    d = 2 * math.pi / n
    return 0.5 * d * float(np.sum(r_shaft**2) - np.sum(np.minimum(r_shaft, r_bore) ** 2))


# ---------------------------------------------------------------- the robot


def make_robot(faults: set[str] | frozenset[str] = frozenset(FAULTS), revision: int = REVISION) -> tuple[RobotDef, GroundTruth, dict]:
    """Build the robot definition with the given faults planted.

    revision 3 (the default): revision 2 with its bought parts drawn to their published sizes and
    no made-up part numbers (see REVISION); the parts_mismatch fault keeps the pulleys unflanged.
    revision 2: the transfer shafts are REX (a 7 mm hex with 8 mm round corners)
    with REX bores in their hubs and pulleys, and the whips on shafts A and B are trimmed to
    36.5 mm so they clear the hidden deck by 5.9 mm. revision 1 is the robot as first built in the
    sandbox Fusion (round transfer shafts, 37.5 mm whips on A and B): the recorded Fusion import
    in tests/fusion/recorded was made from it.

    Returns (definition, ground truth, handles) where handles maps short names to occurrence ids.
    """
    unknown = set(faults) - set(FAULTS)
    if unknown:
        from jig.core import JigError

        raise JigError("unknown_fault", f"unknown fault names: {sorted(unknown)}", known=sorted(FAULTS))
    if revision not in (1, 2, 3):
        from jig.core import JigError

        raise JigError("unknown_revision", f"test robot revision {revision} does not exist", known=[1, 2, 3],
                       fix="use revision 3 (current), 2 (the Fusion-built robot's REX revision) or 1 (the robot built in the sandbox Fusion)")
    F = set(faults)
    if revision < 3:
        F.discard("parts_mismatch")  # those revisions predate the check: their pulleys and names stay as built
    rev2 = revision >= 2
    rev3 = revision >= 3
    wheel_w, wheel_x0 = (WHEEL_W_R3, WHEEL_X0_R3) if rev3 else (WHEEL_W, WHEEL_X0)
    a = _Asm()
    h: dict[str, str] = {}

    # ---- field
    tile = PartDef(
        id="field-tile",
        name="Field Tile (24 in)",
        bodies=[BodyDef(name="Tile", material="EVA Foam", solid=box((-TILE / 2, -TILE / 2, -TILE_T), (TILE / 2, TILE / 2, 0)))],
    )
    for sx in (-1, 1):
        for sy in (-1, 1):
            a.add(tile, tf.translation(sx * TILE / 2, sy * TILE / 2, 0), grounded=True, tags=("field",))

    # ---- chassis
    chassis = a.container("chassis", "Chassis")
    rail = u_channel_part(15)
    cross = u_channel_part(13)
    rail_rot = _rot((0, 1, 0), (0, 0, -1), (-1, 0, 0))
    rail_r = _place(rail_rot, RAIL_X_OUT, 0, AXLE_Z)
    h["rail_r"] = a.add(rail, rail_r, chassis, grounded=True)
    h["rail_l"] = a.add(rail, tf.compose(tf.rot_z(180), rail_r), chassis, grounded=True)
    h["cross_front"] = a.add(cross, tf.translation(0, -CROSS_Y, 72), chassis)
    h["cross_back"] = a.add(cross, tf.translation(0, CROSS_Y, 72), chassis)
    screw8 = screw_part(8)
    cross_screws = []
    for sx in (-1, 1):
        for sy in (-1, 1):
            for x, y in ((136.0, 160.0), (152.0, 176.0)):
                cross_screws.append(a.add(screw8, tf.translation(sx * x, sy * y, 74.5), chassis))
    cut_y0 = DECK_CUT_Y0_FAULT if "hidden_deck_hit" in F else DECK_CUT_Y0_CLEAN
    deck = PartDef(
        id="deck-plate",
        name="Deck Plate",
        bodies=[
            BodyDef(
                name="Deck",
                material="Aluminum 6061",
                solid=cut(box((-168, -192, DECK_Z0), (168, 192, DECK_Z1)), box((-DECK_CUT_X, cut_y0, DECK_Z0 - 1), (DECK_CUT_X, DECK_CUT_Y1, DECK_Z1 + 1))),
            )
        ],
    )
    h["deck"] = a.add(deck, None, chassis, hidden=True)

    # ---- drive modules
    motor19 = yellow_jacket_part("0019")
    wheel = wheel_part(revision)
    module_names = {}
    for label, (mirror, y) in {"FR": (False, -WHEEL_Y), "BR": (False, WHEEL_Y), "FL": (True, WHEEL_Y), "BL": (True, -WHEEL_Y)}.items():
        base = tf.rot_z(180) if mirror else np.eye(4)
        # Four separate sub-assemblies: in Fusion the joints inside one shared sub-assembly are the
        # same joints in every copy, so four copies of one module could not turn their wheels apart.
        # Each module's frame is the FR module's frame moved into place.
        mod = a.container(f"drive-module-{label.lower()}", f"Drive Module {label}", placement=base @ tf.translation(0, y + WHEEL_Y, 0))
        module_names[label] = mod
        h[f"motor_{label}"] = a.add(motor19, base @ _place(R_X, RAIL_X_OUT - 2.5, y, AXLE_Z), mod)
        h[f"wheel_{label}"] = a.add(wheel, base @ _place(R_X, wheel_x0 + wheel_w / 2, y, AXLE_Z), mod)
        for dy in (-8, 8):
            for dz in (-8, 8):
                a.add(screw8, base @ _place(R_X, RAIL_X_OUT, y + dy, AXLE_Z + dz), mod)

    # ---- intake
    intake = a.container("intake", "Intake")
    py, pz = INTAKE_PIVOT
    mount = PartDef(
        id="intake-mount",
        name="Intake Mount Plate",
        bodies=[BodyDef(name="Body1", material="Aluminum 6061", solid=cut(box((0, -200, DECK_Z1), (6, -176, 163)), cyl_x(-1, 7, py, pz, 7.0)))],
    )
    h["intake_mount_l"] = a.add(mount, tf.translation(-102, 0, 0), intake)
    h["intake_mount_r"] = a.add(mount, tf.translation(96, 0, 0), intake)
    brg = bearing_part()
    rot_in_r = _rot((0, 1, 0), (0, 0, -1), (-1, 0, 0))  # flange toward -x
    rot_in_l = _rot((0, 1, 0), (0, 0, 1), (1, 0, 0))  # flange toward +x
    a.add(brg, _place(rot_in_r, 96, py, pz), intake)
    a.add(brg, _place(rot_in_l, -96, py, pz), intake)
    h["intake_pivot_shaft"] = a.add(rex_shaft_part(212, revision), _place(R_X, -102, py, pz), intake)
    arm = PartDef(
        id="intake-arm",
        name="Intake Arm",
        bodies=[
            BodyDef(
                name="Body1",
                material="Aluminum 6061",
                solid=cut(box((0, py - 12, pz - 12), (6, py + 12, pz + INTAKE_ARM_R + 12)), cyl_x(-1, 7, py, pz, SHAFT_R), cyl_x(-1, 7, py, pz + INTAKE_ARM_R, SHAFT_R)),
            )
        ],
    )
    h["intake_arm_l"] = a.add(arm, tf.translation(-90, 0, 0), intake)
    h["intake_arm_r"] = a.add(arm, tf.translation(84, 0, 0), intake)
    h["intake_roller_shaft"] = a.add(rex_shaft_part(180, revision), _place(R_X, -90, py, pz + INTAKE_ARM_R), intake)
    roller = PartDef(
        id="intake-roller",
        name="Intake Roller",
        bodies=[BodyDef(name="Body1", material="TPU 95A", solid=cut(cyl_x(-80, 80, py, pz + INTAKE_ARM_R, 25.0), cyl_x(-81, 81, py, pz + INTAKE_ARM_R, SHAFT_R)))],
    )
    h["intake_roller"] = a.add(roller, None, intake)
    core_hex = core_hex_part()
    core_rot = _rot((0, 1, 0), (0, 0, 1), (1, 0, 0))
    h["intake_motor"] = a.add(core_hex, _place(core_rot, -102, py, pz), intake)

    # ---- transfer
    transfer = a.container("transfer", "Transfer")
    plate = PartDef(
        id="transfer-side-plate",
        name="Transfer Side Plate",
        bodies=[
            BodyDef(
                name="Body1",
                material="Aluminum 6061",
                solid=cut(box((0, -80, 16), (6, 60, DECK_Z0)), *[cyl_x(-1, 7, y, z, 7.0) for y, z in (SHAFT_A, SHAFT_B, SHAFT_C)]),
            )
        ],
    )
    h["plate_l"] = a.add(plate, tf.translation(-PLATE_X_OUT, 0, 0), transfer)
    h["plate_r"] = a.add(plate, tf.translation(PLATE_X_IN, 0, 0), transfer)
    hub = PartDef(
        id="whip-hub",
        name="Whip Hub",
        bodies=[BodyDef(name="Body1", material="PLA", solid=cut(cyl_z(-HUB_HALF, HUB_HALF, 0, 0, HUB_R),
                                                                  rex_section(-HUB_HALF - 1, HUB_HALF + 1) if rev2 else cyl_z(-HUB_HALF - 1, HUB_HALF + 1, 0, 0, SHAFT_R)))],
    )
    if rev2:
        hub = hub.model_copy(update={"id": "whip-hub-rex"})
    whip_long = PartDef(
        id="whip-long",
        name=f"Surgical Tubing Whip ({WHIP_LONG:g}mm)",
        bodies=[BodyDef(name="Body1", material="Latex Rubber", solid=cyl_z(0, WHIP_LONG, 0, 0, WHIP_R))],
    )
    whip_short = PartDef(
        id="whip-short",
        name=f"Surgical Tubing Whip ({WHIP_SHORT:g}mm)",
        bodies=[BodyDef(name="Body1", material="Latex Rubber", solid=cyl_z(0, WHIP_SHORT, 0, 0, WHIP_R))],
    )
    whip_trimmed = PartDef(
        id="whip-trimmed",
        name=f"Surgical Tubing Whip ({WHIP_TRIMMED:g}mm)",
        bodies=[BodyDef(name="Body1", material="Latex Rubber", solid=cyl_z(0, WHIP_TRIMMED, 0, 0, WHIP_R))],
    )
    pulley = pulley_part(rex_bore=rev2, flanged=rev3 and "parts_mismatch" not in F)
    pulley_x = PULLEY_X_R2 if rev2 else PULLEY_X
    up_y = _rot((1, 0, 0), (0, 0, -1), (0, 1, 0))  # part z -> +y
    down_y = _rot((1, 0, 0), (0, 0, 1), (0, -1, 0))  # part z -> -y
    slots = {"A": (-30.0, 6.0), "B": (-18.0, 18.0), "C": (-6.0, 30.0)}
    centres = {"A": SHAFT_A, "B": SHAFT_B, "C": SHAFT_C}
    rotor_groups = {}
    for s in "ABC":
        y, z = centres[s]
        length = 100.0 if s == "C" else 120.0
        shaft_z = z + (SHAFT_B_OFFSET if (s == "B" and "shaft_off_bearing" in F) else 0.0)
        shaft_part = rex_hex_shaft_part(length, revision) if rev2 else rex_shaft_part(length, revision)
        members = [a.add(shaft_part, _place(R_X, -PLATE_X_OUT, y, shaft_z), transfer)]
        h[f"shaft_{s}"] = members[0]
        a.add(brg, _place(rot_in_r, PLATE_X_IN, y, z), transfer)
        a.add(brg, _place(rot_in_l, -PLATE_X_IN, y, z), transfer)
        members.append(a.add(hub, _place(R_X, 0, y, z), transfer))
        h[f"hub_{s}"] = members[-1]
        if s == "C":
            wpart = whip_long if "whip_through_tiles" in F else whip_short
        else:
            wpart = whip_trimmed if rev2 else whip_long
        x1, x2 = slots[s]
        members.append(a.add(wpart, _place(up_y, x1, y + HUB_R, z), transfer))
        members.append(a.add(wpart, _place(down_y, x2, y - HUB_R, z), transfer))
        h[f"whips_{s}"] = ",".join(members[-2:])
        if s in "AB":
            members.append(a.add(pulley, _place(R_X, pulley_x, y, z), transfer))
            h[f"pulley_{s}"] = members[-1]
        rotor_groups[s] = members
    h["belt"] = a.add(belt_part(revision), tf.translation(pulley_x, (SHAFT_A[0] + SHAFT_B[0]) / 2, SHAFT_A[1]), transfer)
    belt_top = SHAFT_A[1] + PULLEY_R + BELT_T
    brace_gap = BRACE_GAP_FAULT if "belt_near_channel" in F else BRACE_GAP_CLEAN
    brace_rot = _rot((0, 1, 0), (-1, 0, 0), (0, 0, 1))
    h["brace"] = a.add(lowside_channel_part(3), _place(brace_rot, PLATE_X_OUT + 24, -10, belt_top + brace_gap), transfer)
    h["transfer_motor"] = a.add(core_hex, _place(core_rot, -PLATE_X_OUT, *SHAFT_A), transfer)

    # ---- turret (linked from its own document)
    turret = a.container("turret", "Turret", document="turret", linked=True)
    hood_len = HOOD_LEN_FAULT if "combined_pose_clash" in F else HOOD_LEN_CLEAN

    def tpart(pid, name, material, solid, n_bodies=1):
        bodies = [BodyDef(name=f"Body{i + 1}", material=material, solid=solid) for i in range(n_bodies)]
        return PartDef(id=pid, name=name, bodies=bodies, document="turret", linked=True)

    h["turret_ring"] = a.add(tpart("turret-bearing", "Turret Bearing Ring", "Aluminum 6061", cut(cyl_z(DECK_Z1, TURRET_AXIS_Z, 0, 0, 80), cyl_z(DECK_Z1 - 1, TURRET_AXIS_Z + 1, 0, 0, 60))), None, turret)
    h["turret_plate"] = a.add(tpart("turret-plate", "Turret Plate", "Aluminum 6061", cyl_z(TURRET_AXIS_Z, 137, 0, 0, 80)), None, turret)
    cover_mat = "Steel" if "default_material" in F else "PLA"
    h["turret_cover"] = a.add(tpart("turret-cover", "Turret Cover", cover_mat, cut(cyl_z(137, HOOD_Z0, 0, 0, 80), cyl_z(136, HOOD_Z0 - 2, 0, 0, 78))), None, turret, hidden=True)
    h["hood"] = a.add(
        tpart("shooter-hood", "Shooter Hood", "PETG", box((-HOOD_HALF_W, -hood_len, HOOD_Z0), (HOOD_HALF_W, 0, HOOD_Z1)), 2 if "duplicate_body" in F else 1), None, turret
    )
    fy, fz = FLYWHEEL_AXIS
    fmount = tpart("flywheel-mount", "Flywheel Mount", "Aluminum 6061", cut(box((0, -60, HOOD_Z1), (6, -20, 300)), cyl_x(-1, 7, fy, fz, SHAFT_R)))
    fm1 = a.add(fmount, tf.translation(-21, 0, 0), turret)
    fm2 = a.add(fmount, tf.translation(15, 0, 0), turret)
    # Everything inside a linked sub-assembly belongs to the linked document, so the turret's shaft
    # and motor are that document's own components (Fusion keeps them apart from the root's motors).
    turret_shaft = rex_shaft_part(48, revision).model_copy(update={"document": "turret", "linked": True})
    h["flywheel_shaft"] = a.add(turret_shaft, _place(R_X, -24, fy, fz), turret)
    h["flywheel"] = a.add(tpart("flywheel", "Flywheel", "Aluminum 6061", cut(cyl_x(-10, 10, fy, fz, 30.0), cyl_x(-11, 11, fy, fz, SHAFT_R))), None, turret)
    turret_rot = _rot((1, 0, 0), (0, 0, 1), (0, -1, 0))  # shaft toward -y
    raise_mm = MOTOR_RAISE_FAULT if "floating_part" in F else 0.0
    turret_motor = motor19.model_copy(update={"id": "motor-5203-0019-turret", "document": "turret", "linked": True})
    h["turret_motor"] = a.add(turret_motor, _place(turret_rot, -120, TURRET_MOTOR_FACE_Y, TURRET_MOTOR_Z + raise_mm), turret)

    # ---- lift
    lift = a.container("lift", "Lift")
    rail_len = GORAIL_LEN_FAULT if "starting_size" in F else GORAIL_LEN_CLEAN
    gr = gorail_part(rail_len, revision)
    h["gorail_l"] = a.add(gr, tf.translation(-GORAIL_X, GORAIL_Y, GORAIL_Z0), lift)
    h["gorail_r"] = a.add(gr, tf.translation(GORAIL_X, GORAIL_Y, GORAIL_Z0), lift)
    carriage = PartDef(id="lift-carriage", name="Lift Carriage", bodies=[BodyDef(name="Body1", material="Aluminum 6061", solid=box(*CARRIAGE))])
    h["carriage"] = a.add(carriage, None, lift)
    top = GORAIL_Z0 + rail_len
    top_block = PartDef(id="lift-top-block", name="Lift Top Block", bodies=[BodyDef(name="Body1", material="PETG", solid=box((-112, 120, 0), (112, 144, TOP_BLOCK_T)))])
    h["top_block"] = a.add(top_block, tf.translation(0, 0, top), lift)
    motor05 = yellow_jacket_part("0005")
    lift_rot = _rot((0, 1, 0), (0, 0, -1), (-1, 0, 0))  # shaft toward -x
    motor_z = 74.5 + 18.75
    h["lift_motor"] = a.add(motor05, _place(lift_rot, 25, CROSS_Y, motor_z), lift)
    if "motor_count" in F:
        lift_rot2 = _rot((0, 1, 0), (0, 0, 1), (1, 0, 0))
        h["lift_motor_2"] = a.add(motor05, _place(lift_rot2, -25, CROSS_Y, motor_z), lift)

    # ---- joints
    joints: list[Joint] = []
    for label, mod in module_names.items():
        y = -WHEEL_Y if label in ("FR", "FL") else WHEEL_Y
        x = wheel_x0 + wheel_w / 2
        x = -x if label in ("FL", "BL") else x
        joints.append(_revolute(f"Drive {label}", h[f"wheel_{label}"], h[f"motor_{label}"], (1.0, 0.0, 0.0), (x, y, AXLE_Z), 0.0, 360.0))
        joints.append(_rigid(f"Drive {label} Motor Mount", h[f"motor_{label}"], h["rail_r"] if label in ("FR", "BR") else h["rail_l"]))
    lo_in, hi_in = (0.0, 0.0) if "pose_not_modelled" in F else (0.0, INTAKE_LIMIT_DEG)
    joints.append(_revolute("Intake Pivot", h["intake_pivot_shaft"], h["intake_mount_l"], (1.0, 0.0, 0.0), (0.0, py, pz), lo_in, hi_in))
    for s in "ABC":
        y, z = centres[s]
        joints.append(_revolute(f"Transfer {s}", h[f"shaft_{s}"], h["plate_r"], (1.0, 0.0, 0.0), (0.0, y, z), 0.0, 360.0))
    t_lo, t_hi = (None, None) if "joint_no_limits" in F else (-180.0, 180.0)
    joints.append(_revolute("Turret", h["turret_plate"], h["turret_ring"], (0.0, 0.0, 1.0), (0.0, 0.0, TURRET_AXIS_Z), t_lo, t_hi))
    joints.append(_revolute("Flywheel", h["flywheel"], h["flywheel_shaft"], (1.0, 0.0, 0.0), (0.0, fy, fz), 0.0, 360.0))
    joints.append(
        Joint(name="Lift", type="slider", occurrence_one=h["carriage"], occurrence_two=h["gorail_l"], dofs=[_slide_dof((0.0, 0.0, 1.0), 0.0, LIFT_LIMIT_MM)])
    )
    joints += [
        _rigid("Deck to Frame", h["deck"], h["cross_front"]),
        _rigid("Intake Mount L to Deck", h["intake_mount_l"], h["deck"]),
        _rigid("Intake Mount R to Deck", h["intake_mount_r"], h["deck"]),
        _rigid("Transfer Plate R to Deck", h["plate_r"], h["deck"]),
        # The linked turret is held to the deck by an as-built joint: its ring cannot take new
        # joint geometry from this document, as in a real assembly that links a module.
        _rigid("Turret Ring to Deck", h["turret_ring"], h["deck"]).model_copy(update={"as_built": True}),
        _rigid("Lift Rail L to Frame", h["gorail_l"], h["cross_back"]),
        _rigid("Lift Rail R to Frame", h["gorail_r"], h["cross_back"]),
    ]
    joints = _as_built_where_needed(joints, a.occ)
    groups = [
        RigidGroup(name="Chassis Frame", occurrences=[h["rail_l"], h["rail_r"], h["cross_front"], h["cross_back"], *cross_screws]),
        RigidGroup(name="Intake Moving", occurrences=[h["intake_pivot_shaft"], h["intake_arm_l"], h["intake_arm_r"], h["intake_roller_shaft"], h["intake_roller"]]),
        RigidGroup(name="Turret Top", occurrences=[h["turret_plate"], h["turret_cover"], h["hood"], fm1, fm2, h["flywheel_shaft"]]),
    ] + [RigidGroup(name=f"Transfer Rotor {s}", occurrences=rotor_groups[s]) for s in "ABC"]

    # ---- notes
    width_claim = 146.0 if "stale_note" in F else 2 * PLATE_X_IN
    note_text = (
        "# Team notes\n\n"
        "Written by the team over the season. Some of it may be out of date.\n\n"
        "## Transfer\n\n"
        f"- The transfer channel is about {width_claim:g} mm wide between the side plates.\n"
        "- Three shafts (A, B, C) with surgical tubing whips; A and B are joined by a 56T HTD belt.\n\n"
        "## Intake\n\n"
        "- The intake is lowered to collect and raised to fit the starting cube.\n\n"
        "## Rules we agreed\n\n"
        "- 8 motors allowed by our reading of the manual (check the current manual).\n"
        "- The robot must fit the 18 in starting cube with the lift down and the intake up.\n"
    )
    notes = [
        NoteDef(
            id="team-notes",
            file="robot-notes.md",
            title="Team notes",
            author="team",
            written_at="2026-10-02",
            text=note_text,
            claims=[
                Claim(
                    id="transfer-width",
                    text=f"The transfer channel is about {width_claim:g} mm wide between the side plates.",
                    quantity="width",
                    value_mm=width_claim,
                    refers_to=[h["plate_l"], h["plate_r"]],
                    how_to_measure="x distance between the inner faces of the two Transfer Side Plates",
                )
            ],
        )
    ]

    docs = [
        SourceDocument(key="root", name="jig-test-robot", version=42, saved_at="2026-12-01T10:00:00Z", fusion_id=None, is_root=True),
        SourceDocument(key="turret", name="Turret", version=7, saved_at="2026-11-20T18:30:00Z", fusion_id=None, is_root=False),
    ]
    # named poses the team gives (team.json): the starting configuration is the saved pose (lift
    # down, intake up); the intake's deployed angle only where the CAD lets the intake move
    poses = []
    if rev2:
        poses.append(NamedPose(name="Starting", kind="starting", values={"Lift": 0.0, "Intake Pivot": 0.0},
                               description="lift down, intake up: the 18 in starting cube", source="team"))
        poses.append(NamedPose(name="Lift up", kind="deployed", values={"Lift": LIFT_LIMIT_MM}, source="team"))
        if "pose_not_modelled" not in F:
            poses.append(NamedPose(name="Intake deployed", kind="deployed", values={"Intake Pivot": INTAKE_LIMIT_DEG}, source="team"))
    robot = RobotDef(
        name=ROBOT_NAME,
        poses=poses,
        documents=docs,
        default_material="Steel",
        materials=MATERIALS,
        parts=list(a.parts.values()),
        occurrences=a.occ,
        joints=joints,
        rigid_groups=groups,
        notes=notes,
    )
    truth = _ground_truth(F, h, robot, hood_len, rail_len, belt_top, revision)
    return robot, truth, h


# ---------------------------------------------------------------- ground truth


def whip_tile_numbers(shaft_z: float, tip_r: float, whip_r: float) -> dict:
    """Deepest point of a straight whip below z = 0 and the angle range (from straight down)
    where it is below the floor. The deepest point is the rim of the tip face."""
    R = math.hypot(tip_r, whip_r)
    phi = math.degrees(math.atan2(whip_r, tip_r))
    depth = R - shaft_z
    if depth <= 0:
        return {"max_depth_mm": 0.0, "half_angle_deg": 0.0, "deepest_at_deg_from_down": phi}
    half = phi + math.degrees(math.acos(shaft_z / R))
    return {"max_depth_mm": depth, "half_angle_deg": half, "deepest_at_deg_from_down": phi}


def hood_reach_angle(hood_len: float, half_w: float, y_face: float) -> float:
    """Half-width of the turret-angle range around 180 deg in which the hood (pointing -y at
    0 deg, turret axis at x = y = 0) reaches past the plane y = y_face."""
    R = math.hypot(hood_len, half_w)
    if R <= y_face:
        return 0.0
    phi = math.degrees(math.atan2(half_w, hood_len))
    return phi + math.degrees(math.acos(y_face / R))


def _ground_truth(F: set[str], h: dict, robot: RobotDef, hood_len: float, rail_len: float, belt_top: float, revision: int = REVISION) -> GroundTruth:
    faults: list[FaultTruth] = []
    if revision < 3:
        # Bought parts as revisions 1 and 2 draw them, whatever faults were asked for: the parts check
        # (added with revision 3) reports them, so they are part of these robots' truth.
        faults.append(FaultTruth(
            id="parts_mismatch", check="parts", title=FAULTS["parts_mismatch"],
            occurrences=[h["pulley_A"], h["pulley_B"]],
            expected={"flange_od_mm_published": 2 * PULLEY_FLANGE_R, "flange_od_mm_diff_mm": 2 * (PULLEY_R - PULLEY_FLANGE_R)},
            finding="The transfer pulleys are modelled 24 mm where 3417-4008-0016 is published at 28 mm (flange OD, -4 mm)."))
        faults.append(FaultTruth(
            id="wheel_width", check="parts", title="the wheels are drawn 38 mm wide; the 3614 Rhino wheel is 32 mm (revisions 1 and 2)",
            occurrences=[h[f"wheel_{k}"] for k in ("FR", "FL", "BR", "BL")],
            expected={"width_mm_published": WHEEL_W_R3, "width_mm_diff_mm": WHEEL_W - WHEEL_W_R3},
            finding="The wheels are modelled 38 mm wide where 3614-0014-0096 is published at 32 mm (+6 mm)."))
        faults.append(FaultTruth(
            id="parts_not_in_library", check="parts_unknown",
            title="goRAIL, belt and REX shaft part numbers goBILDA does not sell (revisions 1 and 2)",
            occurrences=[h["gorail_l"], h["gorail_r"], h["belt"], h["shaft_C"], h["intake_pivot_shaft"], h["intake_roller_shaft"]],
            expected={},
            finding="One unknown: part numbers not in the parts library, listed."))
    # the shaft's cross-section outside a bore that is 1.5 mm off its axis: an 8 mm round bore in
    # the bearings; in revision 2 the shaft is REX and so are the hub and pulley bores
    if revision >= 2:
        crescent = rex_outside_area(SHAFT_B_OFFSET, "round")
        crescent_rex = rex_outside_area(SHAFT_B_OFFSET, "rex")
    else:
        crescent = crescent_rex = math.pi * SHAFT_R**2 - lens_area(SHAFT_R, SHAFT_B_OFFSET)
    motors = [o.id for o in robot.occurrences if o.part.startswith("motor-")]
    if "shaft_off_bearing" in F:
        bearings_b = [o.id for o in robot.occurrences if o.part == "bearing-1611-rex" and abs(o.placement[11] - SHAFT_B[1]) < 1e-9 and abs(o.placement[7] - SHAFT_B[0]) < 1e-9]
        faults.append(
            FaultTruth(
                id="shaft_off_bearing",
                check="modelling_errors",
                title=FAULTS["shaft_off_bearing"],
                occurrences=[h["shaft_B"], *bearings_b, h["hub_B"], h["pulley_B"]],
                joints=["Transfer B"],
                expected={
                    "axis_offset_mm": SHAFT_B_OFFSET,
                    "axes_parallel": True,
                    "shaft_axis_yz_mm": [SHAFT_B[0], SHAFT_B[1] + SHAFT_B_OFFSET],
                    "bearing_axis_yz_mm": list(SHAFT_B),
                    "overlap_cross_section_mm2": crescent,
                    "overlap_cross_section_in_rex_bore_mm2": crescent_rex,
                    "overlap_volume_per_bearing_mm3": 5.0 * crescent,
                    "overlap_volume_hub_mm3": 2 * HUB_HALF * crescent_rex,
                    "overlap_volume_pulley_mm3": 2 * PULLEY_HALF_W * crescent_rex,
                    "same_at_every_angle_of_joint": "Transfer B",
                    "min_clearance_to_side_plates_mm": 7.0 - SHAFT_R - SHAFT_B_OFFSET,
                },
                finding="Shaft B is not concentric with its two bearings: 1.5 mm off, overlapping both bearings, the hub and the pulley.",
            )
        )
    if "hidden_deck_hit" in F:
        c_lo, c_hi = CARRIAGE
        overlap_y = DECK_CUT_Y0_FAULT - c_lo[1]
        width = c_hi[0] - c_lo[0]
        start = DECK_Z0 - c_hi[2]
        end = DECK_Z1 - c_lo[2]
        faults.append(
            FaultTruth(
                id="hidden_deck_hit",
                check="motion_sweeps",
                title=FAULTS["hidden_deck_hit"],
                occurrences=[h["carriage"], h["deck"]],
                joints=["Lift"],
                expected={
                    "deck_hidden": True,
                    "saved_pose_gap_mm": start,
                    "clash_from_mm": start,
                    "clash_to_mm": end,
                    "full_overlap_from_mm": start + (DECK_Z1 - DECK_Z0),
                    "full_overlap_to_mm": end - (DECK_Z1 - DECK_Z0),
                    "overlap_depth_y_mm": overlap_y,
                    "max_overlap_volume_mm3": overlap_y * width * (DECK_Z1 - DECK_Z0),
                    "deck_cutout_edge_y_mm": DECK_CUT_Y0_FAULT,
                    "carriage_front_face_y_mm": c_lo[1],
                },
                finding="Raising the lift drives the carriage into the hidden deck: 4 mm of overlap in y between lift 4 and 47 mm.",
            )
        )
    if "belt_near_channel" in F:
        faults.append(
            FaultTruth(
                id="belt_near_channel",
                check="clearance_floor",
                title=FAULTS["belt_near_channel"],
                occurrences=[h["belt"], h["brace"]],
                expected={
                    "clearance_mm": BRACE_GAP_FAULT,
                    "floor_mm": RULES["clearance_floor_mm"],
                    "belt_run": "upper",
                    "belt_outer_surface_z_mm": belt_top,
                    "channel_underside_z_mm": belt_top + BRACE_GAP_FAULT,
                    "lower_run_clearance_to_nearest_part_more_than_mm": 5.0,
                },
                finding="The belt's upper run passes 1.0 mm under the low-side channel brace, below the 3 mm floor.",
            )
        )
    if "whip_through_tiles" in F:
        w = whip_tile_numbers(SHAFT_C[1], HUB_R + WHIP_LONG, WHIP_R)
        whips = h["whips_C"].split(",")
        faults.append(
            FaultTruth(
                id="whip_through_tiles",
                check="motion_sweeps",
                title=FAULTS["whip_through_tiles"],
                occurrences=[*whips, *(f"Field Tile (24 in):{i}" for i in (1, 2, 3, 4))],
                joints=["Transfer C"],
                expected={
                    "max_depth_into_tiles_mm": w["max_depth_mm"],
                    "deepest_at_whip_angle_from_down_deg": w["deepest_at_deg_from_down"],
                    "in_tiles_while_within_deg_of_down": w["half_angle_deg"],
                    "joint_ranges_deg": {
                        whips[0]: [270.0 - w["half_angle_deg"], 270.0 + w["half_angle_deg"]],
                        whips[1]: [90.0 - w["half_angle_deg"], 90.0 + w["half_angle_deg"]],
                    },
                    "deepest_joint_values_deg": {
                        whips[0]: [270.0 - w["deepest_at_deg_from_down"], 270.0 + w["deepest_at_deg_from_down"]],
                        whips[1]: [90.0 - w["deepest_at_deg_from_down"], 90.0 + w["deepest_at_deg_from_down"]],
                    },
                    "deepest_in_tile": {whips[0]: "Field Tile (24 in):1", whips[1]: "Field Tile (24 in):3"},
                    "also_enters_tile": {whips[0]: "Field Tile (24 in):2", whips[1]: "Field Tile (24 in):4"},
                    "saved_pose_clear": True,
                    "tile_tag": "field",
                },
                finding="The long whips on shaft C dig 9.11 mm into the field tiles each turn (within 41.1 deg of straight down).",
            )
        )
    if "motor_count" in F:
        faults.append(
            FaultTruth(
                id="motor_count",
                check="rules",
                title=FAULTS["motor_count"],
                occurrences=motors,
                expected={"motor_count": len(motors), "motors_max": RULES["motors_max"], "over_by": len(motors) - RULES["motors_max"]},
                finding=f"{len(motors)} motors against a limit of 8.",
            )
        )
    size_h = GORAIL_Z0 + rail_len + TOP_BLOCK_T
    size_x = 2 * (WHEEL_X0 + WHEEL_W)
    size_y = CROSS_Y + 24 - (INTAKE_PIVOT[0] - 25.0)
    if "starting_size" in F:
        faults.append(
            FaultTruth(
                id="starting_size",
                check="rules",
                title=FAULTS["starting_size"],
                occurrences=[h["top_block"], h["gorail_l"], h["gorail_r"]],
                expected={
                    "size_x_mm": size_x,
                    "size_y_mm": size_y,
                    "size_z_mm": size_h,
                    "limit_mm": RULES["starting_size_mm"],
                    "over_axis": "z",
                    "over_by_mm": size_h - RULES["starting_size_mm"],
                    "measured_in": "saved pose (lift down, intake up), hidden parts included, field excluded",
                },
                finding="Starting height is 458.0 mm against 457.2 mm: 0.8 mm over, at the lift top block.",
            )
        )
    if "stale_note" in F:
        faults.append(
            FaultTruth(
                id="stale_note",
                check="notes",
                title=FAULTS["stale_note"],
                occurrences=[h["plate_l"], h["plate_r"]],
                expected={"note_value_mm": 146.0, "cad_value_mm": 2 * PLATE_X_IN, "difference_mm": 146.0 - 2 * PLATE_X_IN, "claim": "transfer-width"},
                finding="The team notes say the transfer is about 146 mm wide; the CAD has 88.0 mm between the side plates.",
            )
        )
    if "joint_no_limits" in F:
        faults.append(
            FaultTruth(
                id="joint_no_limits",
                check="unknowns",
                title=FAULTS["joint_no_limits"],
                joints=["Turret"],
                expected={"joint": "Turret", "limits": "none"},
                finding="The Turret joint has no limits; its real range is unknown, so sweeps must cover a full turn.",
            )
        )
    if "pose_not_modelled" in F:
        faults.append(
            FaultTruth(
                id="pose_not_modelled",
                check="unknowns",
                title=FAULTS["pose_not_modelled"],
                joints=["Intake Pivot"],
                occurrences=[h["intake_roller"], h["intake_arm_l"], h["intake_arm_r"]],
                expected={"joint": "Intake Pivot", "min_deg": 0.0, "max_deg": 0.0, "note_says": "the intake is lowered to collect", "deployed_angle": "unknown"},
                finding="The intake can only sit at 0 deg in the CAD; the deployed (lowered) angle is not modelled, so its clearances are unknown.",
            )
        )
    if "default_material" in F:
        faults.append(
            FaultTruth(
                id="default_material",
                check="modelling_errors",
                title=FAULTS["default_material"],
                occurrences=[h["turret_cover"]],
                expected={"material": "Steel", "default_material": "Steel", "component": "turret-cover"},
                finding="The turret cover has the design's default material (Steel); its mass is wrong by a factor of about 6.",
            )
        )
    if "duplicate_body" in F:
        faults.append(
            FaultTruth(
                id="duplicate_body",
                check="modelling_errors",
                title=FAULTS["duplicate_body"],
                occurrences=[h["hood"]],
                expected={"component": "shooter-hood", "body_count": 2, "overlap_volume_mm3": 2 * HOOD_HALF_W * hood_len * (HOOD_Z1 - HOOD_Z0)},
                finding="The shooter hood has two identical bodies in the same place; one is a duplicate and doubles its mass.",
            )
        )
    if "floating_part" in F:
        faults.append(
            FaultTruth(
                id="floating_part",
                check="modelling_errors",
                title=FAULTS["floating_part"],
                occurrences=[h["turret_motor"]],
                expected={"gap_mm": MOTOR_RAISE_FAULT, "nearest": h["deck"], "touches": []},
                finding="The turret motor touches nothing: it floats 2.0 mm above the deck it should sit on.",
            )
        )
    if "combined_pose_clash" in F:
        half = hood_reach_angle(hood_len, HOOD_HALF_W, CARRIAGE[0][1])
        lo_s = HOOD_Z0 - CARRIAGE[1][2]
        hi_s = HOOD_Z1 - CARRIAGE[0][2]
        depth = hood_len - CARRIAGE[0][1]
        faults.append(
            FaultTruth(
                id="combined_pose_clash",
                check="combined_poses",
                title=FAULTS["combined_pose_clash"],
                occurrences=[h["hood"], h["carriage"]],
                joints=["Turret", "Lift"],
                expected={
                    "worst_pose": {"Turret": 180.0, "Lift": (lo_s + hi_s) / 2},
                    "overlap_depth_y_mm": depth,
                    "max_overlap_volume_mm3": depth * 2 * HOOD_HALF_W * (HOOD_Z1 - HOOD_Z0),
                    "max_overlap_lift_range_mm": [lo_s + (HOOD_Z1 - HOOD_Z0), hi_s - (HOOD_Z1 - HOOD_Z0)],
                    "clash_lift_range_mm": [lo_s, hi_s],
                    "clash_turret_range_deg": [180.0 - half, 180.0 + half],
                    "turret_alone_clear": True,
                    "lift_alone_clear": True,
                },
                finding="Turret at 180 deg with the lift between 83 and 153 mm puts the shooter hood 10 mm into the lift carriage; each alone is clear.",
            )
        )
    if "parts_mismatch" in F:
        faults.append(
            FaultTruth(
                id="parts_mismatch",
                check="parts",
                title=FAULTS["parts_mismatch"],
                occurrences=[h["pulley_A"], h["pulley_B"]],
                expected={"flange_od_mm_published": 2 * PULLEY_FLANGE_R, "flange_od_mm_diff_mm": 2 * (PULLEY_R - PULLEY_FLANGE_R)},
                finding="The transfer pulleys are modelled 24 mm where 3417-4008-0016 is published at 28 mm (flange OD, -4 mm).",
            )
        )
    contacts = [
        ContactRule(kind="screw_in_hole", description="M4 screw shanks (4 mm) in 4 mm grid holes and motor face holes; heads seated on faces", examples=[[o.id, h["rail_r"]] for o in robot.occurrences if o.parent and o.parent == "Drive Module FR:1" and o.part == "screw-m4x8"][:1]),
        ContactRule(kind="shaft_in_bearing", description="8 mm shafts in 8 mm bearing bores (a REX shaft's round corners on the bore); 14 mm bearing bodies in 14 mm plate bores; flanges on plate faces", examples=[[h["shaft_A"], h["plate_r"]], [h["intake_pivot_shaft"], h["intake_mount_r"]]]),
        ContactRule(kind="shaft_through_bearing_bore", description="a shaft passes through the 14 mm plate bore that holds its bearing with 3.0 mm radial clearance (the bearing fills the gap)", examples=[[h["shaft_A"], h["plate_l"]], [h["intake_pivot_shaft"], h["intake_mount_l"]]]),
        ContactRule(kind="shaft_on_motor", description="a driven shaft's end face against its motor's output face", examples=[[h["shaft_A"], h["transfer_motor"]], [h["intake_pivot_shaft"], h["intake_motor"]]]),
        ContactRule(kind="shaft_in_bore", description="shafts through hubs, pulleys, arms, the roller, the flywheel and wheel bores (REX shafts in REX bores in revision 2)", examples=[[h["shaft_A"], h["hub_A"]], [h["flywheel_shaft"], h["flywheel"]]]),
        ContactRule(kind="belt_on_pulley", description="the belt's inner surface sits on both pulleys", examples=[[h["belt"], h["pulley_A"]], [h["belt"], h["pulley_B"]]]),
        ContactRule(kind="wheel_on_floor", description="drive wheels touch the field tiles (tangent)", examples=[[h["wheel_FR"], "Field Tile (24 in):3"]]),
        ContactRule(kind="sliding", description="the lift carriage slides on the front faces of the goRAILs", examples=[[h["carriage"], h["gorail_l"]]]),
        ContactRule(kind="seated", description="plates, rings and motors resting on or bolted face to face with their mounts (deck, channels, plates)", examples=[[h["turret_ring"], h["deck"]], [h["transfer_motor"], h["plate_l"]]]),
        ContactRule(kind="whip_in_hub", description="whip ends touch the hub surface", examples=[[h["whips_A"].split(",")[0], h["hub_A"]]]),
    ]
    ab_tip = HUB_R + (WHIP_TRIMMED if revision >= 2 else WHIP_LONG)
    whip_to_deck = DECK_Z0 - SHAFT_A[1] - math.hypot(ab_tip, WHIP_R)
    clean = {
        "overlaps_in_saved_pose": "none (only contacts listed in intended_contacts)",
        "moving_clearance_floor_mm": RULES["clearance_floor_mm"],
        "moving_clearance_preferred_mm": RULES["clearance_preferred_mm"],
        # each whip on shafts A and B: its flat end's corner, sqrt(tip^2 + r^2) from the shaft,
        # passes under the hidden deck (revision 1: 4.89 mm, under the preferred 5 mm)
        "whip_ab_corner_to_deck_mm": whip_to_deck,
        "min_moving_clearance_mm_at_least": min(5.0, round(whip_to_deck, 6)),
        # revisions 1 and 2 have two bought parts at a size the vendor does not publish: pulley and wheel
        "findings_expected": (0 if whip_to_deck >= RULES["clearance_preferred_mm"] else 2) + (0 if revision >= 3 else 2),
        "min_moving_clearance_excludes": "intended contacts, and shafts 3.0 mm inside the plate bores that hold their bearings",
        "motor_count": 8,
        "size_mm": [size_x, size_y, GORAIL_Z0 + GORAIL_LEN_CLEAN + TOP_BLOCK_T],
        "joints_all_limited": True,
        "note_width_mm": 2 * PLATE_X_IN,
    }
    variant = "faulty" if F == set(FAULTS) else ("clean" if not F else "custom")
    return GroundTruth(
        robot=ROBOT_NAME,
        revision=revision,
        variant=variant,
        faults_enabled=sorted(F),
        faults=faults,
        rules=RULES,
        intended_contacts=contacts,
        clean_claims=clean,
        notes=[
            "Distances and volumes are exact for the stored geometry (closed form; checked against OpenCascade in tests).",
            "Occurrences tagged 'field' (tiles) and 'reference' (scale filler) are not part of the robot.",
            "Spinning joints (wheels, transfer shafts, flywheel) have limits 0..360 deg so that 'no limits' marks only the planted fault.",
        ],
    )
