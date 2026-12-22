"""A calculation that failed or was skipped is never "no clash": each case here once was.

A small robot, every number worked out from the boxes below:
    slider   x 0..20, touches the post at x = 20 in the saved pose; slides -50..30 along X
    rod      r 5.02 in a bush's r 5 bore (a press fit); slides -20..20 along X
    cart     slides 0..100 along X, gate slides -100..0 along Y: they meet only when both move
    needle   a 90 x 2 x 2 rod modelled along its own frame's diagonal, inside a 100 x 10 x 10 block
    twin     two bodies, one inside the vault (a solid cube), one beside it"""

from __future__ import annotations

import math
from pathlib import Path
from types import SimpleNamespace as NS

import numpy as np
import pytest

from jig import audit
from jig.audit import geom, shared
from jig.audit.checks import combined, modelling
from jig.audit.context import Ctx, Options
from jig.snapshot import transforms as tf
from jig.snapshot.models import Joint, SlideDof, SourceDocument
from jig.testrobot.definition import (
    BodyDef,
    GroundTruth,
    MaterialDef,
    OccurrenceDef,
    PartDef,
    RobotDef,
)
from jig.testrobot.recipes import box, cut, cyl_x, prism

ALU = "Aluminium 5052"


def _slide(name, one, axis, lo, hi) -> Joint:
    limits = "both" if hi is not None and lo is not None else "none"
    return Joint(name=name, type="slider", occurrence_one=one, occurrence_two="Base:1",
                 dofs=[SlideDof(axis=axis, value_mm=0.0, min_mm=lo, max_mm=hi, limits=limits)])


def make_robot() -> RobotDef:
    def part(pid, *solids):
        return PartDef(id=pid, name=pid.title(), bodies=[BodyDef(name=f"Body{k + 1}", material=ALU, solid=s) for k, s in enumerate(solids)])

    h = 45 / math.sqrt(2)  # the needle's half length along x and along y
    w = 1 / math.sqrt(2)
    needle = prism("xy", [(-h + w, -h - w), (h + w, h - w), (h - w, h + w), (-h - w, -h + w)], -1, 1)
    parts = [
        part("base", box((-200, -200, -20), (400, 400, -10))),
        part("post", box((20, 0, 1), (60, 20, 21))),
        part("slider", box((0, 0, 1), (20, 20, 21))),
        part("bush", cut(box((0, 60, 1), (20, 80, 21)), cyl_x(-1, 21, 70, 11, 5.0))),
        part("rod", cyl_x(-40, 60, 70, 11, 5.02)),
        part("cart", box((0, 200, 1), (20, 220, 21))),
        part("gate", box((100, 300, 1), (120, 320, 21))),
        part("block", box((-50, -5, -5), (50, 5, 5))),
        part("needle", needle),
        part("vault", box((300, 0, 1), (340, 40, 41))),
        part("twin", box((310, 10, 11), (314, 14, 15)), box((350, 10, 11), (360, 20, 21))),
        part("wagon", box((300, 200, 1), (310, 210, 11))),
    ]
    turn = np.eye(4)
    c = math.sqrt(0.5)
    turn[:2, :2] = [[c, c], [-c, c]]  # -45 deg about z
    at = tf.translation(0, 150, 20)
    place = {"block": at, "needle": at @ turn}
    occs = [OccurrenceDef(id=f"{p.name}:1", name=f"{p.name}:1", part=p.id, grounded=p.id == "base",
                          placement=tf.to_flat(place.get(p.id, np.eye(4)))) for p in parts]
    joints = [
        _slide("Slide", "Slider:1", (1, 0, 0), -50.0, 30.0),
        _slide("Rod", "Rod:1", (1, 0, 0), -20.0, 20.0),
        _slide("Cart", "Cart:1", (1, 0, 0), 0.0, 100.0),
        _slide("Gate", "Gate:1", (0, 1, 0), -100.0, 0.0),
        _slide("Wagon", "Wagon:1", (1, 0, 0), None, None),
    ]
    return RobotDef(
        name="silent", documents=[SourceDocument(key="root", name="silent", version=1, saved_at="2026-12-10T09:00:00Z", is_root=True)],
        default_material="Steel", materials=[MaterialDef(name=ALU, density_g_per_cm3=2.68), MaterialDef(name="Steel", density_g_per_cm3=7.85)],
        parts=parts, occurrences=occs, joints=joints, poses=[])


