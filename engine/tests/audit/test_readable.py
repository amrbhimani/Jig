"""What a person reads of an audit: repeats folded into lines, nothing dropped, a new or focus part's
clash never folded or lowered; overlaps too thin to be real are touches; a reply of bounded size."""

from __future__ import annotations

import json
import math

import numpy as np
import pytest

from jig.audit import groups
from jig.snapshot import transforms as tf
from jig.snapshot.models import SourceDocument
from jig.testrobot.definition import BodyDef, MaterialDef, OccurrenceDef, PartDef, RobotDef
from jig.testrobot.recipes import box, cut, cyl_x, union

ALU = "Aluminium 5052"


def _write(out, parts: dict, occ: list, names: dict | None = None):
    """A snapshot of the parts (id -> solid, None for an assembly) and occurrences (id, part, matrix, parent, hidden)."""
    from jig.testrobot.write import write_robot

    names = names or {}
    robot = RobotDef(
        name="readable", documents=[SourceDocument(key="root", name="readable", version=1, saved_at="2026-12-21T09:00:00Z", is_root=True)],
        default_material="Steel", materials=[MaterialDef(name=ALU, density_g_per_cm3=2.68), MaterialDef(name="Steel", density_g_per_cm3=7.85)],
        parts=[PartDef(id=k, name=names.get(k, k), bodies=[] if s is None else [BodyDef(name="Body1", material=ALU, solid=s)]) for k, s in parts.items()],
        occurrences=[OccurrenceDef(id=i, name=i.split("+")[-1], part=p, placement=tf.to_flat(m), parent=up, hidden=hid) for i, p, m, up, hid in occ],
    )
    write_robot(robot, out, imported_at="2026-12-21T00:00:00Z")
    return out


def _at(x, y=0.0, deg=0.0):
    a = math.radians(deg)
    m = np.eye(4)
    m[:2, :2] = [[math.cos(a), -math.sin(a)], [math.sin(a), math.cos(a)]]
    m[:2, 3] = [x, y]
    return m


@pytest.fixture(scope="module")
def rack(tmp_path_factory):
    """An L-shaped bracket 1 mm into a plate, five times: turned, mirrored (a part of its own, as CAD
    makes it) and hidden; and once 2 mm further along the plate, which is another clash."""
    def bracket(s):
        return union(box((10, min(s * 10, s * 40), 4), (20, max(s * 10, s * 40), 30)), box((20, min(s * 10, s * 20), 4), (45, max(s * 10, s * 20), 12)))

    def plate(s):
        return box((0, min(0, s * 60), 0), (100, max(0, s * 60), 5))

    parts = {"plate": plate(1), "bracket": bracket(1), "plate-m": plate(-1), "bracket-m": bracket(-1)}
    occ = []
    for n, (deg, m, dx, hid) in enumerate(((0, "", 0, False), (30, "", 0, False), (75, "-m", 0, False), (0, "", 0, True), (10, "", 2.0, False)), 1):
        P = _at(400.0 * n, 0.0, deg)
        occ += [(f"Plate:{n}", f"plate{m}", P, None, False), (f"Bracket:{n}", f"bracket{m}", P @ _at(dx), None, hid)]
    return _write(tmp_path_factory.mktemp("rack") / "snapshot", parts, occ)


def _audit(snapshot, **kw):
    from jig import audit

    return audit.run(snapshot, checks=["interference"], workers=1, **kw)


def _adds_up(rep):
    ids = [i for x in rep.lines["findings"] for i in x["findings"]]
    assert sorted(ids) == sorted(f["id"] for f in rep.findings) and sum(x["count"] for x in rep.lines["findings"]) == len(rep.findings)
    assert sum(len(x["places"]) for x in rep.lines["findings"]) == len(rep.findings)
    assert sorted(i for x in rep.lines["unknowns"] for i in x["unknowns"]) == sorted(u["id"] for u in rep.unknowns)


def test_the_same_clash_turned_or_mirrored_is_one_line(rack):
    rep = _audit(rack)
    assert len(rep.findings) == 5  # the report keeps every pair
    _adds_up(rep)
    many, one = rep.lines["findings"]
    assert many["count"] == 4 and {p for x in many["places"] for p in x["parts"]} == {f"{k}:{n}" for k in ("Plate", "Bracket") for n in (1, 2, 3, 4)}
    assert many["severity"] == "blocker" and "at 3 more places (same parts, same or mirrored arrangement); 1 of the 4 have a hidden part" in many["summary"]
    assert not many["hidden_involved"]  # shown as one that is in view
    assert one["count"] == 1 and set(one["places"][0]["parts"]) == {"Plate:5", "Bracket:5"}


def test_a_clash_of_a_focus_part_has_its_own_line(rack):
    alone = _audit(rack, focus=["Bracket:2"])
    assert [set(f["parts"]) for f in alone.findings] == [{"Plate:2", "Bracket:2"}] and alone.findings[0]["severity"] == "blocker"
    from jig.snapshot.loader import load

    snap, rep = load(rack), _audit(rack)
    for how in ("focus", "new"):
        if how == "new":
            snap.is_new = lambda o: o == "Bracket:2"
        lines = groups.read(snap, rep, protect=["Bracket:2"] if how == "focus" else ())["findings"]
        mine = [x for x in lines if any("Bracket:2" in p["parts"] for p in x["places"])]
        assert len(mine) == 1 and mine[0]["count"] == 1 and mine[0]["severity"] == "blocker" and mine[0]["summary"] == next(f for f in rep.findings if "Bracket:2" in f["parts"])["summary"]
        assert sum(x["count"] for x in lines) == len(rep.findings)


