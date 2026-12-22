"""What the fit stage cannot decide about moving parts is said, not passed over: a new part that
touches a part moving against it (a bearing, or a rub?), and a joint locked at one value in the CAD
whose parts could reach a new part. The audit is the real one, on a small robot worked out here:

    shaft   r 5 along X at y 0, z 50, turns about its own axis (joint Shaft)
    sled    box x 0..40, y 100..140, z 0..20, slides along X (joint Sled)
    arm     box x 200..210, y -5..5, z 0..60, locked at 0 deg about the X axis through z 0 (joint Arm)
    drawer  box x 300..340, y 100..140, z 0..20, locked at 0 mm along X (joint Drawer)
    race    a bearing: ring r 8 to 5 round the shaft at x 150..155, fixed
    post    box x -100..-90, y 0..10, z 0..60, fixed, inside the assembly Frame:1
    holder  a Bearing Holder: ring r 8 to 5.5 round the shaft at x 175..180, fixed"""

from __future__ import annotations

import json

import numpy as np
import pytest

from jig.core import JigError
from jig.pipeline import fit, moving
from jig.pipeline.brief import read_raw, validate_data
from jig.pipeline.cli import compact
from jig.pipeline.impact import plan_checks
from jig.pipeline.results import stage_summary
from jig.snapshot import transforms as tf
from jig.snapshot.models import Joint, RotateDof, SlideDof, SourceDocument
from jig.testrobot.definition import (
    BodyDef,
    MaterialDef,
    OccurrenceDef,
    PartDef,
    RobotDef,
)
from jig.testrobot.recipes import box, build, cut, cyl_x

from . import defects

ALU = "Aluminium 5052"


def _turn(name, one, lo, hi, limits):
    return Joint(name=name, type="revolute", occurrence_one=one, occurrence_two="Base:1",
                 dofs=[RotateDof(axis=(1, 0, 0), origin_mm=(0, 0, 50 if one == "Shaft:1" else 0), value_deg=0.0, min_deg=lo, max_deg=hi, limits=limits)])


def _slide(name, one, lo, hi):
    return Joint(name=name, type="slider", occurrence_one=one, occurrence_two="Base:1",
                 dofs=[SlideDof(axis=(1, 0, 0), value_mm=0.0, min_mm=lo, max_mm=hi, limits="both")])


@pytest.fixture(scope="module")
def small(tmp_path_factory):
    from jig.snapshot.loader import load
    from jig.testrobot.write import write_robot

    solids = {
        "base": box((-500, -500, -120), (500, 500, -110)),
        "shaft": cyl_x(0, 180, 0, 50, 5.0),
        "sled": box((0, 100, 0), (40, 140, 20)),
        "arm": box((200, -5, 0), (210, 5, 60)),
        "drawer": box((300, 100, 0), (340, 140, 20)),
        "race": cut(cyl_x(150, 155, 0, 50, 8.0), cyl_x(149, 156, 0, 50, 5.0)),
        "post": box((-100, 0, 0), (-90, 10, 60)),
        "holder": cut(cyl_x(175, 180, 0, 50, 8.0), cyl_x(174, 181, 0, 50, 5.5)),
    }
    names = {"race": "Ball Bearing", "holder": "Bearing Holder"}
    parts = [PartDef(id=k, name=names.get(k, k.title()), bodies=[BodyDef(name="Body1", material=ALU, solid=s)]) for k, s in solids.items()]
    frame = PartDef(id="frame", name="Frame", bodies=[])  # an assembly: it only holds the post
    robot = RobotDef(
        name="small", documents=[SourceDocument(key="root", name="small", version=1, saved_at="2026-12-10T09:00:00Z", is_root=True)],
        default_material="Steel", materials=[MaterialDef(name=ALU, density_g_per_cm3=2.68), MaterialDef(name="Steel", density_g_per_cm3=7.85)],
        parts=[*parts, frame],
        occurrences=[OccurrenceDef(id=f"{p.name}:1", name=f"{p.name}:1", part=p.id, grounded=p.id == "base", placement=tf.to_flat(np.eye(4)))
                     for p in parts if p.id != "post"]
        + [OccurrenceDef(id="Frame:1", name="Frame:1", part=frame.id, placement=tf.to_flat(np.eye(4))),
           OccurrenceDef(id="Frame:1+Post:1", name="Post:1", part="post", parent="Frame:1", placement=tf.to_flat(np.eye(4)))],
        joints=[_turn("Shaft", "Shaft:1", None, None, "none"), _slide("Sled", "Sled:1", -20.0, 20.0),
                _turn("Arm", "Arm:1", 0.0, 0.0, "both"), _slide("Drawer", "Drawer:1", 0.0, 0.0)],
        poses=[])
    out = tmp_path_factory.getbasetemp() / "robots" / "small-moving" / "snapshot"
    write_robot(robot, out, imported_at="2026-12-16T00:00:00Z")
    return load(out)