@pytest.fixture(scope="module")
def snap(tmp_path_factory):
    from jig.snapshot.loader import load
    from jig.testrobot.write import write_robot

    out: Path = tmp_path_factory.getbasetemp() / "robots" / "silent"
    if not (out / "snapshot" / "manifest.json").is_file():
        write_robot(make_robot(), out / "snapshot", imported_at="2026-12-16T00:00:00Z")
        truth = GroundTruth(robot="silent", variant="custom", faults_enabled=[], faults=[], rules={}, intended_contacts=[], clean_claims={})
        (out / "ground-truth.json").write_text(truth.model_dump_json(indent=2), encoding="utf-8")
    return load(out / "snapshot")


def _fails_for(monkeypatch, when) -> None:
    """What two parts share cannot be told (neither kernel nor meshes) wherever when() is true."""
    real = shared.between
    monkeypatch.setattr(shared, "between", lambda a, b, **kw: shared.Overlap(a, b, "unknown", math.nan, why="patched") if when(a, b) else real(a, b, **kw))


def _kinds(rep) -> dict[str, dict]:
    return {u["kind"]: u for u in rep.unknowns}


# ---------------------------------------------------------------- two joints at once


PAIR = {"Cart:1", "Gate:1"}


def test_two_joint_clash_is_found(snap):
    r = audit.run(snap, checks=["combined"], focus=["Cart:1"], workers=1)
    (f,) = [f for f in r.findings if f["check"] == "combined"]
    assert set(f["parts"]) == PAIR and f["severity"] == "blocker"
    assert f["numbers"]["max_overlap_volume_mm3"] == pytest.approx(20**3, rel=1e-3)
    assert "combined_search_not_finished" not in _kinds(r) and r.checked["combined"]["not_settled"] == []


def test_a_kernel_that_fails_in_the_two_joint_search_is_an_unknown(snap, monkeypatch):
    _fails_for(monkeypatch, lambda a, b: True)
    r = audit.run(snap, checks=["combined"], focus=["Cart:1"], workers=1)
    assert not [f for f in r.findings if f["severity"] == "blocker"]
    u = _kinds(r)["combined_search_not_finished"]
    assert set(u["parts"]) == PAIR and "kernel" in u["summary"] and "boolean failed" in u["reason"]
    assert u["numbers"]["failed_booleans"] > 0 and "evaluations_per_pair" not in u["numbers"]
    assert [set(p) for p in r.checked["combined"]["not_settled"]] == [PAIR]
    assert not r.checked["combined"]["closest_without_clash"]


def test_a_clash_found_beside_failed_booleans_is_still_a_clash(snap, monkeypatch):
    n = iter(range(10**9))
    _fails_for(monkeypatch, lambda a, b: next(n) % 3 == 0)
    r = audit.run(snap, checks=["combined"], focus=["Cart:1"], workers=1)
    (f,) = [f for f in r.findings if f["check"] == "combined"]
    assert f["severity"] == "blocker" and f["numbers"]["max_overlap_volume_mm3"] > 100
    assert "combined_search_not_finished" not in _kinds(r)


class _Field:
    """Stands in for combined.Pair2: a distance over the two joints' values, and a volume at zero."""

    dist_at = None
    vol_at = staticmethod(lambda x, y: 1.0)

    def __init__(self, ctx, d1, d2, a, b):
        self.r1 = self.r2 = (-90.0, 90.0)
        self.full1 = self.full2 = False
        self.evals = self.exact_evals = self.booleans = self.failed_booleans = 0

    def dist(self, x, y, window, exact=False):
        self.evals += 1
        return NS(distance_mm=type(self).dist_at(x, y), exact=True, point_a=np.zeros(3), point_b=np.zeros(3))

    def vol(self, x, y):
        self.booleans += 1
        return type(self).vol_at(x, y) if type(self).dist_at(x, y) <= 1e-7 else 0.0

    def common(self, x, y):
        v = self.vol(x, y)
        return NS(volume_mm3=v, overlapping=v > 1e-3, centre=lambda: np.zeros(3),
                  depth=lambda: NS(depth_mm=1.0, exact=True, point_from=np.zeros(3), point_to=np.zeros(3)))


def _search(monkeypatch, dist, vol=lambda x, y: 1.0, floor=0.0):
    class F(_Field):
        dist_at = staticmethod(dist)
        vol_at = staticmethod(vol)

    monkeypatch.setattr(combined, "Pair2", F)
    monkeypatch.setattr(combined, "dof_by_label", lambda c, label: None)
    opt = NS(combined_resolution_mm=2.0, volume_tol_mm3=1e-3, contact_tol_mm=0.05)
    return combined.search_task(NS(opt=opt), ("1", "2", "a", "b", 1.0, 1.0, floor))