@pytest.fixture(scope="module")
def bought(tmp_path_factory):
    """A bought gearbox whose screw sits 1 mm into its case, twice; the same two shapes in the team's own
    assembly; and a team part 1 mm into the first gearbox's case."""
    parts = {"box": None, "ours": None, "case": box((0, 0, 0), (40, 40, 20)), "screw": box((10, 10, 19), (16, 16, 30)), "arm": box((39, 0, 0), (90, 10, 10))}
    names = {"box": "5203-2402-0014 assembly", "ours": "PATCH", "case": "Case", "screw": "PAINT", "arm": "Arm"}
    occ = []
    for i, up, x in (("Gearbox:1", "box", 0.0), ("Gearbox:2", "box", 300.0), ("Ours:1", "ours", 600.0)):
        occ += [(i, up, np.eye(4), None, False), (f"{i}+Case:1", "case", _at(x), i, False), (f"{i}+Screw:1", "screw", _at(x), i, False)]
    occ.append(("Arm:1", "arm", np.eye(4), None, False))
    return _write(tmp_path_factory.mktemp("bought") / "snapshot", parts, occ, names)


def test_clashes_inside_a_bought_part_are_one_warning(bought):
    rep = _audit(bought)
    assert len(rep.findings) == 4 and {f["severity"] for f in rep.findings} == {"blocker"}
    _adds_up(rep)
    by = {x["severity"]: [y for y in rep.lines["findings"] if y["severity"] == x["severity"]] for x in rep.lines["findings"]}
    (note,) = by["warning"]
    assert "note" not in by and note["numbers"]["overlap_depth_mm"] == pytest.approx(1.0, abs=0.01)
    assert note["count"] == 2 and note["bought_part"] == ["Gearbox:1", "Gearbox:2"] and note["severity_of_each"] == {"blocker": 2}
    assert "goBILDA 5203-2402-0014 (2 of them)" in note["summary"] and "up to 1.00 mm deep" in note["summary"]
    # what the team named PATCH and PAINT is the team's own clash, and so is its arm in the gearbox
    assert {frozenset(x["places"][0]["parts"]) for x in by["blocker"]} == {frozenset({"Ours:1+Case:1", "Ours:1+Screw:1"}), frozenset({"Arm:1", "Gearbox:1+Case:1"})}
    # a focus on a piece of the gearbox: its clash stays a blocker of its own
    rep = _audit(bought, focus=["Gearbox:1+Screw:1"])
    assert [(x["severity"], x["count"]) for x in rep.lines["findings"]] == [("blocker", 1)]


@pytest.fixture(scope="module")
def thin(tmp_path_factory):
    """A 5 x 5 mm face drawn 0.002 mm into a plate (0.05 mm3), and a corner 0.2 mm into it each way (0.008 mm3)."""
    parts = {"plate": box((0, 0, 0), (100, 100, 5)), "pad": box((20, 20, 4.998), (25, 25, 10)), "corner": box((99.8, 99.8, 4.8), (120, 120, 20))}
    occ = [(f"{k.title()}:1", k, np.eye(4), None, False) for k in parts]
    return _write(tmp_path_factory.mktemp("thin") / "snapshot", parts, occ)


def test_two_surfaces_drawn_in_one_place_are_a_touch(thin):
    rep = _audit(thin)
    (f,) = rep.findings
    assert set(f["parts"]) == {"Plate:1", "Corner:1"} and f["severity"] == "blocker" and "0.008 mm³" in f["summary"]
    (t,) = rep.checked["interference"]["overlaps_counted_as_touches"]
    assert set(t["parts"]) == {"Plate:1", "Pad:1"} and t["mean_thickness_mm"] == pytest.approx(0.002, rel=0.01)
    assert rep.checked["interference"]["clashes"] == 2
    # a part in focus is reported as found, however thin
    assert len(_audit(thin, focus=["Pad:1"]).findings) == 1


@pytest.mark.parametrize(("result", "why"), [("deadline", "deadline"), ("budget", "the time budget for clash depths was spent"), ("cap", "the check ran past its 20 s limit")])
def test_a_missing_depth_says_why(rack, monkeypatch, result, why):
    from jig.audit import parallel

    cut = {"deadline": parallel.NotRun(deadline=True), "budget": parallel.NotRun(), "cap": parallel.TimedOut(20.0)}[result]
    real, asked = parallel.run_capped, []

    def run_capped(ctx, fn_path, tasks, cap_s, **kw):
        if not fn_path.endswith("depth_task"):
            return real(ctx, fn_path, tasks, cap_s, **kw)
        asked.extend(tasks)
        return [cut for _ in tasks]

    monkeypatch.setattr(parallel, "run_capped", run_capped)
    rep = _audit(rack)
    assert all(f"its depth was not measured: {why})" in f["summary"] for f in rep.findings)
    # one of every arrangement first, then the repeats
    assert len(asked) == 5 and any("5" in p for p in asked[0] + asked[1])


def test_the_depths_have_time_after_the_pairs_stop():
    from jig import audit

    ends = audit._stage_ends([*audit.RUN_ORDER, "poses"])
    assert ends["parts"] < ends["pairs"] < ends["interference"] < ends["drivetrain"] and ends["poses"] == pytest.approx(1.0)
    assert (ends["interference"] - ends["pairs"]) * audit.DEADLINE_S > 100


def test_the_reply_is_short_and_the_counts_are_whole():
    from jig.audit import cli
    from jig.core import round_floats

    def found(i):
        return {"id": f"interference-{i:04d}", "check": "interference", "severity": "blocker", "confidence": "measured", "parts": [f"A:{i}", f"B:{i}"], "names": ["A", "B"],
                "pose": {}, "numbers": {"overlap_volume_mm3": 900.0 - i, "overlap_depth_mm": 1.0}, "limit": {"overlap_volume_mm3": 0.0}, "hidden_involved": False,
                "picture": None, "summary": f"Part number {i} with a long name " * 12, "count": 3, "findings": [f"interference-{i:04d}", "x", "y"], "places": [], "line": i}

    unknowns = [{"check": "c", "kind": f"kind_of_unknown_{i % 25}", "summary": f"Unknown {i}: " + "words " * 60, "reason": "", "count": 2, "unknowns": ["a", "b"], "places": []} for i in range(300)]
    base = {"ok": True, "cut_off": "This audit was cut off. " * 12, "counts": {}, "unknowns_count": 600, "report": "/a/long/path/" * 10, "time_s": 1.0}
    out = cli._short({"findings": [found(i) for i in range(400)], "unknowns": unknowns}, base)
    assert len(json.dumps(round_floats(out), separators=(",", ":"))) <= cli.REPLY_BYTES
    said = cli._short({"findings": [], "unknowns": []}, {"ok": True, "internal_error": "A bug in Jig", "task_errors": 9, "counts": {}, "unknowns_count": 0, "report": "r"})
    assert list(said)[:3] == ["ok", "internal_error", "task_errors"]
    assert list(out)[:2] == ["ok", "cut_off"] and out["lines"]["findings"] == 400
    assert out["more_lines"] + len(out["top"]) == 400 and out["more_findings"] == 3 * out["more_lines"]
    assert len(out["unknowns_by_kind"]) == 25 and sum(u["count"] for u in out["unknowns_by_kind"]) == 600
    few = cli._short({"findings": [], "unknowns": unknowns[:3]}, base)  # they fit: every one in full
    assert [u["summary"] for u in few["unknowns"]] == [u["summary"] for u in unknowns[:3]]


