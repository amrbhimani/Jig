"""A second, hand-built test assembly for the audit: a bench arm, unlike the test robot in names,
shapes and layout, with four planted faults of four kinds. Every expected number is worked out
here in closed form from the dimensions below, not by running the audit.

    floor mat (field)  600 x 600 x 12, top at z = 0
    base slab          200 x 200 x 10 on the mat, grounded
    mast               cylinder r 8 on the base, z 10..160, on the swing axis
    swing arm          box x 8..158, y -6..6, z 100..110, turns about z through the origin,
                       -120..120 deg; its inner face touches the mast
    stop pillar        box x 100..120, y 40..60, z 10..115 on the base
    gears              20T and 40T, module 1, tip cylinders r 11 and r 21, z 10..18 on the base

Faults:
    interference   camera block sunk 5 mm into the base slab (30 x 30 x 5 = 4500 mm³)
    motion         the swing arm hits the stop pillar between two angles (below)
    drivetrain     the gears are 32.8 mm apart; module 1, 20T + 40T mesh at 30 mm
    modelling      a cable clip hangs 2 mm above the base, touching nothing
"""

from __future__ import annotations

import math
from pathlib import Path

import numpy as np

from jig.snapshot import transforms as tf
from jig.snapshot.models import Joint, NamedPose, RotateDof, SourceDocument
from jig.testrobot.definition import (
    BodyDef,
    FaultTruth,
    GroundTruth,
    MaterialDef,
    OccurrenceDef,
    PartDef,
    RobotDef,
)
from jig.testrobot.recipes import box, cyl_z

ALU = "Aluminium 5052"
ACETAL = "Acetal"
GEAR_CENTRE_MM = 32.8
CLIP_GAP_MM = 2.0
SINK_MM = 5.0

ARM_HALF_WIDTH = 6.0
PILLAR = ((100.0, 40.0), (120.0, 60.0))  # x, y corners


def arm_clash_range_deg() -> tuple[float, float]:
    """The arm is a slab |p . n| <= 6 (n normal to the arm in the turning plane), out to radius
    158, which is past every pillar corner (largest radius 134.2), so the arm's tip corners never
    meet the pillar: contact starts when the first pillar corner reaches the arm's leading face and
    ends when the last corner leaves its trailing face. A corner at radius r, angle phi touches a
    face at theta = phi -+ asin(6 / r)."""
    (x0, y0), (x1, y1) = PILLAR
    corners = [(x0, y0), (x1, y0), (x0, y1), (x1, y1)]
    starts, ends = [], []
    for x, y in corners:
        r, phi = math.hypot(x, y), math.degrees(math.atan2(y, x))
        a = math.degrees(math.asin(ARM_HALF_WIDTH / r))
        starts.append(phi - a)
        ends.append(phi + a)
    return min(starts), max(ends)


def _occ(oid, part, m=None, **kw) -> OccurrenceDef:
    return OccurrenceDef(id=oid, name=oid, part=part, placement=tf.to_flat(np.eye(4) if m is None else m), **kw)