def _wall(x, y, half=(7.0, 3.0), gap=1.0):
    """Near (gap) but never touching over a patch, further away outside it."""
    return gap + max(abs(x + 40) - half[0], 0.0) + max(abs(y + 40) - half[1], 0.0)


P = (-90 + 36 * 3 + 9.0, -90 + 36 * 3 + 9.0)  # a corner shared by four leaves: no centre is on it


def test_a_clash_beyond_the_twenty_nearest_leaves_is_found(monkeypatch):
    dip = lambda x, y: max(abs(x - P[0]) + abs(y - P[1]) - 0.4, 0.0)
    r = _search(monkeypatch, lambda x, y: min(_wall(x, y), dip(x, y)))
    assert r["clash"] is not None and r["clash"]["worst"] == pytest.approx(P, abs=0.5)
    clear = _search(monkeypatch, lambda x, y: min(_wall(x, y), dip(x, y) + 1.2))
    assert clear["clash"] is None and clear["unrefined"] == clear["unsettled"] == 0 and not clear["exhausted_budget"]


def test_leaves_left_when_the_evaluations_run_out_are_counted(monkeypatch):
    r = _search(monkeypatch, lambda x, y: _wall(x, y, half=(24.0, 24.0), gap=0.2))
    assert r["clash"] is None and not r["exhausted_budget"] and r["unrefined"] > 0
    assert not combined._settled(r)
    r = _search(monkeypatch, lambda x, y: _wall(x, y, half=(16.0, 16.0)))  # 1 mm apart over hundreds of leaves: proven clear
    assert r["unrefined"] == 0 and combined._settled(r)


def test_a_clash_beside_the_centre_of_a_touching_leaf_is_found(monkeypatch):
    """The parts slide along each other everywhere (distance 0) and share volume only round P."""
    near = lambda x, y: abs(x - P[0]) + abs(y - P[1])
    flat = lambda x, y: max(near(x, y) - 6.0, 0.0)
    r = _search(monkeypatch, flat, vol=lambda x, y: 5.0 if near(x, y) < 0.5 else 0.0)
    assert r["clash"] is not None
    r = _search(monkeypatch, flat, vol=lambda x, y: 0.0)
    assert r["clash"] is None and combined._settled(r)


def test_two_joints_that_bring_parts_into_contact_are_a_clearance_of_zero(monkeypatch):
    r = _search(monkeypatch, lambda x, y: abs(x - 20.0) + abs(y - 10.0), vol=lambda x, y: 0.0, floor=3.0)
    assert r["clash"] is None and r["closest"]["distance_mm"] < 0.05 and r["closest"]["point_a"] is not None


# ---------------------------------------------------------------- named and given poses


def _pose(snap, pose, *focus):
    r = audit.run(snap, checks=["interference"], poses=[pose], focus=list(focus) or None, workers=1)
    return r, [f for f in r.findings if f["pose"] == pose]


def test_a_pair_that_touches_when_saved_is_checked_in_a_pose(snap):
    r, hit = _pose(snap, {"Slide": 15.0}, "Slider:1")
    (f,) = hit
    assert set(f["parts"]) == {"Slider:1", "Post:1"} and f["severity"] == "blocker"
    assert f["numbers"]["overlap_volume_mm3"] == pytest.approx(15 * 20 * 20, rel=1e-6)
    assert f["numbers"]["overlap_depth_mm"] == pytest.approx(15.0, abs=0.01)
    r, hit = _pose(snap, {"Slide": -1.0}, "Slider:1")  # 1 mm off the part it rests against: joined, no clearance
    assert hit == [] and r.checked["given_poses"][0]["joined_pairs_tested"] == 1


def test_a_press_fit_that_slides_in_its_bore_is_the_same_overlap(snap):
    r, hit = _pose(snap, {"Rod": 15.0}, "Rod:1")
    assert hit == [] and r.checked["given_poses"][0]["overlaps_as_in_saved_pose"] == 1