RING = cut(cyl_x(20, 30, 0, 50, 9.0), cyl_x(19, 31, 0, 50, 5.0))  # on the shaft, its bore the shaft's size
FAR = box((400, 400, 0), (410, 410, 10))


def _raw(tmp_path, attach=None, name="Ring", **clearance):
    raw = read_raw(defects.make_case("rail-sensor-mount", tmp_path / "case"))
    src = raw["sources"][0]["id"]
    part = {**raw["parts"][0], "id": "ring", "name": name, "file": "ring.yaml",
            "placement": {"matrix": np.eye(4).ravel().tolist(), "source": src, **({"attach_to": attach} if attach else {})}}
    part.pop("replaces", None)
    raw.update(parts=[part], interfaces=[], remove=[], accepted=[], motions=[], style={},
               requirements=[{"id": "R1", "kind": "clearance", "min_mm": 3, "motions": [], "source": src, **clearance}])
    return raw, src


def _check(small, raw, solid):
    brief = validate_data(raw)
    shapes = {p.id: build(solid) for p in brief.parts}
    return fit.check_clearance(brief.requirements[0], fit.FitContext(brief, fit.make_overlay(small, brief, shapes), shapes))


def test_a_part_that_touches_a_turning_shaft_is_asked_about(small, tmp_path):
    raw, _ = _raw(tmp_path)
    res = _check(small, raw, RING)
    assert res["status"] == "pass", res.get("message")  # it still passes: the CAD cannot tell
    (c,) = res["moving_contacts"]
    assert c["names"] == ["Ring:1", "Shaft:1"] and c["joints"] == ["Shaft"]
    assert c["text"] == "Ring:1 touches Shaft:1, which moves with Shaft: a bearing, or a rub?"
    # the short stage file, and what `jig check` prints, say it too
    short = stage_summary("fit", [res], status="pass", counts={}, rerun=[], time_s=0.0)
    assert short["moving_contacts"] == [{"ids": ["R1"], "text": c["text"]}] and "not_passed" not in short
    assert compact({"status": "pass", "moving_contacts": short["moving_contacts"]})["moving_contacts"] == short["moving_contacts"]


def test_a_part_that_moves_with_what_it_touches_is_not_asked_about(small, tmp_path):
    raw, _ = _raw(tmp_path, attach="Shaft:1")
    assert "moving_contacts" not in _check(small, raw, RING)


def test_a_part_on_the_moving_side_is_asked_about(small, tmp_path):
    raw, _ = _raw(tmp_path, attach="Sled:1")
    foot = box((10, 110, -110), (20, 120, 0))  # hangs from the sled and drags on the base
    (c,) = _check(small, raw, foot)["moving_contacts"]
    assert c["text"] == "Ring:1 moves with Sled and touches Base:1, which does not: a bearing, or a rub?"