def make_assembly() -> tuple[RobotDef, GroundTruth]:
    def part(pid, name, solid, material=ALU):
        return PartDef(id=pid, name=name, bodies=[BodyDef(name="Body1", material=material, solid=solid)])

    (px0, py0), (px1, py1) = PILLAR
    parts = [
        part("mat", "Floor Mat", box((-300, -300, -12), (300, 300, 0)), ACETAL),
        part("slab", "Base Slab", box((-100, -100, 0), (100, 100, 10))),
        part("mast", "Mast", cyl_z(10, 160, 0, 0, 8)),
        part("arm", "Swing Arm", box((8, -ARM_HALF_WIDTH, 100), (158, ARM_HALF_WIDTH, 110))),
        part("pillar", "Stop Pillar", box((px0, py0, 10), (px1, py1, 115))),
        part("camera", "Camera Block", box((60, -90, 10 - SINK_MM), (90, -60, 40)), ACETAL),
        part("g20", "Spur Gear 20T Mod1", cyl_z(10, 18, 0, 0, 11), ACETAL),
        part("g40", "Spur Gear 40T Mod1", cyl_z(10, 18, 0, 0, 21), ACETAL),
        part("clip", "Cable Clip", box((-90, -90, 10 + CLIP_GAP_MM), (-80, -80, 16)), ACETAL),
    ]
    occs = [
        _occ("Floor Mat:1", "mat", tags=["field"]),
        _occ("Base Slab:1", "slab", grounded=True),
        _occ("Mast:1", "mast"),
        _occ("Swing Arm:1", "arm"),
        _occ("Stop Pillar:1", "pillar"),
        _occ("Camera Block:1", "camera"),
        _occ("Spur Gear 20T Mod1:1", "g20", tf.translation(-60, 50, 0)),
        _occ("Spur Gear 40T Mod1:1", "g40", tf.translation(-60 + GEAR_CENTRE_MM, 50, 0)),
        _occ("Cable Clip:1", "clip"),
    ]
    joints = [
        Joint(name="Swing", type="revolute", occurrence_one="Swing Arm:1", occurrence_two="Mast:1",
              dofs=[RotateDof(axis=(0, 0, 1), origin_mm=(0, 0, 0), value_deg=0.0, min_deg=-120.0, max_deg=120.0, limits="both")]),
        Joint(name="Mast on Slab", type="rigid", occurrence_one="Mast:1", occurrence_two="Base Slab:1"),
        Joint(name="Pillar on Slab", type="rigid", occurrence_one="Stop Pillar:1", occurrence_two="Base Slab:1"),
    ]
    robot = RobotDef(
        name="bench-arm",
        documents=[SourceDocument(key="root", name="bench-arm", version=3, saved_at="2026-12-10T09:00:00Z", is_root=True)],
        default_material="Steel",
        materials=[MaterialDef(name=ALU, density_g_per_cm3=2.68), MaterialDef(name=ACETAL, density_g_per_cm3=1.41), MaterialDef(name="Steel", density_g_per_cm3=7.85)],
        parts=parts,
        occurrences=occs,
        joints=joints,
        poses=[NamedPose(name="Start", kind="starting", values={"Swing": 0.0}, source="team")],
    )
    lo, hi = arm_clash_range_deg()
    faults = [
        FaultTruth(id="camera_sunk", check="interference", title="Camera block sunk into the base slab",
                   occurrences=["Camera Block:1", "Base Slab:1"],
                   expected={"overlap_volume_mm3": 30 * 30 * SINK_MM, "overlap_depth_mm": SINK_MM},
                   finding="The camera block overlaps the base slab by 4500 mm³, 5 mm deep."),
        FaultTruth(id="arm_hits_pillar", check="motion_sweeps", title="Swing arm hits the stop pillar",
                   occurrences=["Swing Arm:1", "Stop Pillar:1"], joints=["Swing"],
                   expected={"clash_from_deg": lo, "clash_to_deg": hi, "saved_pose_clearance_mm": py0 - ARM_HALF_WIDTH,
                             # the smallest clearing move: lift the arm (z 100..110) over the pillar top (z 115)
                             "overlap_depth_mm": 115.0 - 100.0},
                   finding=f"Turning Swing from {lo:.2f} to {hi:.2f} deg drives the arm through the pillar."),
        FaultTruth(id="gears_apart", check="drivetrain", title="Gears too far apart to mesh",
                   occurrences=["Spur Gear 20T Mod1:1", "Spur Gear 40T Mod1:1"],
                   expected={"centre_distance_mm": GEAR_CENTRE_MM, "centre_for_mesh_mm": 30.0, "centre_error_mm": GEAR_CENTRE_MM - 30.0, "module_mm": 1.0},
                   finding="20T and 40T module 1 gears 32.8 mm apart; they mesh at 30 mm."),
        FaultTruth(id="clip_floating", check="modelling_errors", title="Cable clip touches nothing",
                   occurrences=["Cable Clip:1"],
                   expected={"gap_mm": CLIP_GAP_MM},
                   finding="The cable clip floats 2 mm above the base slab."),
    ]
    truth = GroundTruth(robot="bench-arm", variant="custom", faults_enabled=[f.id for f in faults], faults=faults,
                        rules={}, intended_contacts=[], clean_claims={})
    return robot, truth


def write_assembly(out: Path) -> Path:
    """Write the snapshot to out/snapshot and the ground truth to out/ground-truth.json."""
    from jig.testrobot.write import write_robot

    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    robot, truth = make_assembly()
    write_robot(robot, out / "snapshot", imported_at="2026-12-15T00:00:00Z")
    (out / "ground-truth.json").write_text(truth.model_dump_json(indent=2), encoding="utf-8")
    return out