def test_a_deeper_overlap_than_the_saved_one_is_reported(snap):
    """The rod pushed across its bore: it already overlaps the bush, by 0.02 mm."""
    ctx = Ctx(snap, Options(workers=1))
    from jig.audit.checks import poses

    p = ctx.pair("Bush:1", "Rod:1")
    assert p.kind == "press_fit"
    Pa, Pb = ctx.placement(p.a), ctx.placement(p.b)
    up = tf.translation(0, 0, 0.5) @ Pb
    for place, same in ((Pb, True), (up, False)):
        for points in (p.overlap_points, None):  # sent along with the pair, or found again where it is measured
            assert poses._as_saved(ctx, p.a, p.b, (p.overlap_mm3, points, None), shared.overlap(ctx, p.a, p.b, Pa, place), Pa, place) is same


def test_a_kernel_that_fails_in_a_pose_is_an_unknown(snap, monkeypatch):
    saved = Ctx(snap, Options(workers=1))
    saved.pairs()
    monkeypatch.setattr(Ctx, "pairs", lambda self: saved._pairs)
    _fails_for(monkeypatch, lambda a, b: True)
    for pose, pair in (({"Slide": 15.0}, {"Slider:1", "Post:1"}), ({"Cart": 100.0, "Gate": -90.0}, PAIR)):
        from jig.audit.checks import poses
        from jig.audit.report import Report

        rep = Report()
        poses.run(saved, rep, set(), [pose])
        (u,) = [u for u in rep.unknowns if u["kind"] == "pose_pairs_not_measured"]
        assert pair <= set(u["parts"]) and "kernel" in u["summary"] and "failed" in u["reason"]
        assert not [f for f in rep.findings if f["severity"] == "blocker"]


def test_a_pair_not_measured_when_saved_is_an_unknown_in_a_pose(snap):
    from jig.audit.checks import poses
    from jig.audit.report import Report

    ctx = Ctx(snap, Options(workers=1))
    ctx.pair("Post:1", "Slider:1").unmeasured = "overlap"
    rep = Report()
    poses.run(ctx, rep, set(), [{"Slide": 15.0}])
    (u,) = rep.unknowns
    assert u["kind"] == "pose_pairs_not_measured" and set(u["parts"]) == {"Slider:1", "Post:1"} and "not measured" in u["reason"]


# ---------------------------------------------------------------- one part inside another


def test_a_diagonal_rod_wholly_inside_a_block_is_found(snap):
    ctx = Ctx(snap, Options(workers=1))
    p = ctx.pair("Block:1", "Needle:1")
    assert p is not None and p.detail == {"inside": "Needle:1"}
    assert p.overlap_mm3 == pytest.approx(90 * 2 * 2, rel=1e-6)
    from jig.audit import contact

    assert contact.distance(ctx, "Block:1", "Needle:1", ctx.placement("Block:1"), ctx.placement("Needle:1"), 3.0).distance_mm == 0.0


def test_one_solid_of_a_part_inside_another_part_is_found(snap):
    p = Ctx(snap, Options(workers=1)).pair("Twin:1", "Vault:1")
    assert p is not None and p.overlap_mm3 == pytest.approx(4**3, rel=1e-6)  # that solid's volume, not the part's


def test_a_part_in_a_hollow_of_another_is_not_inside_it(snap):
    """The rod's box lies within reach of the bush's, and a slim rod in the bore touches nothing."""
    from jig.audit import contact

    ctx = Ctx(snap, Options(workers=1))
    away = tf.translation(100, 0, 0) @ ctx.placement("Rod:1")
    assert contact._inside(ctx, "Bush:1", "Rod:1", ctx.placement("Bush:1"), away) is None
    assert contact._inside(ctx, "Post:1", "Slider:1", ctx.placement("Post:1"), ctx.placement("Slider:1")) is None


def test_sheets_of_a_mesh_are_told_apart():
    from jig.audit import contact

    tet = np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0], [0, 0, 1]], float)
    t = np.array([[0, 1, 2], [0, 1, 3], [0, 2, 3], [1, 2, 3]])
    v = np.concatenate([tet[t].reshape(-1, 3), tet + 5])  # the first with a vertex per triangle corner
    got = contact._sheets(v, np.concatenate([np.arange(12).reshape(-1, 3), t + 12]))
    assert sorted(len(s) for s in got) == [4, 12]


# ---------------------------------------------------------------- the rest of the audit


def test_an_overlapping_pair_that_is_not_swept_is_an_unknown(snap):
    r = audit.run(snap, checks=["motion"], focus=["Rod:1"], workers=1)
    u = _kinds(r)["overlapping_pair_not_swept"]
    assert set(u["parts"]) == {"Rod:1", "Bush:1"} and u["joints"] == ["Rod"] and "press fit" in u["summary"]


