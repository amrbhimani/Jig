"""A clearance resting on audit work that was not measured is unknown, never a pass.

Each way the audit can leave a pair, sweep or search unmeasured (its deadline, the exact check's
per-pair limit or the memory limit, the motion budget, a sweep's own limit, a boolean the kernel
could not compute) is forced by patching the audit's report, not by machine speed: the real audit
runs once on the rail sensor mount (clean test robot) and each test adds one unknown of the kind
the audit writes. A control with everything measured still passes, and so does a requirement whose
own parts were all measured when unrelated work was cut off. One end-to-end run gives the audit a
deadline it cannot meet."""

from __future__ import annotations

import copy
import json
import re
from pathlib import Path

import pytest

from jig import audit
from jig.pipeline import audit_adapter, fit
from jig.pipeline.brief import freeze, load
from pipeline.defects import make_case

AUDIT_SRC = Path(audit.__file__).parent

# (kind, check, reason, joints: "lift" = the named motion's joint) as the audit writes them
REASONS = [
    ("pairs_not_measured", "interference", "not measured: deadline", ()),
    ("contact_not_measured", "interference", "exact contact check stopped at its limit", ()),  # per-pair limit or memory limit
    ("overlap_not_measured", "interference", "exact overlap check stopped at its limit", ()),  # also a failed boolean
    ("part_box_not_known", "interference", "no exact box for a part whose mesh is not closed", ()),
    ("pose_pairs_not_measured", "interference", "not measured: deadline", ()),
    ("sweeps_not_run", "motion", "motion check time budget spent", ("lift",)),
    ("sweeps_not_run", "motion", "not measured: deadline", ("lift",)),
    ("sweep_not_finished", "motion", "motion sweep stopped at its limit", ("lift",)),
    ("sweep_boolean_failed", "motion", "shared-volume boolean failed during the sweep", ("lift",)),
    ("overlapping_pair_not_swept", "motion", "the parts overlap in the saved pose", ("lift",)),
    ("clearances_not_measured", "clearance", "not measured: deadline", ("lift",)),
    ("combined_searches_not_run", "combined", "not measured: deadline", ("lift",)),
    ("combined_search_not_finished", "combined", "combined search stopped short", ("lift",)),
    ("joint_not_movable_alone", "unknowns", "the joint is in a closed loop", ("lift",)),
    ("pose_not_modelled", "unknowns", "joint has no range in the CAD", ("lift",)),
    ("named_pose_not_modelled", "unknowns", "the pose cannot be set", ()),
]
# "not ..." kinds about the CAD or the rules, not about a pair, sweep or search left unmeasured
NOT_MEASUREMENT = {"note_not_checked", "starting_pose_not_named", "motor_not_identified", "belt_length_not_checked",
                   "gear_mesh_not_checked", "joint_suppressed"}


def test_every_unmeasured_kind_the_audit_writes_is_listed():
    """A new kind of "not measured" in the audit must be added to UNMEASURED, or it would pass."""
    kinds = set()
    for f in AUDIT_SRC.rglob("*.py"):
        for m in re.finditer(r'unknown\(\s*"\w+",\s*f?"([\w{}]+)"', f.read_text(encoding="utf-8")):
            k = m.group(1)
            kinds |= {k.replace("{what}", w) for w in ("contact", "overlap")} if "{what}" in k else {k}
    assert "pairs_not_measured" in kinds, "the audit's unknown kinds were not found: update this test"
    unmeasured = {k for k in kinds if re.search(r"_not_\w+$|_failed$|_cut_off$|_stopped$", k)} - NOT_MEASUREMENT
    # every such kind is unmeasured work, in the list or caught by the family pattern
    assert all(audit_adapter.is_unmeasured({"kind": k}) for k in unmeasured), sorted(
        k for k in unmeasured if not audit_adapter.is_unmeasured({"kind": k}))
    assert {k for k, *_ in REASONS} == set(audit_adapter.UNMEASURED)


