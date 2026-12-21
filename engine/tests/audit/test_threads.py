"""Modelled threads in plain holes: a screw whose thread is modelled (helical crests) in a hole
drilled at tap size overlaps the hole wall by up to the thread depth. That is intended (kind
`thread`), as long as the screw is on the hole's axis and its crests go no deeper than a thread;
a screw a size too big, or off the axis, is a clash. The depth of a clash is measured in workers."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from jig.snapshot import transforms as tf
from jig.snapshot.models import SourceDocument
from jig.testrobot.definition import (
    BodyDef,
    GroundTruth,
    MaterialDef,
    OccurrenceDef,
    PartDef,
    RobotDef,
)
from jig.testrobot.recipes import ThreadR, box, cut, cyl_z, union

ALU = "Aluminium 5052"
STEEL = "Steel"
TAP_R = 1.75  # M4 tap drill, 3.5 mm


def _screw(pid: str, name: str, core_r: float, depth: float, pitch: float) -> PartDef:
    head = cyl_z(0, 4, 0, 0, 3.5)
    return PartDef(id=pid, name=name, bodies=[BodyDef(name="Body1", material=STEEL, solid=union(
        head, ThreadR(radius_mm=core_r, length_mm=9.0, pitch_mm=pitch, depth_mm=depth, z0_mm=-9.0)))])


def make_threads() -> RobotDef:
    block = PartDef(id="block", name="Tapped Block", bodies=[BodyDef(name="Body1", material=ALU, solid=cut(
        box((-6, -6, 0), (6, 6, 10)), cyl_z(-1, 11, 0, 0, TAP_R)))])
    parts = [
        block,
        _screw("m4", "M4 x 9mm Socket Head Screw", 1.62, 0.38, 0.7),  # crests out to 2.0 mm: 0.25 mm into the wall
        _screw("m5", "M5 x 9mm Socket Head Screw", 2.05, 0.45, 0.8),  # crests out to 2.5 mm: 0.75 mm into the wall
    ]

    def at(x, extra=None):
        return tf.compose(tf.translation(x, 0, 0), np.eye(4) if extra is None else extra)

    occs = [
        OccurrenceDef(id="Block:1", name="Block:1", part="block", placement=tf.to_flat(at(0)), grounded=True),
        OccurrenceDef(id="Screw M4:1", name="Screw M4:1", part="m4", placement=tf.to_flat(at(0, tf.translation(0, 0, 10)))),
        OccurrenceDef(id="Block:2", name="Block:2", part="block", placement=tf.to_flat(at(40)), grounded=True),
        OccurrenceDef(id="Screw M5:1", name="Screw M5:1", part="m5", placement=tf.to_flat(at(40, tf.translation(0, 0, 10)))),
        OccurrenceDef(id="Block:3", name="Block:3", part="block", placement=tf.to_flat(at(80)), grounded=True),
        # the right size, 0.3 mm off the hole's axis
        OccurrenceDef(id="Screw M4:2", name="Screw M4:2", part="m4", placement=tf.to_flat(at(80, tf.translation(0.3, 0, 10)))),
    ]
    return RobotDef(
        name="threads",
        documents=[SourceDocument(key="root", name="threads", version=1, saved_at="2026-12-17T09:00:00Z", is_root=True)],
        default_material=STEEL,
        materials=[MaterialDef(name=ALU, density_g_per_cm3=2.68), MaterialDef(name=STEEL, density_g_per_cm3=7.85)],
        parts=parts,
        occurrences=occs,
    )


@pytest.fixture(scope="module")
def threads_dir(tmp_path_factory) -> Path:
    from jig.testrobot.write import write_robot

    out = tmp_path_factory.getbasetemp() / "robots" / "threads"
    if not (out / "snapshot" / "manifest.json").is_file():
        write_robot(make_threads(), out / "snapshot", imported_at="2026-12-17T00:00:00Z")
        truth = GroundTruth(robot="threads", variant="custom", faults_enabled=[], faults=[], rules={}, intended_contacts=[], clean_claims={})
        (out / "ground-truth.json").write_text(truth.model_dump_json(indent=2), encoding="utf-8")
    return out


def _snap(threads_dir):
    from jig.snapshot.loader import load

    return load(threads_dir / "snapshot")


def test_a_modelled_thread_in_a_tap_hole_is_intended(threads_dir):
    from jig.audit.context import Ctx, Options

    ctx = Ctx(_snap(threads_dir), Options(workers=1))
    pairs = ctx.pairs()
    m4 = pairs[("Block:1", "Screw M4:1")]
    assert m4.overlap_mm3 > 1.0 and m4.kind == "thread"
    assert pairs[("Block:2", "Screw M5:1")].kind == "clash"  # a size too big: crests 0.75 mm into the wall
    assert pairs[("Block:3", "Screw M4:2")].kind == "clash"  # off the axis


@pytest.mark.slow
def test_clash_depths_in_workers_match(threads_dir):
    from jig import audit

    one = audit.run(_snap(threads_dir), checks=["interference"], workers=1)
    two = audit.run(_snap(threads_dir), checks=["interference"], workers=2)
    assert sorted(tuple(f["parts"]) for f in one.findings) == [("Block:2", "Screw M5:1"), ("Block:3", "Screw M4:2")]
    # a depth is the same in a worker, or (past the exact-check time limit) left out and said so
    other = {tuple(f["parts"]): f for f in two.findings}
    for f in one.findings:
        g = other[tuple(f["parts"])]
        assert f["numbers"]["overlap_depth_mm"] > 0.2 and g["numbers"]["overlap_volume_mm3"] == f["numbers"]["overlap_volume_mm3"]
        if "overlap_depth_mm" in g["numbers"]:
            assert g["numbers"]["overlap_depth_mm"] == pytest.approx(f["numbers"]["overlap_depth_mm"], abs=1e-9)
        else:
            assert g["numbers"]["overlap_depth_time_limit_s"] > 0 and "depth was not measured" in g["summary"]
    assert two.checked["interference"]["clash_depths_not_measured"] == sum("overlap_depth_mm" not in g["numbers"] for g in two.findings)
