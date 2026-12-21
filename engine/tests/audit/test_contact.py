"""Saved-pose contacts on dense robots (jig.audit.contact): the mesh stage rules pairs out only when
they cannot touch, the exact stage gives the same distances as a whole-part distance, a part
wholly inside another is found, identical pairs are checked once, and a pair whose exact check runs
past its time limit is an unknown, never a pass. Expected values are worked out from the boxes
below, not by running the audit."""

from __future__ import annotations

import math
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
from jig.testrobot.recipes import box, cyl_x, cyl_z

ALU = "Aluminium 5052"
TOUCH_GAP = 0.02  # within the 0.05 mm contact tolerance
NEAR_GAP = 0.3  # inside the mesh window (0.05 + 1.5 x 2 x 0.5 mm), but apart
SINK = 2.0
POST_R = 10.0  # a post just past the plate's corner: boxes meet, surfaces (sqrt(2) - 1) x 10 mm apart
ROLLER_R = 48.0  # a roller lying on the plate: a line contact, which its coarse mesh (chords inside
# the circle) misses by up to the mesh tolerance


def _occ(oid, part, m=None, **kw) -> OccurrenceDef:
    return OccurrenceDef(id=oid, name=oid, part=part, placement=tf.to_flat(np.eye(4) if m is None else m), **kw)


def make_contacts() -> RobotDef:
    def part(pid, solid):
        return PartDef(id=pid, name=pid.title(), bodies=[BodyDef(name="Body1", material=ALU, solid=solid)])

    parts = [
        part("plate", box((0, 0, 0), (100, 100, 5))),
        part("touch", box((10, 10, 5 + TOUCH_GAP), (20, 20, 15))),
        part("near", box((30, 10, 5 + NEAR_GAP), (40, 20, 15))),
        part("post", cyl_z(0, 5, 100 + POST_R, 100 + POST_R, POST_R)),
        part("inner", box((40, 40, 1), (45, 45, 4))),
        part("sunk", box((60, 60, 5 - SINK), (70, 70, 10))),
        part("roller", cyl_x(4, 26, 0, 0, ROLLER_R)),
    ]
    shift = tf.translation(0, 200, 0)
    occs = [
        _occ("Plate:1", "plate", grounded=True),
        _occ("Touch:1", "touch"),
        _occ("Near:1", "near"),
        _occ("Post:1", "post"),
        _occ("Inner:1", "inner"),
        _occ("Sunk:1", "sunk"),
        # its mesh has 22 rows of nodes round it, so none lies on the line where it meets the plate:
        # the plate is up to 48 x (1 - cos(360 / 44 deg)) = 0.49 mm below its mesh
        _occ("Roller:1", "roller", tf.translation(0, 50, 5 + ROLLER_R)),
        # the same plate and block again, 200 mm along y: the same pair in the same relative placement
        _occ("Plate:2", "plate", shift),
        _occ("Touch:2", "touch", shift),
    ]
    return RobotDef(
        name="contacts",
        documents=[SourceDocument(key="root", name="contacts", version=1, saved_at="2026-12-16T09:00:00Z", is_root=True)],
        default_material="Steel",
        materials=[MaterialDef(name=ALU, density_g_per_cm3=2.68), MaterialDef(name="Steel", density_g_per_cm3=7.85)],
        parts=parts,
        occurrences=occs,
    )


@pytest.fixture(scope="module")
def contacts_dir(tmp_path_factory) -> Path:
    from jig.testrobot.write import write_robot

    out = tmp_path_factory.getbasetemp() / "robots" / "contacts"
    if not (out / "snapshot" / "manifest.json").is_file():
        write_robot(make_contacts(), out / "snapshot", imported_at="2026-12-16T00:00:00Z")
        truth = GroundTruth(robot="contacts", variant="custom", faults_enabled=[], faults=[], rules={}, intended_contacts=[], clean_claims={})
        (out / "ground-truth.json").write_text(truth.model_dump_json(indent=2), encoding="utf-8")
    return out


def _ctx(contacts_dir, **opt):
    from jig.audit.context import Ctx, Options
    from jig.snapshot.loader import load

    return Ctx(load(contacts_dir / "snapshot"), Options(**opt))


def test_pairs_match_whole_part_distances(contacts_dir):
    from jig.audit import geom

    ctx = _ctx(contacts_dir, workers=1)
    pairs = ctx.pairs()
    assert set(pairs) == {("Plate:1", "Touch:1"), ("Inner:1", "Plate:1"), ("Plate:1", "Sunk:1"), ("Plate:2", "Touch:2"), ("Plate:1", "Roller:1")}
    for key in pairs:
        assert pairs[key].unmeasured is None
    t = pairs[("Plate:1", "Touch:1")]
    assert t.distance_mm == pytest.approx(TOUCH_GAP, abs=1e-6) and t.overlap_mm3 == 0.0 and t.kind == "contact"
    assert t.point_a[2] == pytest.approx(5.0, abs=1e-6) and t.point_b[2] == pytest.approx(5 + TOUCH_GAP, abs=1e-6)
    assert pairs[("Inner:1", "Plate:1")].overlap_mm3 == pytest.approx(5 * 5 * 3, rel=1e-6)
    assert pairs[("Inner:1", "Plate:1")].detail.get("inside") == "Inner:1"
    assert pairs[("Plate:1", "Sunk:1")].overlap_mm3 == pytest.approx(10 * 10 * SINK, rel=1e-6)
    r = pairs[("Plate:1", "Roller:1")]
    assert r.distance_mm < 1e-6 and r.overlap_mm3 == 0.0 and r.kind == "contact" and r.point_b[2] == pytest.approx(5.0, abs=1e-6)
    # every box-near pair the stages called apart is apart by the whole-part distance as well
    for a, b in [("Near:1", "Plate:1"), ("Plate:1", "Post:1")]:
        d = geom.distance(ctx.shape(a), ctx.shape(b)).distance_mm
        assert d > ctx.opt.contact_tol_mm
    assert geom.distance(ctx.shape("Near:1"), ctx.shape("Plate:1")).distance_mm == pytest.approx(NEAR_GAP, abs=1e-6)
    assert geom.distance(ctx.shape("Post:1"), ctx.shape("Plate:1")).distance_mm == pytest.approx((math.sqrt(2) - 1) * POST_R, abs=1e-6)


