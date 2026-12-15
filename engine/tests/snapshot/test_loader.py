"""The lazy loader on the generated test robot: placements, forward kinematics (against
hand-computed numbers), meshes and exact shapes in the robot frame, spatial search."""

import numpy as np
import pytest

from jig.core import JigError
from jig.snapshot import transforms as tf
from jig.snapshot.loader import load

HOOD = "Turret:1+Shooter Hood:1"
FLYWHEEL = "Turret:1+Flywheel:1"
CARRIAGE = "Lift:1+Lift Carriage:1"
ROLLER = "Intake:1+Intake Roller:1"
DECK = "Chassis:1+Deck Plate:1"


@pytest.fixture(scope="module")
def clean(clean_dir):
    return load(clean_dir / "snapshot")


@pytest.fixture(scope="module")
def faulty(faulty_dir):
    return load(faulty_dir / "snapshot")


def test_load_reads_json_and_maps_meshes(clean):
    assert clean.manifest.stage == "ready"
    assert isinstance(clean._vertices, np.memmap)
    assert clean.cache.info()["shapes"] == 0  # nothing exact loaded yet
    assert len(list(clean.iter_occurrences())) == len(clean.structure.occurrences)
    visible = list(clean.iter_occurrences(include_hidden=False))
    assert len(visible) == len(clean.structure.occurrences) - 2  # deck and turret cover
    robot_only = list(clean.iter_occurrences(exclude_tags=("field",)))
    assert all("Tile" not in p.id for p in robot_only)


def test_turret_90_hand_computed(clean):
    # Turret: about +z through (0, 0, 131). The hood's saved placement is the identity,
    # so its new placement is the rotation itself: (x, y, z) -> (-y, x, z).
    m = clean.placement(HOOD, {"Turret": 90})
    want = np.array([[0, -1, 0, 0], [1, 0, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1.0]])
    assert np.allclose(m, want)


def test_flywheel_nested_under_turret(clean):
    # A point 30 mm above the flywheel axis, (0, -40, 296). Flywheel 90 about +x through
    # (0, -40, 266) takes it to (0, -70, 266); Turret 90 about z then takes it to (70, 0, 266).
    p = np.array([[0.0, -40.0, 296.0]])
    m = clean.placement(FLYWHEEL, {"Flywheel": 90, "Turret": 90})
    assert np.allclose(tf.apply(m, p), [[70, 0, 266]])
    m = clean.placement(FLYWHEEL, {"Flywheel": 90})
    assert np.allclose(tf.apply(m, p), [[0, -70, 266]])


def test_intake_deploys_forward(clean):
    # Roller axis at (x, -190, 220); Intake Pivot 90 about +x through (0, -190, 150)
    # sends +z to -y: the roller axis goes to (x, -260, 150), in front of the robot.
    m = clean.placement(ROLLER, {"Intake Pivot": 90})
    assert np.allclose(tf.apply(m, np.array([[12.0, -190, 220]])), [[12, -260, 150]])


def test_lift_translation_and_move_joint(clean):
    m = clean.placement(CARRIAGE, {"Lift": 100})
    assert np.allclose(m, tf.translation(0, 0, 100))
    changed = clean.move_joint("Lift", 100)
    assert set(changed) == set(clean.moved_by("Lift")) == {CARRIAGE}
    changed = clean.move_joint("Turret", 90, pose={"Lift": 100})
    assert set(changed) == set(clean.moved_by("Turret"))
    assert CARRIAGE not in changed


def test_out_of_limits_and_no_limits(clean, faulty):
    with pytest.raises(JigError) as e:
        clean.placements({"Lift": 301})
    assert e.value.code == "joint_value_out_of_limits"
    with pytest.raises(JigError):
        faulty.placements({"Intake Pivot": 30})  # the faulty robot never modelled the deployed pose
    faulty.placements({"Turret": 720})  # no limits in the faulty robot


def test_mesh_in_robot_frame(clean):
    v, t = clean.mesh(HOOD, {"Turret": 90})
    v0, _ = clean.mesh(HOOD)
    assert v.dtype == np.float64 and t.shape[1] == 3 and t.max() < len(v)
    assert np.allclose(v[:, 0], -v0[:, 1], atol=1e-4) and np.allclose(v[:, 1], v0[:, 0], atol=1e-4)
    lv, _ = clean.local_mesh(clean.occurrences[DECK].component)
    assert lv.dtype == np.float32


def test_exact_shape_cached_and_placed(clean_dir):
    snap = load(clean_dir / "snapshot")
    s = snap.shape(CARRIAGE, {"Lift": 50})
    bb = s.bounding_box()
    s0 = snap.shape(CARRIAGE)
    assert bb.min.Z == pytest.approx(s0.bounding_box().min.Z + 50, abs=1e-3)
    info = snap.cache.info()
    assert info["shapes"] == 1 and info["hits"] >= 1


def test_shape_cache_is_bounded(clean_dir):
    snap = load(clean_dir / "snapshot", cache_shapes=3)
    for c in list(snap.components)[:8]:
        if snap.components[c].geometry is not None:
            snap.local_shape(c)
    assert snap.cache.info()["shapes"] <= 3


def test_step_source_matches_brep(clean_dir):
    a = load(clean_dir / "snapshot")
    b = load(clean_dir / "snapshot", exact_source="step")
    from jig.snapshot import geometry as geo

    va = geo.volume_and_centroid(a.local_shape("shooter-hood"))[0]
    vb = geo.volume_and_centroid(b.local_shape("shooter-hood"))[0]
    assert va == pytest.approx(vb, rel=1e-6)


def test_near_queries(clean):
    near = clean.near_point((0, 0, 121.5), 1.0)
    assert DECK in near
    assert all("Tile" not in n for n in near)
    # the carriage sits in the deck cut-out; lifting it 200 takes it away from the deck
    assert CARRIAGE in clean.near_occurrence(DECK, 5.0)
    assert CARRIAGE not in clean.near_occurrence(DECK, 5.0, {"Lift": 200})
    ids, lo, hi = clean.world_boxes({"Lift": 200})
    k = ids.index(CARRIAGE)
    assert (lo[k][2], hi[k][2]) == pytest.approx((276, 316), abs=0.6)
    in_box = clean.near_box((-300, -300, -1), (300, 300, 0.5))
    assert {"Field Tile (24 in):1", "Field Tile (24 in):4"} <= set(in_box)


def test_candidate_pairs_match_brute_force(clean):
    ids, lo, hi = clean.world_boxes({"Turret": 45})
    want = set()
    for i in range(len(ids)):
        gap = np.maximum(0, np.maximum(lo[i] - hi, lo - hi[i]))
        d = np.sqrt((gap**2).sum(axis=1))
        for j in np.nonzero(d <= 2.0)[0]:
            if j > i:
                want.add((ids[i], ids[j]))
    got = {tuple(sorted(p, key=ids.index)) for p in clean.candidate_pairs(2.0, {"Turret": 45})}
    assert got == want


def test_unknown_names(clean):
    with pytest.raises(JigError) as e:
        clean.placement("No Such:1")
    assert e.value.code == "unknown_occurrence"
    with pytest.raises(JigError) as e:
        clean.move_joint("Wrist", 1)
    assert e.value.code == "unknown_joint"