def test_only_the_named_motions_count_when_the_brief_says_so(small, tmp_path):
    raw, _ = _raw(tmp_path, include_nearby_joints=False)
    res = _check(small, raw, RING)
    assert "moving_contacts" not in res and "positions_not_checked" not in res


def test_a_contact_the_brief_means_is_not_asked_about(small, tmp_path):
    raw, src = _raw(tmp_path)
    hole = {"part_point_mm": [25, 0, 50], "robot_point_mm": [25, 0, 50]}
    ways = {
        "meant (a plain bearing)": {"requirements": [{**raw["requirements"][0], "intended_contacts": [
            {"part": "ring", "occurrence": "Shaft:1", "reason": "a plain bearing", "source": src}]}]},
        "interface R2": {"requirements": [*raw["requirements"], {"id": "R2", "kind": "interface", "part": "ring", "occurrence": "Shaft:1", "holes": [hole], "source": src}]},
        "accepted risk A1": {"accepted": [{"id": "A1", "requirement": "R1", "parts": ["ring", "Shaft:1"], "numbers": {"clearance_mm": 0.0},
                                           "accepted_by": "user", "accepted_on": "2026-12-21", "reason": "greased", "source": src}]},
    }
    before = json.dumps(next(c for c in plan_checks(validate_data(raw)) if c.id == "R1").deps, sort_keys=True)
    for why, change in ways.items():
        new = {**raw, **change}
        res = _check(small, new, RING)
        assert "moving_contacts" not in res, why
        assert [c["meant"] for c in res["measured"]["contacts_meant"]] == [why]
        after = json.dumps(next(c for c in plan_checks(validate_data(new)) if c.id == "R1").deps, sort_keys=True)
        assert after != before, f"{why}: the check would not be redone"


def test_another_part_named_in_the_brief_does_not_answer_for_this_one(small, tmp_path):
    raw, src = _raw(tmp_path)
    raw["requirements"][0]["intended_contacts"] = [{"part": "ring", "occurrence": "Sled:1", "reason": "a slide", "source": src}]
    assert len(_check(small, raw, RING)["moving_contacts"]) == 1


def test_a_bearing_by_name_answers_the_question(small, tmp_path):
    raw, _ = _raw(tmp_path, attach="Shaft:1")
    collar = cut(cyl_x(140, 150, 0, 50, 8.0), cyl_x(139, 151, 0, 50, 5.0))  # turns with the shaft against the race's side
    res = _check(small, raw, collar)
    assert "moving_contacts" not in res
    assert ["Ball Bearing:1 is a bearing"] == [c["meant"] for c in res["measured"]["contacts_meant"]]


@pytest.mark.parametrize("name", ["Bearing Holder", "Bearing Block", "Ball Bearing"])
def test_the_new_parts_own_name_never_answers(small, tmp_path, name):
    raw, _ = _raw(tmp_path, name=name)
    (c,) = _check(small, raw, RING)["moving_contacts"]
    assert c["names"][0].startswith(name) and c["names"][1] == "Shaft:1"


def test_a_robot_part_that_only_holds_a_bearing_is_asked_about(small, tmp_path):
    raw, _ = _raw(tmp_path, attach="Shaft:1")
    collar = cut(cyl_x(165, 175, 0, 50, 8.0), cyl_x(164, 176, 0, 50, 5.0))  # against the holder's side
    (c,) = _check(small, raw, collar)["moving_contacts"]
    assert c["names"] == ["Ring:1", "Bearing Holder:1"]


