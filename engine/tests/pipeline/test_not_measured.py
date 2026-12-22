"""A clearance beside motion nobody measured is unknown, never a pass: a closed loop (which Jig cannot
move) and a robot part the import could not read. A suppressed joint and a named pose that cannot be
set are said. The audit is the real one.

A parallel linkage about axes along X: cranks of 60 mm on pivots at (y, z) = (0, 0) and (100, 0), and a
bar between their tips, at x 12..20. A crank's tip is 60 mm from its pivot and the bar's furthest corner
110.1 mm from a tip, so no point of the bar is ever more than 170.1 mm from either pivot."""

from __future__ import annotations

import math
import shutil

import numpy as np
import pytest

from jig import audit
from jig.pipeline import moving
from jig.pipeline.reach import Reach, can_reach
from jig.snapshot import transforms as tf
from jig.snapshot.loader import load
from jig.snapshot.models import Joint, RotateDof, SlideDof, SourceDocument
from jig.testrobot.definition import (
    BodyDef,
    MaterialDef,
    OccurrenceDef,
    PartDef,
    RobotDef,
)
from jig.testrobot.recipes import box

from .test_moving_contacts import _check, _raw

LOOP = ["A", "B", "C", "D"]
CRANKS = ["Crank A:1", "Crank B:1", "Bar:1"]


def _turn(name, one, two, y, z, suppressed=False, axis=(1, 0, 0), lim=80.0):
    return Joint(name=name, type="revolute", occurrence_one=one, occurrence_two=two, suppressed=suppressed,
                 dofs=[RotateDof(axis=axis, origin_mm=(0, y, z), value_deg=0.0, min_deg=-lim, max_deg=lim, limits="both")])


def _robot(two_grounds=False) -> RobotDef:
    solids = {
        "base": box((-250, -250, -120), (250, 250, -110)),
        "crank-a": box((0, -5, -5), (10, 5, 65)),
        "crank-b": box((0, 95, -5), (10, 105, 65)),
        "bar": box((12, -5, 55), (20, 110, 65)),
        "flap": box((200, -5, 0), (210, 5, 60)),
        "arm": box((-210, -5, 0), (-200, 5, 60)),
        "mast": box((-100, 200, 0), (-90, 210, 60)),
        "ground": box((30, 95, -5), (40, 105, 5)),
    }
    if not two_grounds:
        solids.pop("ground")
    parts = [PartDef(id=k, name=k.replace("-", " ").title(), bodies=[BodyDef(name="Body1", material="Steel", solid=s)]) for k, s in solids.items()]
    return RobotDef(
        name="linkage", documents=[SourceDocument(key="root", name="linkage", version=1, saved_at="2026-12-10T09:00:00Z", is_root=True)],
        default_material="Steel", materials=[MaterialDef(name="Steel", density_g_per_cm3=7.85)], parts=parts,
        occurrences=[OccurrenceDef(id=f"{p.name}:1", name=f"{p.name}:1", part=p.id, grounded=p.id in ("base", "ground"),
                                   placement=tf.to_flat(np.eye(4))) for p in parts],
        joints=[_turn("A", "Crank A:1", "Base:1", 0, 0), _turn("B", "Crank B:1", "Ground:1" if two_grounds else "Base:1", 100, 0),
                _turn("C", "Bar:1", "Crank A:1", 0, 60), _turn("D", "Bar:1", "Crank B:1", 100, 60),
                _turn("Flap", "Flap:1", "Base:1", 0, 0, suppressed=True), _turn("Arm", "Arm:1", "Base:1", 0, 0, lim=10.0)],
        poses=[])


def _write(tmp_path_factory, name, **kw):
    from jig.testrobot.write import write_robot

    out = tmp_path_factory.getbasetemp() / "robots" / name / "snapshot"
    write_robot(_robot(**kw), out, imported_at="2026-12-16T00:00:00Z")
    return load(out)


@pytest.fixture(scope="module")
def linkage(tmp_path_factory):
    return _write(tmp_path_factory, "linkage")


def _copy(snap, tmp_path):
    out = tmp_path / "copy" / "snapshot"
    shutil.copytree(snap.root, out)
    return out