def test_a_new_part_pressed_on_the_shaft_it_moves_with_is_not_unknown(snap):
    """A collar pressed on the rod: attached to it, they never move against each other. Attached to
    the base, the rod slides through it, and that was not measured."""
    from jig.pipeline import audit_adapter as ad
    from jig.snapshot.overlay import NewPart, Overlay
    from jig.testrobot.recipes import build

    collar = build(cut(cyl_x(48, 58, 70, 11, 9.0), cyl_x(47, 59, 70, 11, 5.0)))
    for to, status in (("Rod:1", []), ("Base:1", ["overlapping_pair_not_swept"])):
        ov = Overlay(snap, [NewPart("collar", "Collar", collar, tuple(np.eye(4).ravel()), attach_to=to)])
        occ = next(o for o in ov.occurrences if "ollar" in o)
        rep = ad.run_audit(ov, focus=[occ], poses=[{}, {"Rod": 5.0}], floor_mm=3.0)
        assert [u["kind"] for u in rep["unmeasured"]] == status, to
        assert not [f["summary"] for f in rep["findings"] if f["severity"] == "blocker"], to


def test_a_slide_with_no_limits_says_it_was_not_swept(snap):
    from jig.pipeline import audit_adapter as ad
    from jig.pipeline.fit import _unmeasured_for

    r = audit.run(snap, checks=["unknowns"], workers=1)
    (u,) = [u for u in r.unknowns if u["kind"] == "joint_no_limits"]
    assert u["numbers"]["not_swept"] == 1 and ad.is_unmeasured(u)
    rep = {"unmeasured": [u], "focus_joints": ["Wagon"]}
    assert _unmeasured_for(rep, ["Post:1"], set(), True) == [u]  # its parts can reach the new part: not a pass
    assert _unmeasured_for({**rep, "focus_joints": []}, ["Post:1"], set(), True) == []
    turning = {**u, "numbers": {}}  # a turning joint with no limits is swept a full turn
    assert not ad.is_unmeasured(turning)


def test_a_cut_part_list_says_how_many_there_are():
    from jig.audit.checks.unknowns import PARTS_CAP, _left_out
    from jig.pipeline import audit_adapter as ad

    many = [f"P{k}:1" for k in range(PARTS_CAP + 5)]
    u = {"parts": many[:PARTS_CAP], "numbers": _left_out(many, many[:2])}
    assert u["numbers"] == {"parts": PARTS_CAP + 5} and not ad.parts_list_complete(u)
    assert _left_out(many[:PARTS_CAP]) == {}


def test_bodies_that_do_not_match_the_solids_are_not_called_clear(snap, monkeypatch):
    from jig.audit.report import Report

    real = geom.solids
    monkeypatch.setattr(geom, "solids", lambda s: real(s) + real(s)[:1])
    rep, ctx = Report(), Ctx(snap, Options(workers=1))
    modelling._duplicates(ctx, rep, {})
    (u,) = rep.unknowns
    assert u["kind"] == "bodies_not_compared" and u["parts"] == ["Twin:1"]


def test_a_belt_the_kernel_cannot_split_is_measured_whole(clean_dir, monkeypatch):
    from jig.audit.checks.clearance import _belts
    from jig.audit.report import Report
    from jig.snapshot.loader import load

    ctx = Ctx(load(clean_dir / "snapshot"), Options(workers=1))
    ctx.pairs()
    monkeypatch.setattr(geom, "boolean_common", lambda a, b, **kw: geom.Common(math.nan, None, False, "patched"))
    out = _belts(ctx, Report(), 3.0, 5.0, {"bridged_pass_through": []})
    assert out and all([r["run"] for r in b["runs"]] == ["whole belt"] for b in out)
    assert any(b["runs"][0]["clearance_mm"] is not None or b["runs"][0]["nearest"] is None for b in out)


def test_pulleys_and_gears_with_no_round_face_are_unknowns(clean_dir, monkeypatch):
    from jig.audit.checks import clearance, drivetrain
    from jig.audit.report import Report
    from jig.snapshot.loader import load

    ctx = Ctx(load(clean_dir / "snapshot"), Options(workers=1))
    for mod in (clearance, drivetrain):
        monkeypatch.setattr(mod, "pulley_axis", lambda c, o: None)
    rep = Report()
    drivetrain.run(ctx, rep, set())
    assert "belt_length_not_checked" in _kinds(rep)
    assert all("runs_note" in b for b in clearance._belts(ctx, rep, 3.0, 5.0, {"bridged_pass_through": []}))