def test_a_case_round_one_part_is_no_belt(tmp_path):
    """A case of even thickness with rounded corners round a block with rounded corners: a closed band by
    its shape, but round one part."""
    from jig import audit

    def rounded(r, x0, x1):
        cs = [(y, z) for y in (-30.0, 30.0) for z in (-20.0, 20.0)]
        s = union(box((x0, -30 - r, -20), (x1, 30 + r, 20)), box((x0, -30, -20 - r), (x1, 30, 20 + r)))
        for y, z in cs:
            s = union(s, cyl_x(x0, x1, y, z, r))
        return s

    parts = {"block": rounded(5.0, 0.0, 40.0), "case": cut(rounded(7.0, 0.0, 40.0), rounded(5.0, -1.0, 41.0))}
    out = _write(tmp_path / "snapshot", parts, [("Block:1", "block", np.eye(4), None, False), ("Case:1", "case", np.eye(4), None, False)])
    rep = audit.run(out, checks=["interference", "drivetrain"], workers=1)
    assert not [u for u in rep.unknowns if u["kind"] == "possible_belt"]
    (no,) = rep.checked["drivetrain"]["wraps_that_are_no_belt"]
    assert no["part"] == "Case:1" and no["why_not"] == "it wraps one part, not one on each axis"


# ---------------------------------------------------------------- nothing real may be hidden


def _slide(one, two, lo, hi):
    from jig.snapshot.models import Joint, SlideDof

    return Joint(name="Slide", type="slider", occurrence_one=one, occurrence_two=two,
                 dofs=[SlideDof(axis=(1.0, 0.0, 0.0), value_mm=0.0, min_mm=lo, max_mm=hi, limits="both")])


def _robot(out, parts, occ, *, names=None, joints=(), poses=()):
    from jig.testrobot.write import write_robot

    names = names or {}
    robot = RobotDef(
        name="r", documents=[SourceDocument(key="root", name="r", version=1, saved_at="2026-12-21T09:00:00Z", is_root=True)],
        default_material="Steel", materials=[MaterialDef(name=ALU, density_g_per_cm3=2.68), MaterialDef(name="Steel", density_g_per_cm3=7.85)],
        parts=[PartDef(id=k, name=names.get(k, k), bodies=[] if s is None else [BodyDef(name="Body1", material=ALU, solid=s)]) for k, s in parts.items()],
        occurrences=[OccurrenceDef(id=i, name=i.split("+")[-1], part=p, placement=tf.to_flat(m), parent=up, grounded=g) for i, p, m, up, g in occ],
        joints=list(joints), poses=list(poses))
    write_robot(robot, out, imported_at="2026-12-21T00:00:00Z")
    return out


EYE = np.eye(4)
RAIL = union(box((0, 0, 0), (100, 20, 5)), box((40, 0, 0), (50, 20, 15)))  # with an end stop at x = 40


@pytest.mark.parametrize("z", [4.998, 5.0])
def test_a_carriage_drawn_into_its_rail_is_still_swept(tmp_path, z):
    from jig import audit

    s = _robot(tmp_path / "snapshot", {"rail": RAIL, "car": box((25, 5, z), (30, 10, 12))},
               [("Rail:1", "rail", EYE, None, True), ("Car:1", "car", EYE, None, False)], joints=[_slide("Car:1", "Rail:1", 0.0, 20.0)])
    rep = audit.run(s, checks=["interference", "motion"], workers=1)
    (f,) = rep.findings
    assert (f["check"], f["severity"]) == ("motion", "blocker") and f["numbers"]["overlap_depth_mm"] >= 7.4
    # and clear of the stop, all along the rail, it is a touch and no finding
    s = _robot(tmp_path / "clear" / "snapshot", {"rail": RAIL, "car": box((25, 5, z), (30, 10, 12))},
               [("Rail:1", "rail", EYE, None, True), ("Car:1", "car", EYE, None, False)], joints=[_slide("Car:1", "Rail:1", 0.0, 8.0)])
    rep = audit.run(s, checks=["interference", "motion"], workers=1)
    assert not rep.findings and bool(rep.checked["interference"].get("overlaps_counted_as_touches")) == (z < 5)