def _at(x, y, z, w=10):
    return box((x, y, z), (x + w, y + w, z + w))


ABOVE = _at(12, 40, 70, 8)  # 5 mm above the bar


@pytest.mark.parametrize(("solid", "reached"), [
    (ABOVE, True),
    (_at(12, -60, 0, 8), True),  # clear as drawn; a crank turned that way brings the bar to it
    (_at(12, 280, 0, 8), False),  # 180 mm from the nearer pivot
    (_at(12, -170, 0, 8), False),  # within 170 mm of pivot A, but 262 mm from pivot B
    (_at(40, 40, 60), False),  # beside the linkage along its axes
], ids=["above-the-bar", "in-its-way", "far", "only-one-pivot-reaches", "beside"])
def test_a_clearance_a_closed_loop_can_reach_is_unknown(linkage, tmp_path, solid, reached):
    raw, _ = _raw(tmp_path)
    res = _check(linkage, raw, solid)
    if not reached:
        assert res["status"] == "pass", res.get("message")
        return
    assert res["status"] == "unknown"
    (u,) = res["measured"]["not_measured"]
    assert u["kind"] == "closed_loop_not_swept" and u["joints"] == LOOP
    assert "closed loop" in res["message"] and "named poses" in res["message"] and "on the robot" in res["message"]


@pytest.mark.parametrize(("solid", "says"), [
    (_at(-90, 215, 0), "no part that moves against it comes within 5 mm through the motions, nor is one within 50 mm"),  # 5 mm from the fixed mast
    (_at(-185, -5, 20), "The nearest part that moves against it is Arm:1, 15.00 mm from Ring:1"),
], ids=["only-a-fixed-one", "a-moving-one"])
def test_the_note_speaks_of_parts_that_move_against_the_new_one(linkage, tmp_path, solid, says):
    raw, _ = _raw(tmp_path)
    res = _check(linkage, raw, solid)
    assert res["status"] == "pass" and says in res["note"]
    assert res["note"].endswith("Parts fixed to the same body, or standing still like it, were not looked at here.")
    assert "nothing comes within" not in res["note"] and "no robot part" not in res["note"]


def test_the_nearest_part_of_the_loop_is_named(linkage, tmp_path):
    raw, _ = _raw(tmp_path)
    assert "as drawn Bar:1 is nearest, about 5 mm away" in _check(linkage, raw, ABOVE)["message"]


def test_a_new_part_on_the_loop_is_unknown(linkage, tmp_path):
    raw, _ = _raw(tmp_path, attach="Bar:1")
    assert _check(linkage, raw, _at(20, 40, 57, 6))["measured"]["not_measured"][0]["kind"] == "closed_loop_not_swept"


def test_a_clash_beside_a_loop_stays_a_fail(linkage, tmp_path):
    raw, _ = _raw(tmp_path)
    assert _check(linkage, raw, _at(12, 40, 60, 8))["status"] == "fail"


def test_a_named_pose_is_listed_and_does_not_settle_the_whole_range(linkage, tmp_path):
    from jig.snapshot import team

    out = _copy(linkage, tmp_path)
    team.set_pose(out, "Folded", {"A": 30.0, "B": 30.0, "C": -30.0, "D": -30.0}, kind="other")
    raw, _ = _raw(tmp_path)
    res = _check(load(out), raw, _at(12, 40, 100, 8))
    assert res["status"] == "unknown" and "Only the named poses 'Folded' were checked" in res["message"]
    # and that pose really is checked: the bar's lower edge is at z 47 there, its top at 57
    hit = _check(load(out), raw, _at(12, 60, 45, 8))
    assert hit["status"] == "fail"


def test_an_accepted_risk_names_every_part_it_covers(linkage, tmp_path):
    raw, src = _raw(tmp_path)

    def accept(*parts):
        return {**raw, "accepted": [{"id": "A1", "requirement": "R1", "parts": ["ring", *parts], "numbers": {"clearance_mm": 6.0}, "accepted_by": "user",
                                     "accepted_on": "2026-12-21", "reason": "6 mm at the closest, measured by hand", "source": src}]}

    res = _check(linkage, accept(*CRANKS), ABOVE)
    assert res["status"] == "accepted" and res["accepted"] == ["A1"]
    assert "closed loop" in res["message"] and "measured by hand" in res["message"]
    assert _check(linkage, accept("Crank A:1"), ABOVE)["status"] == "unknown"