@pytest.mark.parametrize(("name", "kind", "yes"), [
    ("1611-0514-4008 Flanged Ball Bearing (8mm REX ID, 14mm OD)", None, True),
    ("Bearing 608ZZ", None, True), ("Bronze Bushing 8 mm", None, True), ("1611-0514-4008", "bearing", True),
    ("Bearing Holder", None, False), ("Bearing Block", None, False), ("Bearing Mount", None, False), ("Bearing Housing", None, False),
    ("Bearing Plate", None, False), ("Bearing Cap", None, False), ("Bearing Spacer 8mm", None, False), ("Holder for Bearing", None, False),
    ("Bearing Holder 1611-0514-4008", "bearing", False), ("Bearing v2", None, False), ("Turret Bearing Ring", None, False),
    ("Lift Carriage", None, False), ("Through Bore Bearing Short", "bearing", True),
])
def test_only_a_part_that_is_itself_a_bearing_counts(name, kind, yes):
    from types import SimpleNamespace as NS

    assert moving.is_bearing(NS(name=name, part_number=None if kind is None else NS(kind=kind))) is yes


def test_an_intended_contact_names_a_part_of_the_brief(tmp_path):
    raw, src = _raw(tmp_path)
    raw["requirements"][0]["intended_contacts"] = [{"part": "rong", "occurrence": "Shaft:1", "reason": "x", "source": src}]
    with pytest.raises(JigError) as e:
        validate_data(raw)
    assert "intended_contacts[0]" in json.dumps(e.value.data["problems"])


def test_a_whole_run_carries_the_question_to_the_summary_and_from_the_cache(small, tmp_path):
    from jig.pipeline.brief import freeze
    from jig.pipeline.runner import run

    raw, _ = _raw(tmp_path)
    case = tmp_path / "run-case"
    (case / "parts").mkdir(parents=True)
    raw["parts"][0]["params"] = {}
    # a rail under the shaft: its top at z 45 touches the r 5 shaft
    (case / "parts" / "ring.yaml").write_text(
        "jig_part: 0\nname: Ring\nfeatures:\n  - sketch: Outline\n    plane: XY\n    entities:\n"
        "      - rect: {corner: [20, -4], size: [100, 8]}\n  - extrude: Rail\n    sketch: Outline\n    distance: 5\n", encoding="utf-8")
    m = np.eye(4)
    m[2, 3] = 40.0
    raw["parts"][0]["placement"]["matrix"] = m.ravel().tolist()
    raw["requirements"][0]["min_mm"] = 0.5
    (case / "brief.json").write_text(json.dumps(raw), encoding="utf-8")
    freeze(case / "brief.json", approved_by="user", approved_on="2026-12-21")
    for reused in (False, True):
        s = run(case / "brief.json", case / "parts", run_dir=case / "run", snapshot=small, stages=("fit",))
        assert ("R1" in s["reused"]) is reused
        assert any("touches Shaft:1, which moves with Shaft" in c["text"] and c["ids"] == ["R1"] for c in s["moving_contacts"])
        assert s["moving_contacts"] == json.loads((case / "run" / "summary.json").read_text(encoding="utf-8"))["moving_contacts"]


# ---------------------------------------------------------------- joints locked at one value


@pytest.mark.parametrize(("solid", "joints"), [
    (box((200, 60, 0), (210, 70, 10)), ["Arm"]),  # 60 mm out: where the arm's tip would come
    (box((200, 70, 0), (210, 80, 10)), []),  # past its reach (60.2 mm) and the margin (3 + 1 mm)
    (box((230, 0, -30), (240, 10, -20)), []),  # beside the arm along its axis
    (box((100, 110, 0), (110, 120, 10)), ["Drawer"]),  # in the drawer's way, 190 mm off
    (box((100, 160, 0), (110, 170, 10)), []),  # beside its way
    (FAR, []),
], ids=["arm-reaches", "arm-short", "arm-beside", "drawer-way", "drawer-beside", "far"])
def test_a_locked_joint_that_could_reach_the_new_part_is_said(small, tmp_path, solid, joints):
    raw, _ = _raw(tmp_path)
    res = _check(small, raw, solid)
    assert res["status"] == "pass", res.get("message")
    rows = res.get("positions_not_checked", [])
    assert [x["joint"] for x in rows] == joints
    for x in rows:
        assert x["new_parts"] == ["Ring:1"] and "were not checked" in x["text"] and "is locked at 0" in x["text"]
    short = stage_summary("fit", [res], status="pass", counts={}, rerun=[], time_s=0.0)
    assert [x["text"] for x in short.get("positions_not_checked", [])] == [x["text"] for x in rows]