@pytest.mark.parametrize("deep", [0.002, 0.0])
@pytest.mark.parametrize("swap", [False, True])
def test_a_part_moved_out_of_a_floor_into_a_flush_ceiling_is_still_searched(tmp_path, deep, swap):
    """A car drawn a little into a floor; one slide takes it off that floor and under a ceiling drawn exactly flush;
    a post is reached only with both slides. Moved out of the floor it meets the ceiling, which is no clash and
    must not end the search with two joints."""
    from jig import audit
    from jig.snapshot.models import Joint, SlideDof

    plate = union(box((0, -5, -5), (100, 100, 0)), box((0, -5, -5), (27, 100, 5)), box((0, -5, -5), (100, 0, 20)), box((45, -5, 12), (100, 30, 20)), box((60, 60, -5), (70, 70, 20)))
    car = "A Car:1" if swap else "Car:1"  # which of the two parts comes first decides which one is moved out
    joints = [Joint(name=n, type="slider", occurrence_one=one, occurrence_two=two, dofs=[SlideDof(axis=axis, value_mm=0.0, min_mm=0.0, max_mm=45.0, limits="both")])
              for n, one, two, axis in (("X", "Stage:1", "Plate:1", (0.0, 1.0, 0.0)), ("Y", car, "Stage:1", (1.0, 0.0, 0.0)))]
    s = _robot(tmp_path / "snapshot", {"plate": plate, "stage": box((-40, 0, 0), (-30, 10, 10)), "car": box((20, 20, 5 - deep), (25, 25, 12))},
               [("Plate:1", "plate", EYE, None, True), ("Stage:1", "stage", EYE, None, False), (car, "car", EYE, None, False)], joints=joints)
    rep = audit.run(s, checks=["interference", "motion", "combined"], workers=1)
    (f,) = rep.findings
    assert f["check"] == "combined" and f["numbers"]["overlap_depth_mm"] == pytest.approx(5.0, abs=0.01) and not rep.unknowns
    assert len(rep.checked["interference"]["overlaps_counted_as_touches"]) == (deep > 0)


@pytest.mark.parametrize("wide, deep_part, sunk", [(5.0, 5.0, 0.0), (30.0, 20.0, 0.0), (30.0, 20.0, 0.05)])
def test_a_face_the_kernel_is_not_sure_of_is_swept_and_said_plainly(tmp_path, monkeypatch, wide, deep_part, sunk):
    """A car on a rail, drawn flush, with no closed mesh and a kernel that is not sure of the face they share: moved a
    little to ask again, they share a sliver, small under a small foot and 1 mm³ under a wide one. Neither is a
    finding in the saved pose, and the stop further along is hit. Pressed in where nothing can measure it, the
    line says by how much at most."""
    from dataclasses import replace

    from jig import audit
    from jig.audit import geom

    real = geom.boolean_common

    def unsure(a, b, **kw):
        c = real(a, b, **kw)
        return replace(c, proven=False, volume_mm3=0.0, shape=None, why="planted") if c.volume_mm3 <= wide * deep_part * sunk * 1.2 + 1e-3 else c

    monkeypatch.setattr(geom, "boolean_common", unsure)
    monkeypatch.setattr(geom, "solid_triangles", lambda *_: None)
    rail = union(box((0, 0, 0), (200, 60, 5)), box((120, 0, 0), (130, 60, 40)))
    s = _robot(tmp_path / "snapshot", {"rail": rail, "car": box((25, 5, 5 - sunk), (25 + wide, 5 + deep_part, 12))},
               [("Rail:1", "rail", EYE, None, True), ("Car:1", "car", EYE, None, False)], joints=[_slide("Car:1", "Rail:1", 0.0, 100.0)])
    rep = audit.run(s, checks=["interference", "motion"], workers=1)
    assert [f["check"] for f in rep.findings] == ["motion"]
    said = [u for u in rep.lines["unknowns"] if u["kind"] == "overlap_not_measured"]
    assert len(said) == (sunk > 0) and all("if they do, it is by at most 0.05" in u["summary"] and u["count"] == 1 for u in said)
    assert not any(u["kind"] in ("clashing_pairs_not_swept", "overlapping_pair_not_swept") for u in rep.unknowns)


def test_a_clash_in_the_saved_pose_says_motion_was_not_checked(tmp_path):
    from jig import audit

    s = _robot(tmp_path / "snapshot", {"rail": RAIL, "car": box((25, 5, 4.0), (30, 10, 12))},
               [("Rail:1", "rail", EYE, None, True), ("Car:1", "car", EYE, None, False)], joints=[_slide("Car:1", "Rail:1", 0.0, 20.0)])
    rep = audit.run(s, checks=["interference", "motion"], workers=1)
    assert [f["check"] for f in rep.findings] == ["interference"]
    (u,) = [u for u in rep.unknowns if u["kind"] == "clashing_pairs_not_swept"]
    assert u["parts"] == ["Car:1", "Rail:1"] and u["joints"] == ["Slide"] and "was not checked as Slide moves" in u["summary"]


def test_a_thin_overlap_slid_along_in_a_named_pose_is_still_a_touch(tmp_path):
    from jig import audit
    from jig.snapshot.models import NamedPose

    s = _robot(tmp_path / "snapshot", {"rail": RAIL, "car": box((25, 5, 4.998), (30, 10, 12))},
               [("Rail:1", "rail", EYE, None, True), ("Car:1", "car", EYE, None, False)],
               joints=[_slide("Car:1", "Rail:1", 0.0, 8.0)], poses=[NamedPose(name="Out", values={"Slide": 6.0})])
    rep = audit.run(s, checks=["interference", "motion"], workers=1)
    assert not rep.findings and rep.checked["interference"]["overlaps_counted_as_touches"]


def test_a_thin_face_with_one_deep_pin_is_a_clash(tmp_path):
    parts = {"plate": box((0, 0, 0), (50, 50, 5)), "pad": union(box((20, 20, 4.998), (25, 25, 10)), box((24.7, 24.7, 4.5), (25, 25, 6)))}
    rep = _audit(_robot(tmp_path / "snapshot", parts, [("Plate:1", "plate", EYE, None, True), ("Pad:1", "pad", EYE, None, False)]))
    (f,) = rep.findings
    assert f["severity"] == "blocker" and f["numbers"]["overlap_depth_mm"] == pytest.approx(0.5, abs=0.01)


