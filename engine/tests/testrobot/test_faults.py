"""Every planted fault, measured independently with OpenCascade on the loaded snapshot, must
match the ground truth's numbers; the clean robot must show none of them."""

import json

import pytest
from geomcheck import pair_distance, pair_overlap, static_overlaps

from jig.snapshot import geometry as geo
from jig.snapshot.loader import load
from jig.testrobot.robot import FAULTS

TILE = "Field Tile (24 in):{}"


@pytest.fixture(scope="module")
def faulty(faulty_dir):
    return load(faulty_dir / "snapshot")


@pytest.fixture(scope="module")
def clean(clean_dir):
    return load(clean_dir / "snapshot")


@pytest.fixture(scope="module")
def truth(faulty_dir):
    t = json.loads((faulty_dir / "ground-truth.json").read_text(encoding="utf-8"))
    return {f["id"]: f for f in t["faults"]} | {"_all": t}


@pytest.fixture(scope="module")
def clean_truth(clean_dir):
    return json.loads((clean_dir / "ground-truth.json").read_text(encoding="utf-8"))


def one(snap, text):
    ids = snap.find(text)
    assert len(ids) == 1, (text, ids)
    return ids[0]


def test_ground_truth_lists_every_fault_with_numbers(truth, faulty, clean_truth):
    t = truth["_all"]
    assert t["variant"] == "faulty" and sorted(t["faults_enabled"]) == sorted(FAULTS)
    assert [f["id"] for f in t["faults"]] == list(FAULTS)
    for f in t["faults"]:
        assert f["expected"] and f["finding"] and f["check"]
        for o in f["occurrences"]:
            assert o in faulty.occurrences, o
        for j in f["joints"]:
            assert j in faulty.joints, j
    assert clean_truth["variant"] == "clean" and clean_truth["faults"] == []


@pytest.mark.slow
def test_saved_pose_overlaps_are_exactly_the_planted_ones(faulty, clean, truth):
    e = truth["shaft_off_bearing"]["expected"]
    got = static_overlaps(faulty)
    shaft = truth["shaft_off_bearing"]["occurrences"][0]
    assert all(shaft in pair for pair in got)
    want = {
        "Bearing": e["overlap_volume_per_bearing_mm3"],
        "Whip Hub": e["overlap_volume_hub_mm3"],
        "Pulley": e["overlap_volume_pulley_mm3"],
    }
    assert len(got) == 4
    for pair, v in got.items():
        other = pair[0] if pair[1] == shaft else pair[1]
        key = next(k for k in want if k in other)
        assert v == pytest.approx(want[key], rel=1e-4)
    assert static_overlaps(clean) == {}


def test_shaft_off_bearing(faulty, clean, truth):
    f = truth["shaft_off_bearing"]
    shaft, b1 = f["occurrences"][:2]
    e = f["expected"]
    for angle in (0, 45, 200):
        v = pair_overlap(faulty, shaft, b1, {"Transfer B": angle})
        assert v == pytest.approx(e["overlap_volume_per_bearing_mm3"], rel=1e-4)
    plates = faulty.find("Transfer Side Plate")
    assert min(pair_distance(faulty, shaft, p) for p in plates) == pytest.approx(e["min_clearance_to_side_plates_mm"], abs=1e-4)
    assert pair_overlap(clean, shaft, b1) < 1e-6


@pytest.mark.parametrize(("lift", "volume"), [(4.0, 0.0), (5.0, None), (25.0, 2688.0), (46.0, None), (47.0, 0.0), (50.0, 0.0)])
def test_hidden_deck_hit(faulty, truth, lift, volume):
    f = truth["hidden_deck_hit"]
    carriage, deck = f["occurrences"]
    assert faulty.occurrences[deck].hidden
    v = pair_overlap(faulty, carriage, deck, {"Lift": lift})
    if volume is None:
        assert v > 1.0
    else:
        assert v == pytest.approx(volume, abs=1e-3)
    assert f["expected"]["max_overlap_volume_mm3"] == 2688.0