def test_an_accepted_overlap_and_an_accepted_linkage_are_both_said(linkage, tmp_path):
    """One new part 1 mm into the arm (which a joint moves) and 5 mm above the linkage's bar."""
    from jig.pipeline.results import stage_summary
    from jig.testrobot.recipes import union

    raw, src = _raw(tmp_path)
    solid = union(box((-210, 40, 70), (20, 48, 78)), box((-210, 4, 50), (-200, 48, 78)))

    def risk(i, parts, numbers, why):
        return {"id": i, "requirement": "R1", "parts": ["ring", *parts], "numbers": numbers, "accepted_by": "user", "accepted_on": "2026-12-21", "reason": why, "source": src}

    arm = risk("A1", ["Arm:1"], {"overlap_depth_mm": 1.0, "overlap_volume_mm3": 100.0}, "the arm is filed down there")
    bar = risk("A2", CRANKS, {"clearance_mm": 5.0}, "measured by hand")
    both = _check(linkage, {**raw, "accepted": [arm, bar]}, solid)
    assert both["status"] == "accepted" and both["accepted"] == ["A1", "A2"], both["message"]
    grows, loop = both["accepted_not_swept"]
    assert "Whether it grows while Arm moves was not checked" in grows["text"]
    assert loop["text"].startswith("Accepted without a measurement (A2, by user on 2026-12-21: measured by hand).") and "closed loop" in loop["text"]
    assert "filed down" in both["message"] and "measured by hand" in both["message"]
    short = stage_summary("fit", [both], status="pass", counts={}, rerun=[], time_s=0.0)
    assert [x["text"] for x in short["accepted_not_swept"]] == [grows["text"], loop["text"]]
    # with one of them not accepted, the other is still said
    only_arm = _check(linkage, {**raw, "accepted": [arm]}, solid)
    assert only_arm["status"] == "unknown" and "closed loop" in only_arm["message"]
    assert [x["text"] for x in only_arm["accepted_not_swept"]] == [grows["text"]]
    only_bar = _check(linkage, {**raw, "accepted": [bar]}, solid)
    assert only_bar["status"] == "fail" and [x["text"] for x in only_bar["accepted_not_swept"]] == [loop["text"]]


def test_a_loop_through_two_grounded_parts_is_one(tmp_path_factory, tmp_path):
    snap = _write(tmp_path_factory, "linkage-2", two_grounds=True)
    assert Reach(snap).in_loops() == set(LOOP)
    # nothing is swept at places the linkage cannot be in, and the unknown says which two parts and what to do
    rep = audit.run(snap, checks=["motion", "combined", "unknowns"], workers=1)
    assert not [f for f in rep.findings if set(f["parts"]) & set(CRANKS)]
    alone = {u["joints"][0]: u for u in rep.unknowns if u["kind"] == "joint_not_movable_alone"}
    assert sorted(alone) == LOOP
    for u in alone.values():
        assert "Base:1 and Ground:1" in u["summary"] and "unground the other" in u["summary"] and {"Base:1", "Ground:1"} <= set(u["parts"])
    raw, _ = _raw(tmp_path)
    res = _check(snap, raw, ABOVE)
    assert res["status"] == "unknown" and "unground the other in Fusion" in res["message"]


def test_an_old_audit_with_other_moves_is_not_carried_over(linkage, tmp_path):
    """The moves of a joint can change with no change to the joint: another part was grounded."""
    import json

    from jig.audit.incremental import audit_since

    snap = load(_copy(linkage, tmp_path))
    old = audit_since(snap, _report(tmp_path, snap), workers=1, checks=["motion"])
    assert old.checked["incremental"]["full"] is False and old.checked["incremental"]["joints_changed"] == []
    path = tmp_path / "old.json"
    rep = json.loads(path.read_text(encoding="utf-8"))
    rep["checked"]["signatures"]["joint_moves"]["Arm"] = ["Arm:1", "Mast:1"]
    path.write_text(json.dumps(rep), encoding="utf-8")
    assert audit_since(snap, path, workers=1, checks=["motion"]).checked["incremental"]["joints_changed"] == ["Arm"]