def test_only_a_part_named_by_its_number_is_bought(tmp_path):
    from jig.snapshot.loader import load
    from jig.snapshot.models import NamedPose

    parts = {"lift": None, "gb": None, "kit": None, "plate": box((0, 0, 0), (60, 60, 5)), "arm": box((10, 10, -20), (20, 20, 40)),
             "case": box((0, 0, 0), (40, 40, 20)), "screw": box((10, 10, 19), (16, 16, 30)), "rail": RAIL, "car": box((25, 5, 4.5), (30, 10, 12))}
    occ = [("Lift:1", "lift", EYE, None, True), ("Lift:1+Plate:1", "plate", EYE, "Lift:1", False), ("Lift:1+Arm:1", "arm", EYE, "Lift:1", False)]
    for k, dz in ((1, 0.0), (2, 0.0), (3, -15.0)):  # the third gearbox's screw was moved 15 mm in
        m = _at(200.0 * k)
        d = m.copy()
        d[2, 3] = dz
        occ += [(f"GB:{k}", "gb", EYE, None, True), (f"GB:{k}+Case:1", "case", m, f"GB:{k}", False), (f"GB:{k}+Screw:1", "screw", d, f"GB:{k}", False)]
    k = _at(0.0, 500.0)
    occ += [("Kit:1", "kit", EYE, None, True), ("Kit:1+Rail:1", "rail", k, "Kit:1", True), ("Kit:1+Car:1", "car", k, "Kit:1", False)]
    s = _robot(tmp_path / "snapshot", parts, occ, names={"lift": "Lift on 1120-0015-0384 channel", "gb": "5203-2402-0014 assembly(Mirror)", "kit": "REV-45-1507"},
               joints=[_slide("Kit:1+Car:1", "Kit:1+Rail:1", 0.0, 5.0)], poses=[NamedPose(name="Out", values={"Slide": 4.0})])
    rep = _audit(s)
    _adds_up(rep)
    lines = [(x["severity"], x["count"], round(x["numbers"]["overlap_depth_mm"], 2), "bought_part" in x) for x in rep.lines["findings"]]
    # the team's lift, and a kit whose pieces a joint moves, keep their blockers; the moved screw is not with the other two
    assert sorted(lines) == [("blocker", 1, 0.5, False), ("blocker", 1, 20.0, False), ("warning", 1, 15.0, True), ("warning", 2, 1.0, True)]
    comps = load(s).components
    comp = next(c for c in comps.values() if c.part_number and c.part_number.sku == "5203-2402-0014")
    from jig.snapshot.partnumbers import parse_part_number

    ok = {"5203-2402-0014", "5203-2402-0014 assembly (1)", "goBILDA 5203-2402-0014 Yellow Jacket Motor (13.7:1, 435 RPM)", "5203-2402-0014 v5(Mirror)", "5203_2402_0014.STEP"}
    for name in (*ok, "Arm 5203-2402-0014", "5203-2402-0014 with our arm", "5203-2402-0014 lift plate"):
        c = comp.model_copy(update={"name": name, "part_number": parse_part_number(name)})
        assert groups.named_by_its_number(c) is (name in ok), name


def test_equal_depth_alone_folds_nothing(tmp_path):
    """A gearbox whose screw was moved to another wall, also 1 mm in, is not with the two that were left as bought; and
    a roller 1 mm into a flange is not with one 1 mm into a key further along the same shaft."""
    parts = {"gb": None, "case": box((0, 0, 0), (40, 40, 20)), "screw": box((10, 10, 19), (16, 16, 30))}
    occ = []
    for k in (1, 2, 3):
        m = _at(200.0 * k)
        d = m.copy()
        if k == 3:
            d[:3, 3] = [200.0 * k + 29.0, 0.0, -15.0]
        occ += [(f"GB:{k}", "gb", EYE, None, True), (f"GB:{k}+Case:1", "case", m, f"GB:{k}", False), (f"GB:{k}+Screw:1", "screw", d, f"GB:{k}", False)]
    rep = _audit(_robot(tmp_path / "a" / "snapshot", parts, occ, names={"gb": "5203-2402-0014"}))
    assert sorted((x["count"], round(x["numbers"]["overlap_depth_mm"], 2)) for x in rep.lines["findings"]) == [(1, 1.0), (2, 1.0)]
    shaft = union(cyl_x(0, 300, 0, 0, 4.0), cyl_x(145, 150, 0, 0, 12.0), box((200, -0.5, 0), (210, 0.5, 5.5)))
    roller = cut(cyl_x(0, 10, 0, 0, 12.0), cyl_x(-1, 11, 0, 0, 4.5))
    rep = _audit(_robot(tmp_path / "b" / "snapshot", {"shaft": shaft, "roller": roller},
                        [("Shaft:1", "shaft", EYE, None, True), ("Roller:1", "roller", _at(149.0), None, False), ("Roller:2", "roller", _at(191.0), None, False)]))
    assert [round(f["numbers"]["overlap_depth_mm"], 2) for f in rep.findings] == [1.0, 1.0] and len(rep.lines["findings"]) == 2


def test_a_part_turned_end_for_end_is_another_clash(tmp_path):
    """A spacer with a stub: its stub 5 mm into a wall, and its flat end 0.2 mm in: 20 mm3 both ways."""
    sp = union(box((-40, -5, -5), (0, 5, 5)), box((0, -1, -1), (5, 1, 1)))
    flip = np.diag([-1.0, -1.0, 1.0, 1.0])
    s = _robot(tmp_path / "snapshot", {"wall": box((0, -60, -60), (200, 60, 60)), "sp": sp},
               [("Wall:1", "wall", EYE, None, True), ("Spacer:1", "sp", EYE, None, False), ("Wall:2", "wall", _at(1000.0), None, True), ("Spacer:2", "sp", _at(1000.0 - 39.8) @ flip, None, False)])
    rep = _audit(s)
    assert [x["count"] for x in rep.lines["findings"]] == [1, 1]
    from jig.snapshot.loader import load

    unmeasured = [{**f, "numbers": {"overlap_volume_mm3": f["numbers"]["overlap_volume_mm3"]}} for f in rep.findings]
    assert len(groups.finding_lines(load(s), unmeasured)) == 2  # told apart by shape when the depths are not known