@pytest.fixture(scope="module")
def built(tmp_path_factory, snap):
    """The rail sensor mount built and placed in the clean robot, and the real audit report for R11."""
    from jig.measure import load_shape
    from jig.pipeline.runner import run

    root = tmp_path_factory.mktemp("unmeasured")
    bp = make_case("rail-sensor-mount", root / "case")
    freeze(bp, approved_by="user", approved_on="2026-12-21")
    run(bp, bp.parent / "parts", run_dir=root / "run", stages=("part",))
    brief = load(bp)
    shapes = {p.id: load_shape(root / "run" / "built" / f"{p.id}.brep") for p in brief.parts}
    ov = fit.make_overlay(snap, brief, shapes)
    real = {}
    original = audit.run

    def once(*a, **kw):  # the real audit, run once per focus
        key = tuple(sorted(kw.get("focus") or []))
        if key not in real:
            real[key] = original(*a, **kw)
        return copy.deepcopy(real[key])

    return brief, ov, shapes, once


def _check(built, monkeypatch, extra=(), include_nearby=None):
    brief, ov, shapes, once = built
    r = brief.requirement("R11")
    if include_nearby is not None:
        r = r.model_copy(update={"include_nearby_joints": include_nearby})

    def patched(*a, **kw):
        rep = once(*a, **kw)
        rep.unknowns += [copy.deepcopy(u) for u in extra]
        return rep

    monkeypatch.setattr(audit, "run", patched)
    return fit.check_clearance(r, fit.FitContext(brief, ov, shapes))


def _unknown(kind, check, reason, parts, joints=(), names=None):
    from jig.audit.report import unknown

    return unknown(check, kind, f"{len(parts)} things of kind {kind} were not measured: {reason}.", parts=parts,
                   names=names or parts, joints=list(joints), numbers={"pairs": 1}, reason=reason)


def _ids(built):
    brief, ov, _shapes, _once = built
    new = [ov.new_occurrences[p.id] for p in brief.parts if p.placement is not None]
    robot = sorted(o for o in ov.occurrences if not ov.is_new(o) and "field" not in ov.occurrences[o].tags)
    return new, robot


def test_control_everything_measured_passes(built, monkeypatch):
    res = _check(built, monkeypatch)
    assert res["status"] == "pass", res.get("message")
    assert "not_measured" not in res["measured"] and "audit_cut_off" not in res["measured"]
    assert res["measured"]["audit_counts"]["given_poses"] >= 1


@pytest.mark.parametrize("kind, check, reason, joints", REASONS, ids=[f"{k}-{r.split()[-1]}" for k, _c, r, _j in REASONS])
def test_unmeasured_work_on_its_parts_is_unknown(built, monkeypatch, kind, check, reason, joints):
    new, robot = _ids(built)
    lift = built[0].motion("Lift travel").joint
    u = _unknown(kind, check, reason, [new[0], robot[0]], [lift for _ in joints], names=["Sensor bracket", "Lift carriage"])
    res = _check(built, monkeypatch, [u])
    assert res["status"] == "unknown", res
    (nm,) = res["measured"]["not_measured"]
    assert nm["kind"] == kind and nm["reason"] == reason and nm["names"] == ["Sensor bracket", "Lift carriage"]
    assert res["message"].startswith("R11: not known, because the audit did not measure everything") and reason in res["message"]
    assert u["summary"].rstrip(".") in res["message"]


def test_unrelated_cut_off_work_still_passes(built, monkeypatch):
    """Work about other parts, or (when only the named motions count) another joint, is not what R11 rests on."""
    new, robot = _ids(built)
    lift = built[0].motion("Lift travel").joint
    other_joint = next(j for j in built[1].joints if j != lift)
    elsewhere = _unknown("pairs_not_measured", "interference", "not measured: deadline", robot[:2])
    assert _check(built, monkeypatch, [elsewhere])["status"] == "pass"
    nearby = _unknown("sweeps_not_run", "motion", "not measured: deadline", [new[0], robot[0]], [other_joint])
    assert _check(built, monkeypatch, [nearby], include_nearby=False)["status"] == "pass"
    assert _check(built, monkeypatch, [nearby], include_nearby=True)["status"] == "unknown"