def _report(tmp_path, snap):
    import json

    from jig.audit.incremental import settings, signatures

    rep = audit.run(snap, checks=["motion"], workers=1)
    rep.checked["signatures"] = signatures(snap)
    rep.checked["settings"] = settings(["motion"], 3.0, 5.0, None, ("reference", "removed"))
    path = tmp_path / "old.json"
    path.write_text(json.dumps({"findings": rep.findings, "unknowns": rep.unknowns, "checked": rep.checked}, default=str), encoding="utf-8")
    return path


def test_the_bound_never_excludes_a_place_the_linkage_reaches(linkage):
    """Every pose of the linkage, against blocks all round it: wherever a part of it comes, the bound
    says it can."""
    g = Reach(linkage)
    ways = g.ways(g.node("Base:1"))
    mesh = {o: moving._mesh(linkage, o).reshape(-1, 3) for o in CRANKS}
    for deg in range(-180, 180, 5):
        s, c = math.sin(math.radians(deg)), math.cos(math.radians(deg))
        rot = np.array([[1, 0, 0], [0, c, -s], [0, s, c]])
        lift = rot @ np.array([0, 0, 60.0]) - np.array([0, 0, 60.0])  # the bar keeps its direction
        pivot_b = np.array([0, 100.0, 0])
        now = {"Crank A:1": mesh["Crank A:1"] @ rot.T, "Crank B:1": (mesh["Crank B:1"] - pivot_b) @ rot.T + pivot_b, "Bar:1": mesh["Bar:1"] + lift}
        for o, pts in now.items():
            for p in pts:
                assert can_reach(ways[g.node(o)], mesh[o], np.array([[p, p + 1e-6, p - 1e-6]]), 1e-3), (o, deg)


def test_skew_axes_and_slides_are_bounded_or_not_at_all():
    """Two turns about crossed axes and a slide of 10 mm: 50 + 10 + the part's 5 mm; an endless slide: no bound."""
    class G:
        def __init__(self, hi):
            self.roots, self.link_members, self.ids = [0], [["g"], ["a"], ["b"], ["c"]], {"g": 0, "a": 1, "b": 2, "c": 3}
            slide = Joint(name="S", type="slider", occurrence_one="c", occurrence_two="b",
                          dofs=[SlideDof(axis=(0, 1, 0), value_mm=0.0, min_mm=0.0 if hi else None, max_mm=hi, limits="both" if hi else "none")])
            js = [_turn("P", "a", "g", 0, 0), _turn("Q", "b", "a", 50, 0, axis=(0, 0, 1)), slide]
            self.joints = {j.name: j for j in js}
            self.edges = {0: [("P", 1)], 1: [("P", 0), ("Q", 2)], 2: [("Q", 1), ("S", 3)], 3: [("S", 2)]}

        def link_index(self, o):
            return self.ids[o]

    class Ov:
        def __init__(self, hi):
            self.graph = G(hi)

    P = np.array([[0.0, 55.0, 0.0], [0.0, 50.0, 0.0]])

    def at(r):
        return np.array([[[r, 0, 0], [r + 1, 0, 0], [r, 0, 0.1]]], float)

    g = Reach(Ov(10.0))
    ways = g.ways(g.node("g"))[g.node("c")]
    assert can_reach(ways, P, at(64.9), 0.0) and not can_reach(ways, P, at(65.1), 0.0)
    endless = Reach(Ov(None))
    assert can_reach(endless.ways(endless.node("g")).get(endless.node("c"), []), P, at(1e6), 0.0)


# ---------------------------------------------------------------- said, not judged


