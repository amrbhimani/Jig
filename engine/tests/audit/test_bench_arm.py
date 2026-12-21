"""The audit on the hand-built bench arm (tests/audit/assembly2.py): each check on its own, the
report contract, focus, caller poses, pictures, the CLI and the scorer. The expected numbers come
from the assembly's dimensions, not from an earlier audit run."""

import json
import math
from pathlib import Path

import numpy as np
import pytest
from assembly2 import CLIP_GAP_MM, GEAR_CENTRE_MM, SINK_MM, arm_clash_range_deg

from jig import audit
from jig.cli import main

CONTRACT_KEYS = {"id", "check", "severity", "confidence", "parts", "names", "pose", "numbers", "limit", "hidden_involved", "picture", "summary"}


def only(report, check):
    found = [f for f in report.findings if f["check"] == check]
    assert len(found) == 1, [f["summary"] for f in report.findings]
    return found[0]


def test_whole_audit_scores_clean(bench_report, bench_dir):
    s = audit.score(bench_report, bench_dir / "ground-truth.json")
    assert s["found"] == s["faults"] == 4
    assert s["ok"], s
    assert bench_report.unknowns == []


def test_findings_follow_the_contract(bench_report):
    sev = {"blocker": 0, "warning": 1, "note": 2}
    ranks = [sev[f["severity"]] for f in bench_report.findings]
    assert ranks == sorted(ranks)
    for f in bench_report.findings:
        assert set(f) == CONTRACT_KEYS
        assert f["id"].startswith(f["check"] + "-")
        assert f["confidence"] in ("measured", "sampled", "inferred")
        for k in list(f["numbers"]) + list(f["limit"]):
            assert k.endswith(("_mm", "_mm3", "_deg", "_g", "_count")), k  # units in the key names


def test_interference(bench):
    r = audit.run(bench, checks=["interference"], workers=1)
    f = only(r, "interference")
    assert f["severity"] == "blocker" and f["confidence"] == "measured"
    assert set(f["parts"]) == {"Camera Block:1", "Base Slab:1"}
    assert f["numbers"]["overlap_volume_mm3"] == pytest.approx(30 * 30 * SINK_MM, rel=1e-6)
    assert f["numbers"]["overlap_depth_mm"] == pytest.approx(SINK_MM, abs=0.01)
    c = r.checked["interference"]
    # every touching pair is listed: slab on mat, mast/pillar/gears on slab, arm on mast
    touching = {tuple(sorted(x["parts"])) for x in c["contacts"]}
    assert ("Base Slab:1", "Floor Mat:1") in touching
    assert ("Mast:1", "Swing Arm:1") in touching
    assert c["touching_pairs"] == len(c["contacts"]) == 6
    assert c["clashes"] == 1


def test_motion(bench):
    r = audit.run(bench, checks=["motion"], workers=1)
    f = only(r, "motion")
    lo, hi = arm_clash_range_deg()
    n = f["numbers"]
    assert f["confidence"] == "sampled"
    assert n["clash_from_deg"] == pytest.approx(lo, abs=0.05)
    assert n["clash_to_deg"] == pytest.approx(hi, abs=0.05)
    assert lo < n["worst_at_deg"] < hi
    assert n["overlap_depth_mm"] == pytest.approx(15.0, abs=0.01)  # lift the arm over the pillar
    assert n["saved_pose_clearance_mm"] == pytest.approx(34.0, abs=0.01)
    assert f["pose"] == {"Swing": pytest.approx(n["worst_at_deg"])}
    # while touching, no point of the arm moves more than 1 mm a step (the speed bound is conservative)
    assert 0 < n["step_while_touching_deg"] <= math.degrees(1.0 / math.hypot(158, 6))


