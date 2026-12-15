"""The clean control robot, single-fault switching, the scale variant and the CLI."""

import json

import numpy as np
import pytest
from conftest import robot_dir
from geomcheck import pair_distance, pair_overlap

from jig.cli import main
from jig.core import JigError
from jig.snapshot.loader import load
from jig.snapshot.verify import verify
from jig.testrobot.robot import make_robot

FLOOR = 3.0


@pytest.fixture(scope="module")
def clean(clean_dir):
    return load(clean_dir / "snapshot")


def _sweep_values(joint):
    d = joint.dofs[0]
    lo, hi = (d.min_deg, d.max_deg) if d.kind == "rotate" else (d.min_mm, d.max_mm)
    return np.linspace(lo, hi, 9)


@pytest.mark.slow
@pytest.mark.parametrize("joint", ["Lift", "Turret", "Intake Pivot", "Transfer A", "Transfer B", "Transfer C", "Flywheel"])
def test_clean_robot_moves_without_clash_or_near_miss(clean, joint):
    """The control: across each joint's range nothing the joint moves overlaps anything, or comes
    closer than the 3 mm floor to anything, except touching contacts (distance 0, no overlap)."""
    moving = set(clean.moved_by(joint))
    for v in _sweep_values(clean.joints[joint]):
        pose = {joint: v}
        for a, b in clean.candidate_pairs(FLOOR, pose):
            if (a in moving) == (b in moving):
                continue
            d = pair_distance(clean, a, b, pose)
            if d < 1e-6:
                assert pair_overlap(clean, a, b, pose) < 1e-3, (a, b, v)
            else:
                assert d >= FLOOR - 1e-6, (a, b, v, d)


def test_clean_ground_truth(clean_dir, clean):
    t = json.loads((clean_dir / "ground-truth.json").read_text())
    assert t["faults_enabled"] == [] and t["clean_claims"]["motor_count"] == 8
    shaft = clean.find("REX Shaft (120mm):1")[0]
    plate = clean.find("Transfer Side Plate:1")[0]
    assert pair_distance(clean, shaft, plate) == pytest.approx(3.0, abs=1e-6)  # shaft through bearing bore


def test_single_fault(tmp_path_factory):
    out = robot_dir(tmp_path_factory, "belt-only", faults={"belt_near_channel"})
    t = json.loads((out / "ground-truth.json").read_text())
    assert t["variant"] == "custom" and t["faults_enabled"] == ["belt_near_channel"]
    assert [f["id"] for f in t["faults"]] == ["belt_near_channel"]
    snap = load(out / "snapshot")
    belt, brace = t["faults"][0]["occurrences"]
    assert pair_distance(snap, belt, brace) == pytest.approx(1.0, abs=1e-6)
    shaft_b = snap.find("REX Shaft (120mm):2")[0]
    bearing = snap.find("Flanged Ball Bearing")[2]
    assert pair_overlap(snap, shaft_b, bearing) < 1e-6
    assert not any(j.no_limits for j in snap.joints.values())


def test_unknown_fault_name():
    with pytest.raises(JigError) as e:
        make_robot({"warp_drive"})
    assert e.value.code == "unknown_fault"


def test_definition_is_neutral_data(faulty_dir):
    d = json.loads((faulty_dir / "robot-definition.json").read_text())
    assert {"parts", "occurrences", "joints", "materials", "notes"} <= set(d)
    kinds = {b["solid"]["op"] for p in d["parts"] for b in p["bodies"]}
    assert kinds <= {"box", "cylinder", "prism", "union", "cut"}


def test_scale_variant(tmp_path_factory):
    out = robot_dir(tmp_path_factory, "scale-small", scale=300, unique=70)
    snap = load(out / "snapshot")
    occs = snap.structure.occurrences
    assert 300 <= len(occs) <= 310
    with_geom = {c.id for c in snap.structure.components if c.geometry is not None}
    assert len(with_geom) >= 70
    filler = [o for o in occs if "reference" in o.tags]
    assert filler and all(snap.placement(o.id)[0, 3] >= 700 for o in filler if o.parent)
    assert verify(out / "snapshot")["ok"]
    # filler never sits near the robot
    robot = {o.id for o in occs if not o.tags}
    for a, b in snap.candidate_pairs(5.0):
        assert not ((a in robot and b in {f.id for f in filler}) or (b in robot and a in {f.id for f in filler}))


def _run(capsys, *argv):
    code = main(list(argv))
    out = capsys.readouterr().out
    assert out.count("\n") == 1, out
    return code, json.loads(out)


def test_cli(tmp_path, capsys):
    code, r = _run(capsys, "testrobot", "faults")
    assert code == 0 and len(r["faults"]) == 13
    code, r = _run(capsys, "testrobot", "make", str(tmp_path / "x"), "--clean", "--faults", "stale_note")
    assert code != 0 and r["error"]["code"] == "bad_option"
    code, r = _run(capsys, "testrobot", "make", str(tmp_path / "y"), "--faults", "stale_note,nope")
    assert r["error"]["code"] == "unknown_fault"