@pytest.mark.parametrize(("solid", "said"), [(_at(200, 40, 0), True), (_at(200, 80, 0), False)], ids=["reached", "far"])
def test_a_suppressed_joint_that_could_reach_is_said(linkage, tmp_path, solid, said):
    raw, _ = _raw(tmp_path)
    res = _check(linkage, raw, solid)
    assert res["status"] == "pass", res.get("message")
    rows = res.get("positions_not_checked", [])
    assert [x["joint"] for x in rows] == (["Flap"] if said else [])
    assert all("is suppressed in the CAD" in x["text"] and "Flap:1 could reach Ring:1" in x["text"] for x in rows)


@pytest.mark.parametrize(("solid", "said"), [(_at(-210, 40, 0), True), (_at(-210, 80, 0), False)], ids=["reached", "far"])
def test_a_named_pose_that_cannot_be_set_is_said(linkage, tmp_path, solid, said):
    from jig.snapshot.models import NamedPose
    from jig.snapshot.store import TEAM, read_team, write_json

    out = _copy(linkage, tmp_path)
    t = read_team(out)
    t.poses = [NamedPose(name="Deployed", kind="deployed", values={"Arm": 90.0}, source="team")]  # past its limit, after a re-import
    write_json(out / TEAM, t)
    raw, _ = _raw(tmp_path)
    res = _check(load(out), raw, solid)
    assert res["status"] == "pass", res.get("message")
    rows = res.get("positions_not_checked", [])
    assert [x["pose"] for x in rows] == (["Deployed"] if said else [])
    assert all("'Deployed' cannot be set in the CAD" in x["text"] and "Arm:1 could reach Ring:1" in x["text"] for x in rows)


# ---------------------------------------------------------------- a neighbour the import could not read


def _unread(snap, tmp_path, part, source=True):
    from jig.snapshot import store
    from jig.snapshot.prepare import prepare

    out = _copy(snap, tmp_path)
    (out / "parts" / f"{part}.step").write_text("not a step file", encoding="utf-8")
    if not source:
        s = store.read_structure(out)
        next(c for c in s.components if c.id == part).source = None
        store.write_json(out / store.STRUCTURE, s)
    prepare(out)
    return load(out)


@pytest.mark.parametrize(("part", "source", "solid", "says"), [
    ("mast", True, _at(-98, 202, 20, 4), "as drawn their boxes meet"),  # wholly inside the part that was not read
    ("mast", True, _at(-88, 200, 0), "about 2 mm away"),
    ("mast", True, _at(-60, 200, 0), None),
    ("mast", False, _at(-60, 200, 0), "Its size is not known either"),
    ("arm", True, _at(-210, 40, 0), "its joints could bring it nearer"),
    ("arm", True, _at(-210, 90, 0), None),
], ids=["inside", "near", "far", "size-unknown", "its-joint-reaches", "its-joint-does-not"])
def test_a_neighbour_that_was_not_read_makes_the_clearance_unknown(linkage, tmp_path, part, source, solid, says):
    raw, _ = _raw(tmp_path)
    res = _check(_unread(linkage, tmp_path, part, source), raw, solid)
    if says is None:
        assert res["status"] == "pass", res.get("message")
        return
    assert res["status"] == "unknown"
    (u,) = res["measured"]["not_measured"]
    assert u["kind"] == "neighbour_not_read" and says in res["message"] and "never compared" in res["message"]


def _driver(z, src):  # along Y past the mast (x -100..-90, y 200..210, z 0..60), 10 mm wide
    return {"id": "R2", "kind": "tool_access", "source": src, "screws": [{"name": "s1", "frame": "robot", "part": "ring", "head_point_mm": [-95, 150, z],
                                                                       "axis": [0, 1, 0], "driver_diameter_mm": 6, "driver_length_mm": 100}]}