def test_motion_by_the_mesh_path_matches(bench, monkeypatch):
    """The same sweeps with every pair treated as heavy (mesh bounds, staged exact distance within
    the window, overlap first where the meshes cross): the same clash, to the bisection tolerance,
    and the same closest approaches where they are exact."""
    from jig.audit import contact

    light = audit.run(bench, checks=["motion"], workers=1)
    monkeypatch.setattr(contact, "LIGHT_FACE_PAIRS", -1)
    heavy = audit.run(bench, checks=["motion"], workers=1)
    a, b = only(light, "motion")["numbers"], only(heavy, "motion")["numbers"]
    assert set(a) == set(b)
    for k in ("clash_from_deg", "clash_to_deg"):
        assert b[k] == pytest.approx(a[k], abs=0.002)  # edges bisected to 0.001 mm of travel at 158 mm
    assert b["overlap_depth_mm"] == pytest.approx(a["overlap_depth_mm"], abs=0.01)
    joints = heavy.checked["motion"]["joints"]["Swing"]
    assert joints["exact_distance_calls"] < joints["distance_calls"]  # far samples took a bound
    near = {tuple(c["parts"]): c["clearance_mm"] for c in light.checked.get("closest", [])}
    for c in heavy.checked.get("closest", []):
        if tuple(c["parts"]) in near:
            assert c["clearance_mm"] == pytest.approx(near[tuple(c["parts"])], abs=1e-4)


@pytest.mark.slow
def test_clash_numbers_do_not_depend_on_samples_or_workers(bench, monkeypatch):
    """Where the sweep's samples fall follows mesh distances, which differ with each machine's
    tessellation; the clash's numbers are measured between its bisected edges, so they stay put
    when the samples move (every pair on the mesh path), with one worker or several, and with a
    memory budget so small that workers drop their caches after every task."""
    from jig.audit import contact, parallel

    base = only(audit.run(bench, checks=["motion"], workers=2), "motion")["numbers"]
    monkeypatch.setattr(parallel, "MEMORY_BUDGET_MB", 1.0)
    small = only(audit.run(bench, checks=["motion"], workers=2), "motion")["numbers"]
    monkeypatch.setattr(contact, "LIGHT_FACE_PAIRS", -1)
    moved = only(audit.run(bench, checks=["motion"], workers=1), "motion")["numbers"]
    for n in (small, moved):
        assert n["overlap_depth_mm"] == pytest.approx(base["overlap_depth_mm"], abs=1e-3)
        assert n["worst_at_deg"] == pytest.approx(base["worst_at_deg"], abs=0.01)
        assert n["max_overlap_volume_mm3"] == pytest.approx(base["max_overlap_volume_mm3"], rel=1e-3)
        assert f"{n['overlap_depth_mm']:.2f}" == f"{base['overlap_depth_mm']:.2f}"


def test_motion_budget_spent_leaves_unknowns(bench):
    """With no CPU to spare, the cheapest sweep runs and the rest are one unknown for the joint,
    never a pass."""
    r = audit.run(bench, checks=["motion"], workers=1, motion_budget_s=1e-9)
    (u,) = [u for u in r.unknowns if u["kind"] == "sweeps_not_run"]
    swing = r.checked["motion"]["joints"]["Swing"]
    assert u["joints"] == ["Swing"] and u["numbers"]["pairs"] == swing["sweeps_not_run"] == swing["pairs"] - 1


def test_drivetrain(bench):
    r = audit.run(bench, checks=["drivetrain"], workers=1)
    f = only(r, "drivetrain")
    n = f["numbers"]
    assert n["module_mm"] == pytest.approx(1.0, abs=1e-6)
    assert n["centre_distance_mm"] == pytest.approx(GEAR_CENTRE_MM, abs=1e-6)
    assert n["centre_for_mesh_mm"] == pytest.approx(30.0, abs=1e-6)
    assert "skip" in f["summary"]


def test_modelling(bench):
    r = audit.run(bench, checks=["modelling"], workers=1)
    f = only(r, "modelling")
    assert set(f["parts"]) == {"Cable Clip:1", "Base Slab:1"}  # the loose part and its nearest
    assert f["numbers"]["gap_mm"] == pytest.approx(CLIP_GAP_MM, abs=1e-6)
    assert r.checked["modelling"]["default_material"] == "Steel"  # no body is left at it


@pytest.mark.parametrize("check", ["clearance", "combined", "rules", "unknowns"])
def test_checks_with_nothing_to_report(bench, check):
    r = audit.run(bench, checks=[check], workers=1)
    assert r.findings == [] and r.unknowns == []
    assert check in r.checked