def test_a_new_part_on_the_locked_joint_is_the_audits_own_unknown(small, tmp_path):
    raw, _ = _raw(tmp_path, attach="Arm:1")
    res = _check(small, raw, box((200, 5, 40), (210, 15, 50)))
    assert res["status"] == "unknown" and res["measured"]["not_measured"][0]["kind"] == "pose_not_modelled"
    assert not [x for x in res.get("positions_not_checked", []) if x["joint"] == "Arm"]


def test_the_nearest_radius_is_of_the_surface_not_of_its_corners():
    d = RotateDof(axis=(1, 0, 0), origin_mm=(0, 0, 0), value_deg=0.0, min_deg=0.0, max_deg=0.0, limits="both")
    wide = np.array([[[0, 7, -100], [0, 7, 100], [10, 7, 0]]], float)
    assert moving.nearest_radius(wide, d.axis, d.origin_mm) == pytest.approx(7.0)
    through = np.array([[[0, -10, -10], [0, 10, -10], [0, 0, 20]]], float)
    assert moving.nearest_radius(through, d.axis, d.origin_mm) == 0.0


def test_a_text_is_listed_once_with_the_checks_it_came_from():
    rows = [{"id": "R1", "moving_contacts": [{"text": "a"}]}, {"id": "R2", "moving_contacts": [{"text": "a"}, {"text": "b"}]}, {"id": "R3"}]
    assert moving.texts(rows, "moving_contacts") == [{"ids": ["R1", "R2"], "text": "a"}, {"ids": ["R2"], "text": "b"}]


# ---------------------------------------------------------------- parts marked as different on the real robot


def _marked(small, tmp_path, occurrence, reason="moved 5 mm to the left"):
    """A copy of the small robot with one part (or assembly) marked by the team."""
    import shutil

    from jig.snapshot import team
    from jig.snapshot.loader import load

    out = tmp_path / "marked" / "snapshot"
    shutil.copytree(small.root, out)
    if occurrence is not None:
        team.set_differs(out, occurrence, reason, noted_by="the build lead")
    return load(out)


def _beside(gap, w=10):  # a block at this distance from the post's side
    return box((-90 + gap, 0, 0), (-90 + gap + w, 10, 10))


POST = "Frame:1+Post:1"


@pytest.mark.parametrize("marked", [POST, "Frame:1"], ids=["on-the-part", "on-its-assembly"])
@pytest.mark.parametrize(("gap", "attach", "how", "says"), [
    (0.0, POST, ["mounts to", "touches"], ["where it sits on Post:1", "its contact with Post:1"]),
    (0.0, None, ["touches"], ["its contact with Post:1"]),
    (1.2, None, ["near"], ["the 1.20 mm gap to Post:1 as drawn"]),
    (10.0, None, [], []),
], ids=["mounted", "touching", "near", "far"])
def test_a_marked_neighbour_is_said(small, tmp_path, marked, gap, attach, how, says):
    raw, _ = _raw(tmp_path, attach=attach, min_mm=3)
    res = _check(_marked(small, tmp_path, marked), raw, _beside(gap))
    assert res["status"] == "pass", res.get("message")  # it still passes against the CAD
    rows = res.get("differs_nearby", [])
    assert [r["how"] for r in rows] == ([how] if how else [])
    for r in rows:
        assert r["uncertain"] == says and r["reason"] == "moved 5 mm to the left"
        name = "Post:1" if marked == POST else "Frame:1"
        assert r["text"].startswith(f'{name} is marked as different on the real robot (the build lead): "moved 5 mm to the left". ')
        assert all(s in r["text"] for s in says)