def test_rollers_along_a_shaft_are_one_line_and_shallow_clashes_come_last(tmp_path):
    shaft = cyl_x(0, 300, 0, 0, 4.0)
    roller = cut(cyl_x(0, 10, 0, 0, 12.0), cyl_x(-1, 11, 0, 0, 3.5))
    big = box((400, 0, 0), (500, 100, 5))  # 0.05 mm into the plate below it: the largest volume here, and shallow
    occ = [("Shaft:1", "shaft", EYE, None, True)]
    occ += [(f"Roller:{n}", "roller", _at(x), None, False) for n, x in enumerate((20.0, 53.0, 110.0, 171.5), 1)]
    occ += [("Big:1", "big", EYE, None, True), ("Under:1", "under", EYE, None, False)]
    rep = _audit(_robot(tmp_path / "snapshot", {"shaft": shaft, "roller": roller, "big": big, "under": box((400, 0, -10), (500, 100, 0.05))}, occ))
    assert len(rep.findings) == 5 and max(rep.findings, key=lambda f: f["numbers"]["overlap_volume_mm3"])["parts"] == ["Big:1", "Under:1"]
    _adds_up(rep)
    first, last = rep.lines["findings"]
    assert first["count"] == 4 and "along one axis" in first["summary"] and not first["shallow"]
    assert last["shallow"] and last["severity"] == "blocker" and last["places"][0]["parts"] == ["Big:1", "Under:1"]


def test_since_equals_a_full_audit_with_a_touch(tmp_path):
    from jig import audit
    from jig.audit import incremental
    from jig.snapshot.loader import load

    parts = {"plate": box((0, 0, 0), (50, 50, 5)), "pad": box((20, 20, 4.998), (25, 25, 10)), "foot": box((40, 40, 4.998), (45, 45, 10)), "far": box((200, 0, 0), (210, 10, 10)), "on": box((205, 0, 9.998), (209, 5, 20))}

    def robot(n, off):
        return _robot(tmp_path / n / "snapshot", parts, [("Plate:1", "plate", EYE, None, True), ("Pad:1", "pad", _at(off), None, False), ("Foot:1", "foot", EYE, None, False),
                                                       ("Far:1", "far", EYE, None, False), ("On:1", "on", EYE, None, False)])

    checks = ["interference"]
    old, new = robot("old", 0.0), robot("new", 1.0)
    rep = audit.run(old, checks=checks, workers=1)
    rep.checked["signatures"], rep.checked["settings"] = incremental.signatures(load(old)), incremental.settings(checks, 3.0, 5.0, None, ("reference", "removed"))
    rep.write(old.parent / "audit-report.json")
    full, since = audit.run(new, checks=checks, workers=1), incremental.audit_since(load(new), old, checks=checks, workers=1)
    assert not since.checked["incremental"]["full"] and full.findings == since.findings == []
    key = lambda r: sorted(tuple(t["parts"]) for t in r.checked["interference"]["overlaps_counted_as_touches"])
    assert key(full) == key(since) == [("Far:1", "On:1"), ("Foot:1", "Plate:1"), ("Pad:1", "Plate:1")]


def test_the_reply_is_never_over_its_limit():
    from jig.audit import cli
    from jig.core import round_floats

    ids = [f"Drivetrain:1+Module Left:1+Vendor Plate With Long Name:{i}" for i in range(400)]

    def line(i, hidden=False, words=60):
        return {"line": i, "check": "interference", "severity": "blocker", "confidence": "measured", "approximate": True, "summary": f"Part {i} " + "overlaps " * words + "(Approximate.)",
                "numbers": {f"number_{k}_mm": 1.23456 for k in range(12)}, "limit": {}, "pose": {f"Joint with a long name {k}": 12.5 for k in range(8)}, "picture": "/a/b/" + "c" * 150,
                "count": 1, "findings": [f"interference-{i:04d}"], "places": [{"parts": ["A", "B"], "hidden": hidden}]}

    base = {"ok": True, "cut_off": "cut off " * 100, "internal_error": "a bug " * 200, "task_errors": 3, "counts": {}, "unknowns_count": 900, "report": "/r/" + "d" * 300, "field": "field parts " * 200,
            "incremental": {"full": False, "added": ids, "removed": ids, "changed": ids, "rerun_focus": 400, "rerun_checks": {"in_full": ["rules"] * 40}}}
    unknowns = [{"check": "motion", "kind": f"a_long_kind_of_unknown_{i % 90}", "summary": "words " * 60, "reason": "", "count": 1, "unknowns": ["a"], "places": []} for i in range(900)]
    for found, unk in (([line(i) for i in range(12)], []), ([line(i, i > 20) for i in range(300)], unknowns), ([], unknowns), ([], [])):
        out = cli._short({"findings": found, "unknowns": unk}, base)
        assert len(json.dumps(round_floats(out), separators=(",", ":"))) <= cli.REPLY_BYTES, len(found)
        assert out["lines"]["findings"] == len(found) and out["report"] == base["report"] and out["task_errors"] == 3
        assert all(t.get("approximate") for t in out["top"])
        if len(found) == 300:
            assert out["more_blocker_lines_with_hidden_parts"] == 279 and out["more_blocker_lines"] == out["more_lines"] == 300 - len(out["top"])
    small = cli._short({"findings": [line(0, words=3)], "unknowns": []}, {"ok": True, "counts": {}, "unknowns_count": 0, "report": "r", "incremental": {"added": ids[:20]}})
    assert small["incremental"]["added"] == ids[:20]  # not cut when it fits