def test_mass(bench):
    r = audit.run(bench, checks=["mass"], workers=1)
    alu = 200 * 200 * 10 + math.pi * 64 * 150 + 150 * 12 * 10 + 20 * 20 * 105
    acetal = 30 * 30 * 35 + math.pi * (121 + 441) * 8 + 10 * 10 * 4
    m = r.checked["mass"]
    assert m["total_mass_g"] == pytest.approx((alu * 2.68 + acetal * 1.41) / 1000, rel=1e-6)
    assert sum(m["mass_by_subsystem_g"].values()) == pytest.approx(m["total_mass_g"], rel=1e-9)
    assert r.findings == [] and r.unknowns == []


def test_focus_keeps_only_findings_on_those_parts(bench):
    r = audit.run(bench, focus=["Spur Gear 20T Mod1:1"], workers=1)
    assert [f["check"] for f in r.findings] == ["drivetrain"]


def test_caller_pose_is_checked(bench):
    r = audit.run(bench, checks=["interference"], poses=[{"Swing": 25.0}], workers=1)
    hit = [f for f in r.findings if f["pose"] == {"Swing": 25.0}]
    assert len(hit) == 1 and set(hit[0]["parts"]) == {"Swing Arm:1", "Stop Pillar:1"}


def test_bad_input_is_refused(bench):
    from jig.core import JigError

    with pytest.raises(JigError):
        audit.run(bench, checks=["nonsense"])
    with pytest.raises(JigError):
        audit.run(bench, focus=["No Such Part:1"])
    with pytest.raises(JigError):
        audit.run(bench, floor_mm=6.0)  # above the preferred 5 mm


def test_pictures_one_per_finding(bench, tmp_path):
    r = audit.run(bench, checks=["interference", "drivetrain"], pictures_dir=tmp_path, workers=1)
    assert len(r.findings) == 2
    assert r.checked["pictures"]["errors"] == []
    for f in r.findings:
        p = Path(f["picture"])
        assert p.is_file() and p.parent == tmp_path and p.stat().st_size > 1000


def test_cli_audit_and_score(bench_dir, tmp_path, capsys):
    out = tmp_path / "report.json"
    assert main(["audit", str(bench_dir / "snapshot"), "--checks", "interference,drivetrain", "--workers", "1", "--out", str(out)]) == 0
    res = json.loads(capsys.readouterr().out)
    assert res["ok"] and res["counts"] == {"blocker": 1, "warning": 1, "note": 0}
    assert res["report"] == str(out) and res["time_by_check"].endswith(" s")
    full = json.loads(out.read_text(encoding="utf-8"))
    assert {"findings", "unknowns", "checked"} <= set(full)
    assert main(["audit", "score", str(out), str(bench_dir / "ground-truth.json")]) == 0
    s = json.loads(capsys.readouterr().out)
    assert s["found"] == 2 and {m["fault"] for m in s["missed"]} == {"arm_hits_pillar", "clip_floating"}


def test_cli_errors_are_json(tmp_path, capsys):
    assert main(["audit", str(tmp_path / "missing")]) == 1
    assert json.loads(capsys.readouterr().out)["error"]["code"] == "snapshot_not_found"


def test_closest_approach_for_the_fit_stage(bench):
    """A caller pose with the arm 14 deg round: the pillar's corner (120, 40) is 3.78 mm from the
    arm's side face, above the 3 mm floor (no finding) but reported as the closest approach."""
    t = math.radians(14.0)
    want = -120 * math.sin(t) + 40 * math.cos(t) - 6.0
    r = audit.run(bench, checks=["interference"], poses=[{"Swing": 14.0}], workers=1)
    assert r.findings == [f for f in r.findings if f["check"] == "interference" and not f["pose"]]
    assert r.checked["closest_search_mm"] == 5.0
    (c,) = [c for c in r.checked["closest"] if set(c["parts"]) == {"Swing Arm:1", "Stop Pillar:1"}]
    assert c["clearance_mm"] == pytest.approx(want, abs=1e-6)
    assert c["pose"] == {"Swing": 14.0}
    p, q = (np.asarray(x) for x in c["points_mm"])
    assert np.linalg.norm(p - q) == pytest.approx(want, abs=1e-6)
    # the motion sweep reports the same pair at zero: they clash further round
    m = audit.run(bench, checks=["motion"], focus=["Stop Pillar:1"], workers=1)
    (c,) = m.checked["closest"]
    assert c["clearance_mm"] == 0.0 and set(c["parts"]) == {"Swing Arm:1", "Stop Pillar:1"}
