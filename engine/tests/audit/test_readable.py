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


def test_clashes_inside_a_bought_part_are_one_note(bought):
    rep = _audit(bought)
    assert len(rep.findings) == 4 and {f["severity"] for f in rep.findings} == {"blocker"}
    _adds_up(rep)
    by = {x["severity"]: [y for y in rep.lines["findings"] if y["severity"] == x["severity"]] for x in rep.lines["findings"]}
    (note,) = by["note"]
    assert note["count"] == 2 and note["bought_part"] == ["Gearbox:1", "Gearbox:2"] and note["severity_of_each"] == {"blocker": 2}
    assert "goBILDA 5203-2402-0014 (2 of them)" in note["summary"] and "36.0 mm³" in note["summary"]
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
                "picture": None, "summary": f"Part number {i} with a long name " * 12, "count": 3, "findings": [f"interference-{i:04d}", "x", "y"], "line": i}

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