def _random_robot(out, seed: int, flush: bool = False):
    """Boxes on a plate with walls and posts, on slides or hinges that take them into each other and into the walls,
    and one on two stacked slides with a post it can reach only when both move. Some are drawn a little into the
    plate: by less than the touch floor (flush: those by nothing instead, all else the same), or really in;
    and some have one deep pin so small that its volume is under the floor's. On their way most slide under a ceiling
    drawn flush with their top, or a thousandth or two above it: a part moved out of the floor would meet it."""
    from jig.snapshot.models import Joint, RotateDof, SlideDof

    rng = np.random.default_rng(seed)
    # the stacked slides: the car starts at (220, 20) and the post stands at most 18 mm away along both axes
    px, py = 220.0 + rng.uniform(8.0, 15.0), 20.0 + rng.uniform(8.0, 15.0)
    plate = union(box((0, 0, 0), (300, 200, 5)), box((90, 0, 0), (100, 200, 25)), box((0, 90, 0), (210, 100, 25)), box((190, 0, 0), (200, 100, 25)), box((px, py, 0), (px + 8.0, py + 8.0, 25)))
    for x0, y0, x1, y1 in ((82, 60, 90, 100), (60, 82, 100, 90), (182, 60, 190, 100), (160, 82, 200, 90), (226, 14, px + 4.0, py + 1.0)):
        plate = union(plate, box((x0, y0, 17.0 + float(rng.choice([0.0, 0.0, 0.001, 0.002]))), (x1, y1, 20.0)))
    parts, occ, joints = {"plate": plate}, [("Plate:1", "plate", EYE, None, True)], []

    def depth() -> float:
        d = float(rng.choice([0.0005, 0.002, 0.004, 0.0045, 0.02, 1.0, 0.0]))
        return 0.0 if flush and d < 0.005 else d

    for n in range(2):
        x, y = 74.0 + 100.0 * n, 74.0  # the walls are 16 mm away
        deep = depth()
        w, h = rng.uniform(3.0, 4.4, 2)  # small faces: thin overlaps under 0.1 mm3
        solid = box((x, y, 5 - deep), (x + w, y + h, 17))
        if rng.random() < 0.3:
            solid = union(solid, box((x + 1.0, y + 1.0, 4.7), (x + 1.15, y + 1.15, 8.0)))
        parts[f"b{n}"] = solid
        occ.append((f"B{n}:1", f"b{n}", EYE, None, False))
        kind, along_x, travel, turn = rng.integers(0, 3), rng.random() < 0.5, float(rng.uniform(8.0, 24.0)), float(rng.uniform(20.0, 90.0))
        if kind == 1:
            joints.append(Joint(name=f"S{n}", type="slider", occurrence_one=f"B{n}:1", occurrence_two="Plate:1",
                                dofs=[SlideDof(axis=(1.0, 0.0, 0.0) if along_x else (0.0, 1.0, 0.0), value_mm=0.0, min_mm=0.0, max_mm=round(travel, 2), limits="both")]))
        elif kind == 2:
            joints.append(Joint(name=f"R{n}", type="revolute", occurrence_one=f"B{n}:1", occurrence_two="Plate:1",
                                dofs=[RotateDof(axis=(0.0, 0.0, 1.0), origin_mm=(x - 6.0, y, 0.0), value_deg=0.0, min_deg=0.0, max_deg=round(turn, 2), limits="both")]))
    deep = depth()
    parts["stage"], parts["car"] = box((-60, 0, 0), (-50, 10, 10)), box((220, 20, 5 - deep), (224, 24, 17))
    occ += [("Stage:1", "stage", EYE, None, False), ("Car:1", "car", EYE, None, False)]
    for name, one, two, axis in (("X", "Stage:1", "Plate:1", (0.0, 1.0, 0.0)), ("Y", "Car:1", "Stage:1", (1.0, 0.0, 0.0))):
        joints.append(Joint(name=name, type="slider", occurrence_one=one, occurrence_two=two, dofs=[SlideDof(axis=axis, value_mm=0.0, min_mm=0.0, max_mm=18.0, limits="both")]))
    return _robot(out, parts, occ, joints=joints)


def _clashes(rep) -> dict:
    return {(f["check"], tuple(f["parts"])): f["numbers"].get("overlap_depth_mm", 0.0) for f in rep.findings}


SEEDS = range(8)


@pytest.fixture(scope="module")
def pairs_of_robots(tmp_path_factory):
    """Per seed the audits of the robot as drawn and drawn flush, run when first asked for."""
    from jig import audit

    done = {}

    def get(seed: int):
        if seed not in done:
            out = tmp_path_factory.mktemp(f"random{seed}")
            done[seed] = [audit.run(_random_robot(out / n / "snapshot", seed, flush=n == "flush"), checks=["interference", "motion", "combined"], workers=1)
                          for n in ("drawn", "flush")]
        return done[seed]

    return get


@pytest.mark.parametrize("seed", SEEDS)
def test_a_thin_overlap_hides_nothing_a_flush_drawing_shows(pairs_of_robots, seed):
    """The same robot with its thin overlaps drawn flush has the same clashes, in the saved pose, in motion and with
    two joints moved; and the thin overlaps themselves are all listed as touches, each really thin."""
    from jig.audit.checks.interference import SKIN_MM

    drawn, flush = pairs_of_robots(seed)
    a, b = _clashes(drawn), _clashes(flush)
    assert set(a) == set(b), (set(a) ^ set(b), [f["summary"] for f in flush.findings])
    # In motion never less deep, and equally deep but for a part that sits between two faces while it hits a third (too
    # deep then: moving it clear of all three takes further). With two joints the pose reported is the one with the
    # largest shared volume, and a part wholly inside another has many: only the same order of depth there.
    off = {k: (a[k], b[k]) for k in a if abs(a[k] - b[k]) > 0.05}
    assert all(x > y if k[0] == "motion" else k[0] == "combined" and x > y / 2 for k, (x, y) in off.items()) and sum(k[0] == "motion" for k in off) <= 1, off
    touches = drawn.checked["interference"]["overlaps_counted_as_touches"]
    assert all(t["depth_mm"] < SKIN_MM and t["mean_thickness_mm"] < SKIN_MM for t in touches)
    assert not flush.checked["interference"]["overlaps_counted_as_touches"]
    assert sorted(u["kind"] for u in drawn.unknowns) == sorted(u["kind"] for u in flush.unknowns)
    for rep in (drawn, flush):
        _adds_up(rep)
        assert all(x["count"] == len(x["findings"]) == len(x["places"]) for x in rep.lines["findings"])