def test_an_unmarked_robot_says_nothing(small, tmp_path):
    raw, _ = _raw(tmp_path, attach=POST)
    assert "differs_nearby" not in _check(_marked(small, tmp_path, None), raw, _beside(0.0))


def test_a_clearance_measured_through_a_motion_names_the_marked_part(small, tmp_path):
    raw, _ = _raw(tmp_path, min_mm=1)
    block = box((62, 100, 0), (70, 140, 20))  # the sled comes to x 60
    res = _check(_marked(small, tmp_path, "Sled:1"), raw, block)
    assert res["status"] == "pass"
    (r,) = res["differs_nearby"]
    assert r["uncertain"] == ["the 2.00 mm clearance to Sled:1"]


def test_a_mark_is_said_without_a_clearance_requirement_and_redoes_a_cached_pass(small, tmp_path):
    from jig.pipeline.brief import freeze
    from jig.pipeline.runner import run
    from jig.snapshot import team

    root = _marked(small, tmp_path, None).root
    raw, src = _raw(tmp_path, attach=POST)
    raw["parts"][0]["params"] = {}
    m = np.eye(4)
    m[:3, 3] = (-90, 0, 0)
    raw["parts"][0]["placement"]["matrix"] = m.ravel().tolist()
    raw["requirements"] = [{"id": "R1", "kind": "bounding_box", "part": "ring", "size_mm": [10, 10, 10], "source": src}]
    case = tmp_path / "run-case"
    (case / "parts").mkdir(parents=True)
    (case / "parts" / "ring.yaml").write_text(
        "jig_part: 0\nname: Ring\nfeatures:\n  - sketch: Outline\n    plane: XY\n    entities:\n"
        "      - rect: {corner: [0, 0], size: [10, 10]}\n  - extrude: Block\n    sketch: Outline\n    distance: 10\n", encoding="utf-8")
    (case / "brief.json").write_text(json.dumps(raw), encoding="utf-8")
    freeze(case / "brief.json", approved_by="user", approved_on="2026-12-21")

    def go():
        s = run(case / "brief.json", case / "parts", run_dir=case / "run", snapshot=root, stages=("fit",))
        short = json.loads((case / "run" / "stage-fit.json").read_text(encoding="utf-8"))
        assert short.get("differs_nearby") == s.get("differs_nearby") == compact(s).get("differs_nearby")
        return s

    assert "differs_nearby" not in go()
    assert go()["rerun"] == []  # from the cache
    team.set_differs(root, POST, "a new post, 2 mm thicker")
    s = go()
    assert s["rerun"] == ["style:ring"]
    (row,) = s["differs_nearby"]
    assert row["ids"] == ["style:ring"] and "a new post, 2 mm thicker" in row["text"] and "where it sits on Post:1" in row["text"]
    team.clear_differs(root, POST)
    assert "differs_nearby" not in go()


def test_one_line_for_a_mark_several_checks_carry():
    a = {"parts": ["Ring:1", "Post:1"], "names": ["Ring:1", "Post:1"], "reason": "moved", "noted_by": None, "uncertain": ["x", "y"]}
    b = {**a, "parts": ["Clip:1", "Post:1"], "names": ["Clip:1", "Post:1"], "uncertain": ["y", "z"]}
    (row,) = moving.texts([{"id": "style:ring", "differs_nearby": [a]}, {"id": "R1", "differs_nearby": [a, b]}], "differs_nearby")
    assert row["ids"] == ["style:ring", "R1"]
    assert row["text"].endswith("Checked against the CAD only, for Ring:1, Clip:1: x; y; z.")


def test_snapshot_info_lists_the_marks(small, tmp_path):
    from jig.snapshot.summary import info

    assert info(_marked(small, tmp_path, POST).root)["differs"] == [{"occurrence": POST, "reason": "moved 5 mm to the left"}]
    assert "differs" not in info(small.root)
