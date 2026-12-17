"""Parts left at the design's default material: one finding for them all, heaviest first, with the
mass they carry (a real robot had 234 separate warnings). Masses are worked out from the boxes."""

from __future__ import annotations

import numpy as np
import pytest

from jig.snapshot import transforms as tf
from jig.snapshot.models import SourceDocument
from jig.testrobot.definition import BodyDef, MaterialDef, OccurrenceDef, PartDef, RobotDef
from jig.testrobot.recipes import box

ALU, STEEL = "Aluminium 5052", "Steel"


def _robot() -> RobotDef:
    def part(pid, name, solid, material):
        return PartDef(id=pid, name=name, bodies=[BodyDef(name="Body1", material=material, solid=solid)])

    occ = [
        OccurrenceDef(id="Plate:1", name="Plate:1", part="plate", placement=tf.to_flat(np.eye(4)), grounded=True),
        OccurrenceDef(id="Block:1", name="Block:1", part="block", placement=tf.to_flat(np.eye(4))),
        OccurrenceDef(id="Block:2", name="Block:2", part="block", placement=tf.to_flat(tf.translation(30, 0, 0))),
        OccurrenceDef(id="Bracket:1", name="Bracket:1", part="bracket", placement=tf.to_flat(np.eye(4))),
    ]
    return RobotDef(
        name="materials",
        documents=[SourceDocument(key="root", name="materials", version=1, saved_at="2026-12-16T09:00:00Z", is_root=True)],
        default_material=STEEL,
        materials=[MaterialDef(name=ALU, density_g_per_cm3=2.68), MaterialDef(name=STEEL, density_g_per_cm3=7.85)],
        parts=[
            part("plate", "Plate", box((0, 0, 0), (100, 100, 5)), STEEL),  # 50 cm³
            part("block", "Block", box((0, 0, 5), (20, 20, 15)), STEEL),  # 4 cm³, twice
            part("bracket", "Bracket", box((60, 60, 5), (70, 70, 15)), ALU),  # 1 cm³
        ],
        occurrences=occ,
    )


@pytest.fixture(scope="module")
def snap(tmp_path_factory):
    from jig.snapshot.loader import load
    from jig.testrobot.write import write_robot

    out = tmp_path_factory.getbasetemp() / "robots" / "materials" / "snapshot"
    if not (out / "manifest.json").is_file():
        write_robot(_robot(), out, imported_at="2026-12-16T00:00:00Z")
    return load(out)


def test_parts_at_the_default_material_are_one_finding(snap):
    from jig import audit

    rep = audit.run(snap, checks=["modelling"], workers=1)
    f = [x for x in rep.findings if "default material" in x["summary"]]
    assert len(f) == 1
    f = f[0]
    plate, blocks, total = 50 * 7.85, 2 * 4 * 7.85, 50 * 7.85 + 2 * 4 * 7.85 + 1 * 2.68
    assert f["numbers"]["components_at_default"] == 2
    assert f["numbers"]["mass_at_default_g"] == pytest.approx(plate + blocks, rel=1e-6)
    assert f["numbers"]["robot_mass_g"] == pytest.approx(total, rel=1e-6)
    assert sorted(f["parts"]) == ["Block:1", "Block:2", "Plate:1"]
    assert f["summary"].startswith("2 parts are still at the design's default material (Steel), 0.5 kg of the robot's 0.5 kg: Plate 0.39 kg, Block x2 0.06 kg.")
    rows = rep.checked["modelling"]["at_default_material"]
    assert {r["name"]: r["occurrences"] for r in rows} == {"Plate": 1, "Block": 2}