def test_the_random_robots_try_every_way_to_hide_a_clash(pairs_of_robots, tmp_path, monkeypatch):
    """What the test above is worth: among its robots are thin overlaps that slide into a wall, that meet a post with two
    joints moved, that slide under a flush ceiling, and tiny deep pins."""
    from jig import audit
    from jig.audit import shared

    seen = {"motion": 0, "combined": 0, "pin": 0, "ceiling": 0}
    real = shared._is_thin

    def counted(o):
        thin = real(o)
        seen["ceiling"] += thin
        return thin

    monkeypatch.setattr(shared, "_is_thin", counted)
    for seed in SEEDS:
        rep = audit.run(_random_robot(tmp_path / str(seed) / "snapshot", seed), checks=["interference", "motion"], workers=1) if seed < 3 else pairs_of_robots(seed)[0]
        thin = {tuple(t["parts"]) for t in rep.checked["interference"]["overlaps_counted_as_touches"]}
        for f in rep.findings:
            if f["check"] in seen:
                seen[f["check"]] += tuple(f["parts"]) in thin
            seen["pin"] += f["check"] == "interference" and f["numbers"]["overlap_volume_mm3"] < 0.1 and f["numbers"].get("overlap_depth_mm", 0.0) > 0.25
    assert min(seen.values()) >= 1, seen


def test_a_mixed_robot_adds_up_and_since_equals_a_full_audit(tmp_path, capsys):
    """Saved-pose clashes, a duplicate, clashes in motion and thin overlaps at once, through the command: the counts add
    up in the report and in the reply, and an audit of what changed gives the findings and the lines of a full one."""
    from jig.cli import main

    solids = {"rail": RAIL, "car": box((25, 5, 4.998), (30, 10, 12)), "plate": box((0, 0, 0), (50, 50, 5)), "base": box((0, 0, 0), (51, 50, 5)),
              "arm": box((10, 10, 4), (20, 20, 40)), "pad": box((30, 30, 4.0), (35, 35, 9))}

    def robot(name, off):
        from jig.snapshot.models import Joint, SlideDof

        occ, joints = [], []
        for k in range(2):
            occ += [(f"Rail:{k}", "rail", _at(300.0 * k), None, True), (f"Car:{k}", "car", _at(300.0 * k), None, False)]
            joints.append(Joint(name=f"S{k}", type="slider", occurrence_one=f"Car:{k}", occurrence_two=f"Rail:{k}",
                                dofs=[SlideDof(axis=(1.0, 0.0, 0.0), value_mm=0.0, min_mm=0.0, max_mm=20.0, limits="both")]))
            occ += [(f"Plate:{k}", "plate", _at(300.0 * k, 400.0), None, True), (f"Arm:{k}", "arm", _at(300.0 * k, 400.0), None, False)]
        occ += [("Dup:1", "arm", _at(0.0, 800.0), None, False), ("Dup:2", "arm", _at(0.0, 800.0), None, False),
                ("Pad:1", "pad", _at(off, 1000.0), None, False), ("Plate:9", "base", _at(0.0, 1000.0), None, True)]
        return _robot(tmp_path / name / "snapshot", solids, occ, joints=joints)

    def command(*argv):
        assert main(["audit", *map(str, argv), "--checks", "interference,modelling,motion,combined,clearance,unknowns", "--workers", "1"]) == 0
        return json.loads(capsys.readouterr().out)

    old, new = robot("old", 0.0), robot("new", 3.0)
    command(old)
    replies = {"since": command(new, "--since", old, "--out", tmp_path / "since.json"), "full": command(new, "--out", tmp_path / "full.json")}
    reports = {n: json.loads((tmp_path / f"{n}.json").read_text(encoding="utf-8")) for n in replies}
    for n, r in replies.items():
        d = reports[n]
        # said once, before the counts and the lines, and on no line
        assert list(r)[:3] == ["ok", "about", "counts"] and "about the CAD" in r["about"] and "real robot" in r["about"]
        assert d["lines"]["about"] == r["about"] and not any("real robot" in x["summary"] for x in d["lines"]["findings"])
        shown = d["lines"]["findings"]
        assert sorted(i for x in shown for i in x["findings"]) == sorted(f["id"] for f in d["findings"])
        assert sum(x["count"] for x in shown) == len(d["findings"]) == sum(r["counts"].values()) and r["lines"]["findings"] == len(shown)
        assert len(r["top"]) + r["more_lines"] == len(shown) and r["touches"] == len(d["checked"]["interference"]["overlaps_counted_as_touches"])
        assert {f["check"] for f in d["findings"]} >= {"interference", "modelling", "motion"}
    assert not replies["since"]["incremental"]["full"]
    key = lambda f: (f["check"], f["severity"], f["parts"], f["summary"])
    assert sorted(map(key, reports["since"]["findings"])) == sorted(map(key, reports["full"]["findings"]))
    assert [(x["count"], x["summary"]) for x in reports["since"]["lines"]["findings"]] == [(x["count"], x["summary"]) for x in reports["full"]["lines"]["findings"]]


def test_the_order_of_the_lines(tmp_path):
    """Within a severity: deep in view, deep with a hidden part, shallow in view, shallow with a hidden part; and
    by shared volume among themselves, whether or not a depth is known."""
    from jig.snapshot.loader import load

    parts, occ = {}, []
    for n in range(6):
        parts[f"a{n}"], parts[f"b{n}"] = box((0, 0, 0), (10 + n, 10, 5)), box((0, 0, 4), (10 + n, 10, 12 + n))
        occ += [(f"A:{n}", f"a{n}", _at(100.0 * n), None, True), (f"B:{n}", f"b{n}", _at(100.0 * n), None, False)]
    snap = load(_robot(tmp_path / "snapshot", parts, occ))
    #        volume, depth, hidden
    rows = [(5.0, 9.0, False), (900.0, 0.02, True), (300.0, None, False), (800.0, 0.02, False), (700.0, 4.0, True), (400.0, 0.5, False)]
    found = [{"id": f"interference-{n:04d}", "check": "interference", "severity": "blocker", "confidence": "measured", "parts": [f"A:{n}", f"B:{n}"], "names": ["A", "B"], "pose": {},
              "numbers": {"overlap_volume_mm3": v, **({"overlap_depth_mm": d} if d is not None else {})}, "limit": {}, "hidden_involved": h, "picture": None, "summary": f"clash {n}"}
             for n, (v, d, h) in enumerate(rows)]
    lines = groups.finding_lines(snap, found)
    assert [int(x["findings"][0][-1]) for x in lines] == [5, 2, 0, 4, 3, 1]