def test_a_driver_past_an_unread_part_is_unknown(linkage, tmp_path):
    from jig.pipeline import fit
    from jig.pipeline.brief import validate_data
    from jig.testrobot.recipes import build

    raw, src = _raw(tmp_path)
    seen = {}
    for name, snap in (("read", linkage), ("unread", _unread(linkage, tmp_path, "mast"))):
        for z in (30, 90):  # through it, and 27 mm above it
            brief = validate_data({**raw, "requirements": [_driver(z, src)]})
            shapes = {"ring": build(_at(-98, 130, z - 5))}
            res = fit.check_tool_access(brief.requirements[0], fit.FitContext(brief, fit.make_overlay(snap, brief, shapes), shapes))
            seen[name, z] = res["status"]
            if (name, z) == ("unread", 30):
                assert "Mast:1 at screw s1" in res["message"] and res["measured"]["not_read"] == ["Mast:1 at screw s1"]
    assert seen == {("read", 30): "fail", ("read", 90): "pass", ("unread", 30): "unknown", ("unread", 90): "pass"}


def test_a_keep_out_zone_with_an_unread_part_is_unknown(linkage, tmp_path):
    from jig.pipeline import fit
    from jig.pipeline.brief import validate_data
    from jig.testrobot.recipes import build, cut, cyl_y

    raw, src = _raw(tmp_path)
    solid = cut(box((-105, 150, 20), (-85, 160, 40)), cyl_y(149, 161, -95, 30, 2.2))
    a = raw["parts"][0]
    point = {"name": "P1", "position_mm": [-95, 150, 30], "axis": [0, 1, 0], "hole_diameter_mm": {"ring": 4.4, "lid": 4.4},
             "keepout": {"radius_mm": 5, "from_mm": 12, "to_mm": 70}}
    brief = validate_data({**raw, "parts": [a, {**a, "id": "lid", "name": "Lid", "file": "lid.yaml"}],
                           "interfaces": [{"id": "I1", "name": "joint", "parts": ["ring", "lid"], "points": [point], "source": src}]})
    shapes = {"ring": build(solid), "lid": build(solid)}
    for snap, status in ((linkage, "fail"), (_unread(linkage, tmp_path, "mast"), "unknown")):
        res = fit.check_shared_interface(brief.interfaces[0], fit.FitContext(brief, fit.make_overlay(snap, brief, shapes), shapes))
        assert res["status"] == status, res
        assert "Mast:1" in res["message"]


def _old_with_a_gap(snap, tmp_path, part, cut_above):
    """The snapshot as a format 1.0 one: no exact boxes, and this part's coarse mesh without its triangles
    that reach above cut_above, so that its box ends below them."""
    from jig.snapshot import store

    out = _copy(snap, tmp_path)
    s = store.read_structure(out)
    T = np.array(np.load(out / store.MESH_TRIANGLES))
    V = np.load(out / store.MESH_VERTICES)
    for c in s.components:
        if c.geometry is not None:
            c.geometry.box_min_mm = c.geometry.box_max_mm = None
        if c.id == part:
            m = c.geometry.mesh
            mine = T[m.triangle_start:m.triangle_start + m.triangle_count]
            v = np.array(V[m.vertex_start:m.vertex_start + m.vertex_count])
            keep = mine[(v[mine][:, :, 2] <= cut_above).all(axis=1)]
            T[m.triangle_start:m.triangle_start + len(keep)] = keep
            m.triangle_count = len(keep)
            used = v[np.unique(keep)]
            m.bbox_min_mm, m.bbox_max_mm = tuple(map(float, used.min(axis=0))), tuple(map(float, used.max(axis=0)))
    np.save(out / store.MESH_TRIANGLES, T)
    store.write_json(out / store.STRUCTURE, s)
    m = store.read_manifest(out)
    m.format_version = "1.0"
    store.write_json(out / store.MANIFEST, m)
    return load(out)


def test_a_neighbour_with_a_gap_in_an_old_snapshot_makes_the_clearance_unknown(linkage, tmp_path):
    raw, _ = _raw(tmp_path)
    inside = _at(-98, 202, 40, 4)  # in the mast, above what is left of its mesh
    old = _old_with_a_gap(linkage, tmp_path, "mast", cut_above=0.0)
    res = _check(old, raw, inside)
    assert res["status"] == "unknown", res
    (u,) = [u for u in res["measured"]["not_measured"] if u["kind"] == "neighbour_box_not_known"]
    assert "Mast:1" in u["names"] and "snapshot prepare" in res["message"]
    assert _check(linkage, raw, inside)["status"] == "fail"  # prepared by this version it is seen for what it is
