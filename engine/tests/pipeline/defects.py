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


def _fin_longer(raw):
    part = next(p for p in raw["parts"] if p["id"] == "fin")
    part["params"]["fin_len"] = 44.5
    next(r for r in raw["requirements"] if r["id"] == "R1")["size_mm"] = [6, 3, 44.5]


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

DEFECTS = [
    Defect("hole_off_grid", "rail-sensor-mount", "one base hole of the bracket 0.6 mm off the rail's 8 mm grid",
           "fit", ("R9", "style:sensor-bracket"), "0.60 mm",
           file_edits={"sensor-bracket.yaml": [("      - point: [grid, -grid]", "      - point: [8.6, -grid]")]}),
    Defect("fin_hits_deck", "transfer-fin", "fin 8 mm longer: its tip reaches into the deck at one shaft angle only",
           "fit", ("R2",), "(Transfer A 0)", brief_edit=_fin_longer),
    Defect("hex_bore_thin", "transfer-fin", "hub relieved to a 4 mm long hex: too little engagement for the drive torque",
           "physics", ("R8",), "safety factor of 1.09",
           file_edits={"drive-hub.yaml": [("  - cut: Hex bore\n", RELIEF + "  - cut: Hex bore\n")]}),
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
]

BY_NAME = {d.name: d for d in DEFECTS}


def make_case(example: str, dest: Path, defect: Defect | None = None) -> Path:
    """Copy an example into dest, plant the defect, and return the brief path (not frozen)."""
    src = EXAMPLES / example
    if dest.exists():
        shutil.rmtree(dest)
    shutil.copytree(src, dest, ignore=shutil.ignore_patterns("*.lock.json", "versions", "run*"))
    if defect is not None:
        for fname, edits in defect.file_edits.items():
            p = dest / "parts" / fname
            text = p.read_text()
            for old, new in edits:
                assert text.count(old) == 1, f"{defect.name}: {old!r} not found once in {fname}"
                text = text.replace(old, new)
            p.write_text(text)
        if defect.brief_edit is not None:
            b = dest / "brief.json"
            raw = json.loads(b.read_text())
            defect.brief_edit(raw)
            b.write_text(json.dumps(raw, indent=1))
    return dest / "brief.json"
