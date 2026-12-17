"""A band around two rollers whose name does not say belt is reported as a possible belt (an
unknown: its length was not checked); a plate holding two shafts in full holes is not."""

from __future__ import annotations

import numpy as np
import pytest

from jig.snapshot import transforms as tf
from jig.snapshot.models import SourceDocument
from jig.testrobot.definition import BodyDef, MaterialDef, OccurrenceDef, PartDef, RobotDef
from jig.testrobot.recipes import box, cut, cyl_x, union

ALU, RUBBER = "Aluminium 5052", "Neoprene"
C, R, T, W = 60.0, 15.0, 2.0, 10.0  # roller centres at y = -C and +C, roller radius, band thickness, width


def _robot() -> RobotDef:
    def part(pid, name, solid, material=ALU):
        return PartDef(id=pid, name=name, bodies=[BodyDef(name="Body1", material=material, solid=solid)])

    ro, ri = R + T, R
    band = cut(union(box((-W, -C, -ro), (W, C, ro)), cyl_x(-W, W, -C, 0, ro), cyl_x(-W, W, C, 0, ro)),
               union(box((-W - 1, -C, -ri), (W + 1, C, ri)), cyl_x(-W - 1, W + 1, -C, 0, ri), cyl_x(-W - 1, W + 1, C, 0, ri)))
    plate = cut(box((-40, -C - 30, -60), (-30, C + 30, 60)), union(cyl_x(-41, -29, -C, 0, 4), cyl_x(-41, -29, C, 0, 4)))
    parts = [
        part("band", "Conveyor Loop", band, RUBBER),
        part("roller", "Roller", cyl_x(-W - 2, W + 2, 0, 0, R)),
        part("shaft", "Axle", cyl_x(-45, 15, 0, 0, 4)),
        part("plate", "Side Plate", plate),
    ]
    eye = np.eye(4)

    def occ(oid, p, m=eye, **kw):
        return OccurrenceDef(id=oid, name=oid, part=p, placement=tf.to_flat(m), **kw)

    return RobotDef(
        name="band",
        documents=[SourceDocument(key="root", name="band", version=1, saved_at="2026-12-16T09:00:00Z", is_root=True)],
        default_material="Steel",
        materials=[MaterialDef(name=ALU, density_g_per_cm3=2.68), MaterialDef(name=RUBBER, density_g_per_cm3=1.23), MaterialDef(name="Steel", density_g_per_cm3=7.85)],
        parts=parts,
        occurrences=[
            occ("Side Plate:1", "plate", grounded=True),
            occ("Axle:1", "shaft", tf.translation(0, -C, 0)),
            occ("Axle:2", "shaft", tf.translation(0, C, 0)),
            occ("Roller:1", "roller", tf.translation(0, -C, 0)),
            occ("Roller:2", "roller", tf.translation(0, C, 0)),
            occ("Conveyor Loop:1", "band"),
        ],
    )


@pytest.fixture(scope="module")
def report(tmp_path_factory):
    from jig import audit
    from jig.snapshot.loader import load
    from jig.testrobot.write import write_robot

    out = tmp_path_factory.getbasetemp() / "robots" / "band" / "snapshot"
    if not (out / "manifest.json").is_file():
        write_robot(_robot(), out, imported_at="2026-12-16T00:00:00Z")
    return audit.run(load(out), checks=["interference", "drivetrain"], workers=1)


def test_a_band_round_two_rollers_is_a_possible_belt(report):
    u = [x for x in report.unknowns if x["kind"] == "possible_belt"]
    assert len(u) == 1
    assert u[0]["parts"] == ["Conveyor Loop:1", "Roller:1", "Roller:2"]
    assert u[0]["numbers"]["axis_spread_mm"] == pytest.approx(2 * C, abs=1e-6)
    assert "its length and tension were not checked" in u[0]["summary"]


def test_a_plate_holding_two_shafts_is_not(report):
    rows = report.checked["drivetrain"]["possible_belts"]
    assert [r["part"] for r in rows] == ["Conveyor Loop:1"]
