"""Planted defects (G6): each is a small edit to an example brief or one of its part files.

Every defect names the example it starts from, the edits, the stage that must catch it, the
checks that must fail there, and the number the failing message must carry. The control is the
example with no edit; it must pass every stage.
"""

from __future__ import annotations

import json
import shutil
from dataclasses import dataclass, field
from pathlib import Path

EXAMPLES = Path(__file__).resolve().parents[2] / "examples" / "briefs"


@dataclass(frozen=True)
class Defect:
    name: str
    example: str
    what: str
    stage: str
    fails: tuple[str, ...]  # checks that must fail in that stage
    number: str  # text the first failing check's message must contain
    file_edits: dict = field(default_factory=dict)  # part file -> [(old, new)]
    brief_edit: object = None  # callable(raw) -> None
    new_files: dict = field(default_factory=dict)  # part file -> text (a new part)
    audit_only: bool = False  # only the real audit can catch it (sweeps, two joints, belt runs)


def _fin_longer(raw):
    part = next(p for p in raw["parts"] if p["id"] == "fin")
    part["params"]["fin_len"] = 44.5
    next(r for r in raw["requirements"] if r["id"] == "R1")["size_mm"] = [6, 3, 44.5]


def _fin_thinner(raw):
    """The planner thins the fin to 2 mm and updates its box; R11's load is unchanged."""
    next(p for p in raw["parts"] if p["id"] == "fin")["params"]["fin_t"] = 2
    next(r for r in raw["requirements"] if r["id"] == "R1")["size_mm"] = [6, 2, 36.5]


def _strip_longer(raw):
    part = next(p for p in raw["parts"] if p["id"] == "rail-cover-strip")
    part.setdefault("params", {})["strip_len"] = 257


RELIEF = """\
  - sketch: Relief profile
    on: Hub.top
    entities:
      - circle: {center: [0, 0], d: 10}
  - cut: Relief
    sketch: Relief profile
    distance: 11
"""

# A bumper on the turret cover, sticking out to 106 mm from the turret axis at z 167-175. With the
# lift down it passes 6.5 mm over the turret motor and 51 mm over the lift carriage; with the turret
# at 0 the lift carriage runs past it 186 mm away. Only with the turret near 180 deg AND the lift
# between 51 and 99 mm up does the carriage (y 100 to 120) meet it: 106 - 100 = 6 mm, 6.02 mm at
# its corners (sqrt(106^2 + 2^2) - 100). Pose samples of one joint at a time never see it.
BUMPER = """\
jig_part: 0
name: Turret bumper
description: Block on the turret cover. Part frame = robot frame at the saved pose, minus 167 mm in z.
material: bambu_petg_basic
params:
  - {name: reach, value: 106, unit: mm, comment: Outer face from the turret axis}
features:
  - sketch: Bumper profile
    plane: XY
    entities:
      - rect: {corner: [-2, -reach], size: [4, reach - 80]}
  - extrude: Bumper
    sketch: Bumper profile
    distance: 8
"""


def _add_bumper(raw):
    raw["parts"].append({"id": "bumper", "name": "Turret bumper", "file": "turret-bumper.yaml", "material": "bambu_petg_basic", "density_g_cm3": 1.27,
                         "print_orientation": {"bed_normal": [0, 0, -1], "source": "S3"},
                         "placement": {"matrix": [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 167, 0, 0, 0, 1], "attach_to": "Turret:1+Turret Cover:1", "source": "S1"}})
    next(r for r in raw["requirements"] if r["id"] == "R2")["parts"].append("bumper")


# A guard over the transfer belt: its underside 2 mm above the belt's upper run (the run's top is
# z 85.8: pulley axis z 70 + 15.8 mm to the belt's outside). The belt is not moved by any joint in
# the CAD, but its runs move; the audit measures each run against what is near it.
GUARD = """\
jig_part: 0
name: Belt guard
description: Plate over the transfer belt. Part frame = robot frame.
material: bambu_petg_basic
params:
  - {name: gap, value: 2, unit: mm, comment: Above the belt's upper run}
features:
  - sketch: Guard profile
    plane: XY
    entities:
      - rect: {corner: [56, -20], size: [10, 20]}
  - extrude: Guard
    sketch: Guard profile
    distance: 3
"""


def _add_guard(raw):
    raw["parts"].append({"id": "guard", "name": "Belt guard", "file": "belt-guard.yaml", "material": "bambu_petg_basic", "density_g_cm3": 1.27,
                         "print_orientation": {"bed_normal": [0, 0, -1], "source": "S3"},
                         "placement": {"matrix": [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 87.8, 0, 0, 0, 1],
                                       "attach_to": "Transfer:1+1121-0003-0096 Low-Side U-Channel (3 Hole, 96mm):1", "source": "S1"}})
    raw["requirements"].append({"id": "R12", "kind": "clearance", "min_mm": 3, "motions": [], "parts": ["guard"], "source": "S1",
                                "text": "The belt guard clears the belt's runs by 3 mm."})