def test_hidden_deck_gap_and_clean(faulty, clean, truth):
    carriage, deck = truth["hidden_deck_hit"]["occurrences"]
    assert pair_distance(faulty, carriage, deck) == pytest.approx(truth["hidden_deck_hit"]["expected"]["saved_pose_gap_mm"], abs=1e-6)
    for lift in (0, 5, 25, 47, 150, 300):
        assert pair_overlap(clean, carriage, deck, {"Lift": lift}) < 1e-6


def test_belt_near_channel(faulty, clean, truth):
    belt, brace = truth["belt_near_channel"]["occurrences"]
    assert pair_distance(faulty, belt, brace) == pytest.approx(truth["belt_near_channel"]["expected"]["clearance_mm"], abs=1e-6)
    assert pair_distance(clean, belt, brace) == pytest.approx(6.0, abs=1e-6)


def _min_z(snap, occ, pose):
    return geo.bbox(snap.shape(occ, pose).wrapped)[0][2]


def test_whip_through_tiles(faulty, clean, truth):
    f = truth["whip_through_tiles"]
    e = f["expected"]
    w5, w6 = f["occurrences"][:2]
    lo, hi = e["deepest_joint_values_deg"][w5]
    for v in (lo, hi):  # the rim of the tip face is deepest 4.04 deg either side of straight down
        assert _min_z(faulty, w5, {"Transfer C": v}) == pytest.approx(-e["max_depth_into_tiles_mm"], abs=1e-3)
    assert _min_z(faulty, w5, {"Transfer C": 270}) > -e["max_depth_into_tiles_mm"] + 1e-3
    # which tiles each whip enters: the deepest one straight down, the other as it swings across y = 0
    for w, value in ((w5, 270), (w6, 90)):
        assert pair_overlap(faulty, w, e["deepest_in_tile"][w], {"Transfer C": value}) > 1.0
        a, b = e["joint_ranges_deg"][w]
        samples = [a + k * (b - a) / 12 for k in range(1, 12)]
        assert max(pair_overlap(faulty, w, e["also_enters_tile"][w], {"Transfer C": v}) for v in samples) > 0.1
    # in the tiles only inside the stated range
    a, b = e["joint_ranges_deg"][w5]
    assert _min_z(faulty, w5, {"Transfer C": a - 0.5}) > 0
    assert _min_z(faulty, w5, {"Transfer C": a + 0.5}) < 0
    assert _min_z(faulty, w5, {"Transfer C": b + 0.5}) > 0
    assert b - a == pytest.approx(2 * e["in_tiles_while_within_deg_of_down"])
    assert pair_distance(faulty, w5, TILE.format(1)) > 0  # saved pose is clear
    for w in clean.find("Whip ("):
        assert min(_min_z(clean, w, {"Transfer C": v, "Transfer A": v, "Transfer B": v}) for v in range(0, 360, 15)) > 0


def _motors(snap):
    return [
        o.id
        for o in snap.structure.occurrences
        if (pn := snap.components[o.component].part_number) and pn.kind == "motor" and "reference" not in o.tags
    ]


def test_motor_count(faulty, clean, truth):
    e = truth["motor_count"]["expected"]
    assert len(_motors(faulty)) == e["motor_count"] == 9
    assert sorted(_motors(faulty)) == sorted(truth["motor_count"]["occurrences"])
    assert len(_motors(clean)) == 8 == truth["_all"]["rules"]["motors_max"]


def _robot_size(snap):
    los, his = [], []
    for p in snap.iter_occurrences(geometry_only=True, exclude_tags=("field", "reference")):
        lo, hi = geo.bbox(snap.shape(p.id).wrapped)
        los.append(lo)
        his.append(hi)
    return [max(h[i] for h in his) - min(lo[i] for lo in los) for i in range(3)]


def test_starting_size(faulty, clean, truth, clean_truth):
    e = truth["starting_size"]["expected"]
    assert _robot_size(faulty) == pytest.approx([e["size_x_mm"], e["size_y_mm"], e["size_z_mm"]], abs=1e-3)
    assert e["size_z_mm"] - e["limit_mm"] == pytest.approx(e["over_by_mm"])
    assert _robot_size(clean) == pytest.approx(clean_truth["clean_claims"]["size_mm"], abs=1e-3)