def test_identical_pairs_are_checked_once(contacts_dir):
    ctx = _ctx(contacts_dir, workers=1)
    pairs = ctx.pairs()
    s = ctx.pair_stats
    assert s["candidates"] == s["distinct"] + 1  # (Plate:2, Touch:2) repeats (Plate:1, Touch:1)
    one, two = pairs[("Plate:1", "Touch:1")], pairs[("Plate:2", "Touch:2")]
    assert two.distance_mm == one.distance_mm
    assert np.allclose(two.point_a, one.point_a + [0, 200, 0]) and np.allclose(two.point_b, one.point_b + [0, 200, 0])


def test_mesh_stage(contacts_dir):
    """Chunks of mesh near the other part are found; a pair whose meshes are far apart needs no
    exact call; a pair within the window goes to the exact stage, which decides."""
    from jig.audit import contact

    ctx = _ctx(contacts_dir, workers=1)
    P = {o: ctx.placement(o) for o in ("Plate:1", "Post:1", "Near:1", "Touch:2")}
    assert contact.near_chunks(ctx, "Plate:1", "Post:1", P["Plate:1"], P["Post:1"], 0.1) is None
    assert contact.near_chunks(ctx, "Plate:1", "Touch:2", P["Plate:1"], P["Touch:2"], 50.0) is None  # 200 mm apart
    assert contact.near_chunks(ctx, "Near:1", "Plate:1", P["Near:1"], P["Plate:1"], 0.35) is not None
    r = contact.contact(ctx, "Plate:1", "Post:1")
    assert r.get("apart")
    r = contact.contact(ctx, "Near:1", "Plate:1")  # within the window: the exact faces decide (their boxes are 0.3 mm apart)
    assert r.get("apart") and r["exact_face_pairs"] == 0  # its faces are 0.3 mm apart: none is measured


@pytest.mark.slow
def test_a_task_past_its_cap_is_stopped(contacts_dir):
    from jig.audit import parallel

    ctx = _ctx(contacts_dir, workers=2)
    out = parallel.run_capped(ctx, "jig.audit.parallel.spin_task", [0.1, 30.0, 0.2, 0.1], cap_s=3.0)
    assert out[0] == 0.1 and out[2] == 0.2 and out[3] == 0.1
    assert isinstance(out[1], parallel.TimedOut) and 3.0 <= out[1].seconds < 15.0  # CPU seconds used when stopped


@pytest.mark.slow
def test_unmeasured_pairs_are_unknowns_not_passes(contacts_dir):
    """With a time limit no exact check can meet, every box-near pair becomes an unknown: none is
    reported clear, and no part is called floating for want of a measured contact."""
    from jig import audit

    rep = audit.run(contacts_dir / "snapshot", checks=["interference", "modelling"], workers=2, exact_cap_s=1e-3)
    assert not [f for f in rep.findings if f["check"] == "interference"]
    # Near really floats (0.3 mm, measured by the floating check itself); the parts whose only
    # contacts went unmeasured must not be called floating
    unmeasured = {"Touch:1", "Inner:1", "Sunk:1", "Post:1", "Roller:1"}
    floating = [f for f in rep.findings if "touches nothing" in f["summary"]]
    assert [f["parts"][0] for f in floating] == ["Near:1"]
    assert not unmeasured & {f["parts"][0] for f in floating}
    u = [x for x in rep.unknowns if x["kind"] == "contact_not_measured"]
    assert u and sum(x["numbers"]["pairs"] for x in u) == rep.checked["interference"]["pairs_tested"]
    assert rep.checked["interference"]["not_measured"] == rep.checked["interference"]["pairs_tested"]


@pytest.mark.slow
def test_a_result_past_its_cap_is_cut_off_however_quickly_it_ended(contacts_dir):
    """A task that used more CPU than its cap is TimedOut even when it ended before the parent
    looked (between two polls), and so is one of too few tasks to start workers for, run here: the
    outcome depends on the work, not on how fast the machine is or when the check ran."""
    from jig.audit import parallel

    ctx = _ctx(contacts_dir, workers=2)
    out = parallel.run_capped(ctx, "jig.audit.parallel.spin_task", [0.2, 0.2, 0.2], cap_s=0.05)
    assert all(isinstance(r, parallel.TimedOut) and r.seconds >= 0.05 for r in out)
    (one,) = parallel.run_capped(ctx, "jig.audit.parallel.spin_task", [0.2], cap_s=0.05)  # in this process
    assert isinstance(one, parallel.TimedOut) and one.seconds >= 0.05
    out = parallel.run_capped(ctx, "jig.audit.parallel.spin_task", [0.01, 0.01, 0.01], cap_s=30.0)
    assert out == [0.01, 0.01, 0.01]