def test_an_incomplete_part_list_proves_nothing(built, monkeypatch):
    """The audit lists at most 40 parts and no pairs: a list that may be cut, or none, cannot show
    that the requirement's parts were measured, so the requirement is unknown."""
    _new, robot = _ids(built)
    others = [f"other-{i}" for i in range(40)]  # 40 parts, none of them the new part
    cut = _unknown("pairs_not_measured", "interference", "not measured: deadline", others)
    cut["numbers"] = {"pairs": 300, "parts": 57}
    res = _check(built, monkeypatch, [cut])
    assert res["status"] == "unknown" and res["measured"]["not_measured"][0]["kind"] == "pairs_not_measured"
    fewer = _unknown("pairs_not_measured", "interference", "not measured: deadline", robot[:3])
    fewer["numbers"] = {"pairs": 9, "parts": 12}  # a count that says there are more than listed
    assert _check(built, monkeypatch, [fewer])["status"] == "unknown"
    nameless = _unknown("contact_not_measured", "interference", "exact contact check stopped at its limit", [])
    assert _check(built, monkeypatch, [nameless])["status"] == "unknown"
    complete = _unknown("pairs_not_measured", "interference", "not measured: deadline", robot[:3])
    complete["numbers"] = {"pairs": 3, "parts": 3}
    assert _check(built, monkeypatch, [complete])["status"] == "pass"


def test_an_unrecognised_kind_of_unmeasured_work_is_unknown(built, monkeypatch):
    """A kind the audit may add later in this family is unmeasured until listed: never a pass. Its
    reason is quoted as it is, not parsed."""
    new, robot = _ids(built)
    u = _unknown("widget_checks_not_finished", "interference", "the frobnicator gave up after 3 tries", [new[0], robot[0]])
    assert "widget_checks_not_finished" not in audit_adapter.UNMEASURED
    res = _check(built, monkeypatch, [u])
    assert res["status"] == "unknown" and "the frobnicator gave up after 3 tries" in res["message"]
    other = _unknown("belt_length_unreadable", "drivetrain", "no belt in the CAD", [new[0], robot[0]])
    assert _check(built, monkeypatch, [other])["status"] == "pass"  # an unknown about the CAD, not unmeasured work


def test_a_measured_clash_still_fails(built, monkeypatch):
    """Unmeasured work elsewhere never hides a failure that was measured."""
    new, robot = _ids(built)
    brief, ov, shapes, once = built

    def clash(*a, **kw):
        rep = once(*a, **kw)
        rep.findings.append({"id": "interference-9999", "check": "interference", "severity": "blocker", "parts": [new[0], robot[0]],
                             "names": ["a", "b"], "pose": {}, "numbers": {"overlap_volume_mm3": 12.0}, "summary": "a overlaps b by 12 mm3."})
        rep.unknowns.append(_unknown("pairs_not_measured", "interference", "not measured: deadline", [new[0], robot[1]]))
        return rep

    monkeypatch.setattr(audit, "run", clash)
    res = fit.check_clearance(brief.requirement("R11"), fit.FitContext(brief, ov, shapes))
    assert res["status"] == "fail" and "a overlaps b" in res["message"] and res["measured"]["not_measured"]


def test_work_over_a_named_and_an_unnamed_joint_counts(built, monkeypatch):
    """Some unknowns gather work over several joints (clearances_not_measured, combined searches):
    with only the named motions counting, one that shares any joint with them is what the
    requirement rests on. A joint name the robot does not have counts as shared."""
    new, robot = _ids(built)
    lift = built[0].motion("Lift travel").joint
    other = next(j for j in built[1].joints if j != lift)
    both = _unknown("combined_searches_not_run", "combined", "not measured: deadline", [new[0], robot[0]], [lift, other])
    assert _check(built, monkeypatch, [both], include_nearby=False)["status"] == "unknown"
    clr = _unknown("clearances_not_measured", "clearance", "not measured: deadline", [new[0], robot[0]], [other, lift])
    assert _check(built, monkeypatch, [clr], include_nearby=False)["status"] == "unknown"
    by_id = _unknown("sweeps_not_run", "motion", "not measured: deadline", [new[0], robot[0]], ["joint-7f3a"])
    assert _check(built, monkeypatch, [by_id], include_nearby=False)["status"] == "unknown"
    only_other = _unknown("sweeps_not_run", "motion", "not measured: deadline", [new[0], robot[0]], [other])
    assert _check(built, monkeypatch, [only_other], include_nearby=False)["status"] == "pass"