def test_stale_note(faulty, clean, truth):
    f = truth["stale_note"]
    claim = next(c for n in faulty.notes.notes for c in n.claims if c.id == f["expected"]["claim"])
    assert claim.value_mm == f["expected"]["note_value_mm"]
    a, b = claim.refers_to
    assert pair_distance(faulty, a, b) == pytest.approx(f["expected"]["cad_value_mm"], abs=1e-6)
    clean_claim = next(c for n in clean.notes.notes for c in n.claims if c.id == "transfer-width")
    assert clean_claim.value_mm == pytest.approx(pair_distance(clean, a, b), abs=1e-6)


def test_limits_and_unmodelled_pose(faulty, clean):
    assert [n for n, j in faulty.joints.items() if j.no_limits] == ["Turret"]
    assert [n for n, j in clean.joints.items() if j.no_limits] == []
    d = faulty.joints["Intake Pivot"].dofs[0]
    assert (d.min_deg, d.max_deg) == (0.0, 0.0)
    assert "intake is lowered to collect" in (faulty.root / faulty.notes.notes[0].file).read_text(encoding="utf-8")
    assert clean.joints["Intake Pivot"].dofs[0].max_deg == 135.0


def test_default_material(faulty, clean, truth):
    e = truth["default_material"]["expected"]
    comp = faulty.components[e["component"]]
    assert faulty.manifest.default_material == e["default_material"]
    assert [b.material for b in comp.bodies] == [e["material"]]
    assert clean.components[e["component"]].bodies[0].material != clean.manifest.default_material


def test_duplicate_body(faulty, clean, truth):
    e = truth["duplicate_body"]["expected"]
    shape = faulty.local_shape(e["component"])
    a, b = geo.solids(shape)
    from geomcheck import overlap

    assert overlap(a, b) == pytest.approx(e["overlap_volume_mm3"], rel=1e-6)
    assert len(clean.components[e["component"]].bodies) == 1


def test_floating_part(faulty, clean, truth):
    f = truth["floating_part"]
    motor = f["occurrences"][0]
    deck = f["expected"]["nearest"]
    assert pair_distance(faulty, motor, deck) == pytest.approx(f["expected"]["gap_mm"], abs=1e-6)
    touching = [o for o in faulty.near_occurrence(motor, 0.0) if pair_distance(faulty, motor, o) < 1e-6]
    assert touching == []
    assert pair_distance(clean, motor, deck) == pytest.approx(0.0, abs=1e-6)


def test_combined_pose_clash(faulty, clean, truth):
    e = truth["combined_pose_clash"]["expected"]
    hood, carriage = truth["combined_pose_clash"]["occurrences"]
    worst = e["worst_pose"]
    assert pair_overlap(faulty, hood, carriage, worst) == pytest.approx(e["max_overlap_volume_mm3"], rel=1e-6)
    assert pair_overlap(faulty, hood, carriage, {"Turret": 180, "Lift": 0}) < 1e-6
    assert pair_overlap(faulty, hood, carriage, {"Turret": 0, "Lift": 118}) < 1e-6
    lo, hi = e["clash_lift_range_mm"]
    assert pair_overlap(faulty, hood, carriage, {"Turret": 180, "Lift": lo - 0.5}) < 1e-6
    assert pair_overlap(faulty, hood, carriage, {"Turret": 180, "Lift": lo + 0.5}) > 0
    assert pair_overlap(faulty, hood, carriage, {"Turret": 180, "Lift": hi + 0.5}) < 1e-6
    t_lo, t_hi = e["clash_turret_range_deg"]
    assert pair_overlap(faulty, hood, carriage, {"Turret": t_lo - 0.5, "Lift": 118}) < 1e-6
    assert pair_overlap(faulty, hood, carriage, {"Turret": t_lo + 0.5, "Lift": 118}) > 0
    assert pair_overlap(faulty, hood, carriage, {"Turret": t_hi + 0.5, "Lift": 118}) < 1e-6
    assert pair_overlap(clean, hood, carriage, worst) < 1e-6