def _screw_on_big_hole(raw):
    r9 = next(r for r in raw["requirements"] if r["id"] == "R9")
    h = next(h for h in r9["holes"] if h["name"] == "M4 front outer")
    h["part_point_mm"], h["robot_point_mm"] = [0, 0, 2], [144, 0, 71]


DEFECTS = [
    Defect("hole_off_grid", "rail-sensor-mount", "one base hole of the bracket 0.6 mm off the rail's 8 mm grid",
           "fit", ("R9", "style:sensor-bracket"), "0.60 mm",
           file_edits={"sensor-bracket.yaml": [("      - point: [grid, -grid]", "      - point: [8.6, -grid]")]}),
    Defect("fin_hits_deck", "transfer-fin", "fin 8 mm longer: its tip reaches into the deck at one shaft angle only",
           "fit", ("R2",), "2.00 mm deep", brief_edit=_fin_longer),
    Defect("hex_bore_thin", "transfer-fin", "hub relieved to a 4 mm long hex: too little engagement for the drive torque",
           "physics", ("R8",), "safety factor of 1.09",
           file_edits={"drive-hub.yaml": [("  - cut: Hex bore\n", RELIEF + "  - cut: Hex bore\n")]}),
    Defect("fin_too_thin", "transfer-fin", "fin thinned to 2 mm: its measured section cannot carry the 4 N jam load",
           "physics", ("R11",), "safety factor of 1.40", brief_edit=_fin_thinner),
    Defect("too_big_for_bed", "rail-sensor-mount", "cover strip 257 mm long on a 256 mm bed, layout fixed",
           "part", ("R14",), "1.00 mm", brief_edit=_strip_longer),
    Defect("param_not_driving", "rail-sensor-mount", "base holes drawn with a literal 4.4 instead of hole_d",
           "part", ("R4",), "hole_d",
           file_edits={"sensor-bracket.yaml": [("    d: hole_d\n", "    d: 4.4\n")]}),
    Defect("no_tool_access", "rail-sensor-mount", "gussets moved in line with the base screws",
           "fit", ("R10",), "0.0 mm from the head",
           file_edits={"sensor-bracket.yaml": [("      - rect: {corner: [-12, 12], size: [16, 4]}\n      - rect: {corner: [-12, -16], size: [16, 4]}",
                                                "      - rect: {corner: [-12, 10.5], size: [16, 4]}\n      - rect: {corner: [-12, -14.5], size: [16, 4]}")]}),
    Defect("interface_disagrees", "rail-sensor-mount", "one sensor plate hole at y -9.5 where the shared interface says -8",
           "fit", ("IF1",), "1.50 mm",
           file_edits={"sensor-plate.yaml": [("      - point: [-grid, 0]", "      - point: [-9.5, 0]")]}),
    Defect("screw_on_big_hole", "rail-sensor-mount", "one M4 base hole moved onto the rail's 14 mm centre hole: coaxial, but the screw falls through",
           "fit", ("R9",), "a 14.0 mm hole", brief_edit=_screw_on_big_hole,
           file_edits={"sensor-bracket.yaml": [("      - point: [grid, -grid]", "      - point: [0, 0]")]}),
    Defect("two_joint_clash", "transfer-fin", "a turret bumper clear of everything with one joint moving, into the lift carriage with turret and lift both moved",
           "fit", ("R2",), "each joint alone is clear", brief_edit=_add_bumper, new_files={"turret-bumper.yaml": BUMPER}, audit_only=True),
    Defect("near_belt_run", "transfer-fin", "a guard 2 mm above the transfer belt's upper run",
           "fit", ("R12",), "2.00 mm", brief_edit=_add_guard, new_files={"belt-guard.yaml": GUARD}, audit_only=True),
]

BY_NAME = {d.name: d for d in DEFECTS}


def make_case(example: str, dest: Path, defect: Defect | None = None) -> Path:
    """Copy an example into dest, plant the defect, and return the brief path (not frozen)."""
    src = EXAMPLES / example
    if dest.exists():
        shutil.rmtree(dest)
    shutil.copytree(src, dest, ignore=shutil.ignore_patterns("*.lock.json", "versions", "run*"))
    if defect is not None:
        for fname, text in defect.new_files.items():
            (dest / "parts" / fname).write_text(text, encoding="utf-8")
        for fname, edits in defect.file_edits.items():
            p = dest / "parts" / fname
            text = p.read_text(encoding="utf-8")
            for old, new in edits:
                assert text.count(old) == 1, f"{defect.name}: {old!r} not found once in {fname}"
                text = text.replace(old, new)
            p.write_text(text, encoding="utf-8")
        if defect.brief_edit is not None:
            b = dest / "brief.json"
            raw = json.loads(b.read_text(encoding="utf-8"))
            defect.brief_edit(raw)
            b.write_text(json.dumps(raw, indent=1), encoding="utf-8")
    return dest / "brief.json"