def test_an_accepted_risk_does_not_cover_unmeasured_work(built, monkeypatch):
    """Every measured clash accepted, and other work not measured: unknown, with the accepted rows."""
    from jig.pipeline.brief import AcceptedRisk

    new, robot = _ids(built)
    brief, ov, shapes, once = built
    pid = next(p.id for p in brief.parts if p.placement is not None)
    rec = AcceptedRisk(id="A1", requirement="R11", parts=[pid, robot[0]], numbers={"overlap_volume_mm3": 20.0},
                       accepted_by="user", accepted_on="2026-12-21", reason="foam", source=brief.requirement("R11").source)
    b2 = brief.model_copy(update={"accepted": [rec]})

    def run(extra):
        def patched(*a, **kw):
            rep = once(*a, **kw)
            rep.findings.append({"id": "interference-9999", "check": "interference", "severity": "blocker", "parts": [new[0], robot[0]],
                                 "names": ["a", "b"], "pose": {}, "numbers": {"overlap_volume_mm3": 12.0}, "summary": "a overlaps b by 12 mm3."})
            rep.unknowns += extra
            return rep

        monkeypatch.setattr(audit, "run", patched)
        return fit.check_clearance(b2.requirement("R11"), fit.FitContext(b2, ov, shapes))

    assert run([])["status"] == "accepted"
    res = run([_unknown("pairs_not_measured", "interference", "not measured: deadline", [new[0], robot[1]])])
    assert res["status"] == "unknown" and res["measured"]["accepted"][0]["id"] == "A1" and res["accepted"] == ["A1"]
    assert "not measured: deadline" in res["message"] and res["measured"]["not_measured"]


def test_a_deadline_the_audit_cannot_meet(make_case, capsys):
    """End to end, the real audit: `jig check --audit-deadline-s` too short for it. R11 is unknown and
    says why, the fit stage is not a pass, the cut-off is in the reply and summary.json; the same call
    again reuses it, and a call without the deadline measures everything and passes."""
    from jig.cli import main

    case = make_case("rail-sensor-mount")
    argv = ["check", str(case.brief), "--parts", str(case.parts), "--snapshot", str(case.snap.root), "--run-dir", str(case.run_dir),
            "--stage", "fit"]
    with pytest.raises(SystemExit) as e:
        main([*argv, "--audit-deadline-s", "0.000001"])
    assert e.value.code == 1
    doc = json.loads(capsys.readouterr().out)
    assert doc["status"] == "review" and doc["stages"]["fit"]["status"] == "unknown"
    assert [c["id"] for c in doc["audit_cut_off"]] == ["R11"] and "cut off" in doc["audit_cut_off"][0]["cut_off"]
    r11 = case.result("R11")
    assert r11["status"] == "unknown" and "not measured: deadline" in r11["message"]
    assert all(u["reason"] == "not measured: deadline" for u in r11["measured"]["not_measured"])
    summary = json.loads((case.run_dir / "summary.json").read_text(encoding="utf-8"))
    assert summary["audit_cut_off"] == doc["audit_cut_off"]
    assert any(t["id"] == "R11" for t in summary["to_check"])

    with pytest.raises(SystemExit):
        main([*argv, "--audit-deadline-s", "0.000001"])
    capsys.readouterr()
    assert "R11" not in json.loads((case.run_dir / "summary.json").read_text(encoding="utf-8"))["rerun"]

    assert main(argv) == 0
    doc = json.loads(capsys.readouterr().out)
    assert doc["status"] == "pass" and "audit_cut_off" not in doc
    assert case.result("R11")["status"] == "pass"


def test_a_failed_boolean_is_not_zero_overlap(monkeypatch):
    """The part stage's keep-outs and the fit stage's keep-outs and screwdriver paths measure shared
    volume: a boolean the kernel could not compute is an error (the check is unknown), not 0."""
    from types import SimpleNamespace

    from build123d import Box

    from jig.audit import geom
    from jig.core import JigError
    from jig.pipeline import partcheck

    a, b = Box(10, 10, 10), Box(10, 10, 10)
    assert partcheck.overlap_volume(a, b) == pytest.approx(1000.0)
    monkeypatch.setattr(geom, "_common_of", lambda *_: geom.Common(float("nan"), None, False, "patched"))
    assert partcheck.overlap_volume(a, b) == pytest.approx(1000.0)  # the parts' meshes know (jig.audit.shared)
    monkeypatch.setattr(geom, "solid_triangles", lambda *_: None)
    with pytest.raises(JigError) as e:
        partcheck.overlap_volume(a, b)
    assert e.value.code == "boolean_failed" and e.value.data["fix"]
    r = SimpleNamespace(id="R9", kind="keep_out", box=SimpleNamespace(min_mm=(-1, -1, -1), max_mm=(1, 1, 1)), min_mm=0.0)
    with pytest.raises(JigError):
        partcheck.check_keep_out_part(r, SimpleNamespace(name="Block", id="block"), a, None)
