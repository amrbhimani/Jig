"""Score an audit report against a test robot's ground truth (jig testrobot make ... ground-truth.json).

A fault is found when a finding (or an unknown, for the notes and unknowns faults) of the matching
check names at least one of its parts or joints, and its numbers agree with the expected ones
within the tolerances below. Every other finding is extra, unless it shares a part with a planted
fault, in which case it is listed as a consequence of that fault (and shown, so it can be read).

The ground-truth file gives exact numbers but no tolerances; these are the scorer's:
measured distances 0.05 mm, sampled joint values 0.5 deg or 0.5 mm, volumes 1 %."""

from __future__ import annotations

import json
from pathlib import Path

CHECK_MAP = {
    "modelling_errors": ("finding", {"modelling", "interference"}),
    "motion_sweeps": ("finding", {"motion"}),
    "clearance_floor": ("finding", {"clearance"}),
    "combined_poses": ("finding", {"combined"}),
    "rules": ("finding", {"rules"}),
    "drivetrain": ("finding", {"drivetrain"}),
    "interference": ("finding", {"interference"}),
    "parts": ("finding", {"parts"}),
    "parts_unknown": ("unknown", {"parts_not_in_library"}),
    "notes": ("unknown", {"note_contradicts_cad"}),
    "unknowns": ("unknown", None),
}

MM, DEG, VOL = 0.05, 0.5, 0.01


def _near(v, want, tol) -> bool:
    return v is not None and abs(v - want) <= tol


def _rel(v, want, tol=VOL) -> bool:
    return v is not None and abs(v - want) <= tol * max(abs(want), 1e-9)


def number_checks(fault: dict, item: dict) -> list[str]:
    """Mismatches between an item's numbers and a fault's expected numbers ([] = all agree)."""
    e, n = fault["expected"], item.get("numbers", {})
    fid = fault["id"]
    bad = []

    def need(ok: bool, what: str):
        if not ok:
            bad.append(what)

    if fid == "shaft_off_bearing":
        need(_near(n.get("axis_offset_mm"), e["axis_offset_mm"], 0.01), "axis_offset_mm")
        total = 2 * e["overlap_volume_per_bearing_mm3"] + e["overlap_volume_hub_mm3"] + e["overlap_volume_pulley_mm3"]
        need(_rel(n.get("overlap_volume_mm3"), total), "overlap_volume_mm3")
        need(_near(n.get("min_clearance_to_mounts_mm"), e["min_clearance_to_side_plates_mm"], MM), "min_clearance_to_mounts_mm")
    elif fid == "hidden_deck_hit":
        need(_near(n.get("clash_from_mm"), e["clash_from_mm"], MM), "clash_from_mm")
        need(_near(n.get("clash_to_mm"), e["clash_to_mm"], MM), "clash_to_mm")
        need(_near(n.get("overlap_depth_mm"), e["overlap_depth_y_mm"], MM), "overlap_depth_mm")
        need(_rel(n.get("max_overlap_volume_mm3"), e["max_overlap_volume_mm3"]), "max_overlap_volume_mm3")
        w = n.get("worst_at_mm")
        need(w is not None and e["full_overlap_from_mm"] - DEG <= w <= e["full_overlap_to_mm"] + DEG, "worst_at_mm")
        need(_near(n.get("saved_pose_clearance_mm"), e["saved_pose_gap_mm"], MM), "saved_pose_clearance_mm")
        need(item.get("hidden_involved") is True, "hidden_involved")
    elif fid == "belt_near_channel":
        need(_near(n.get("clearance_mm"), e["clearance_mm"], MM), "clearance_mm")
        need(e["belt_run"] in item.get("summary", ""), "belt_run")
    elif fid == "whip_through_tiles":
        need(_near(n.get("overlap_depth_mm"), e["max_depth_into_tiles_mm"], MM), "overlap_depth_mm")
        ranges = list(e["joint_ranges_deg"].values())
        need(any(_near(n.get("clash_from_deg"), r[0], DEG) and _near(n.get("clash_to_deg"), r[1], DEG) for r in ranges), "clash range")
        deep = [v for pair in e["deepest_joint_values_deg"].values() for v in pair]
        need(any(_near(n.get("worst_at_deg"), v, DEG) for v in deep), "worst_at_deg")
    elif fid == "motor_count":
        need(n.get("motor_count") == e["motor_count"], "motor_count")
        need(n.get("motors_max") == e["motors_max"], "motors_max")
    elif fid == "starting_size":
        for k in ("size_x_mm", "size_y_mm", "size_z_mm"):
            need(_near(n.get(k), e[k], MM), k)
        need(_near(n.get("over_by_mm"), e["over_by_mm"], MM), "over_by_mm")
        need(item.get("limit", {}).get("size_mm") == e["limit_mm"], "limit")
    elif fid == "stale_note":
        need(_near(n.get("note_value_mm"), e["note_value_mm"], MM), "note_value_mm")
        need(_near(n.get("cad_value_mm"), e["cad_value_mm"], MM), "cad_value_mm")
        need(_near(n.get("difference_mm"), e["difference_mm"], MM), "difference_mm")
    elif fid == "duplicate_body":
        need(_rel(n.get("overlap_volume_mm3"), e["overlap_volume_mm3"]), "overlap_volume_mm3")
    elif fid == "floating_part":
        need(_near(n.get("gap_mm"), e["gap_mm"], MM), "gap_mm")
        need(e["nearest"] in item.get("parts", []), "nearest")
    elif fid == "combined_pose_clash":
        need(_near(n.get("overlap_depth_mm"), e["overlap_depth_y_mm"], MM), "overlap_depth_mm")
        need(_rel(n.get("max_overlap_volume_mm3"), e["max_overlap_volume_mm3"]), "max_overlap_volume_mm3")
        need(_near(n.get("turret_worst_deg"), e["worst_pose"]["Turret"], DEG), "turret_worst_deg")
        lo, hi = e["max_overlap_lift_range_mm"]
        w = n.get("lift_worst_mm")
        need(w is not None and lo - DEG <= w <= hi + DEG, "lift_worst_mm")
        need(_near(n.get("turret_clash_from_deg"), e["clash_turret_range_deg"][0], DEG), "turret_clash_from_deg")
        need(_near(n.get("turret_clash_to_deg"), e["clash_turret_range_deg"][1], DEG), "turret_clash_to_deg")
        need(_near(n.get("lift_clash_from_mm"), e["clash_lift_range_mm"][0], DEG), "lift_clash_from_mm")
        need(_near(n.get("lift_clash_to_mm"), e["clash_lift_range_mm"][1], DEG), "lift_clash_to_mm")
    elif fid in ("joint_no_limits", "pose_not_modelled"):
        need(e["joint"] in item.get("joints", []), "joint")
    elif fid == "default_material":
        pass
    else:
        bad += generic_checks(e, n)
    return bad


def generic_checks(expected: dict, numbers: dict) -> list[str]:
    """For a fault the scorer has no special rule for (a hand-built assembly): every expected number
    must appear under the same key, within the tolerance its unit suffix implies."""
    bad = []
    for k, want in expected.items():
        if isinstance(want, bool) or not isinstance(want, (int, float)):
            continue
        v = numbers.get(k)
        if k.endswith("_mm3"):
            ok = _rel(v, want)
        elif k.endswith("_deg"):
            ok = _near(v, want, DEG)
        elif k.endswith("_mm"):
            ok = _near(v, want, MM)
        else:
            ok = v == want
        if not ok:
            bad.append(k)
    return bad


def _share(fault: dict, item: dict) -> int:
    occ = set(fault.get("occurrences", []))
    joints = set(fault.get("joints", []))
    return len(occ & set(item.get("parts", []))) + 2 * len(joints & set(item.get("joints", []) or list(item.get("pose", {}).keys())))


def score(report, ground_truth) -> dict:
    if not isinstance(report, dict):
        report = report.to_dict() if hasattr(report, "to_dict") else json.loads(Path(report).read_text(encoding="utf-8"))
    if not isinstance(ground_truth, dict):
        ground_truth = json.loads(Path(ground_truth).read_text(encoding="utf-8"))
    findings = report["findings"]
    unknowns = report["unknowns"]
    used_f, used_u = set(), set()
    found, missed = [], []
    for fault in ground_truth["faults"]:
        kind, checks = CHECK_MAP.get(fault["check"], ("finding", None))
        pool = findings if kind == "finding" else unknowns
        best = None
        for i, it in enumerate(pool):
            if kind == "finding" and checks and it["check"] not in checks:
                continue
            if kind == "unknown" and checks and it["kind"] not in checks:
                continue
            s = _share(fault, it)
            if s <= 0:
                continue
            bad = number_checks(fault, it)
            key = (len(bad) == 0, s)
            if best is None or key > best[0]:
                best = (key, i, it, bad)
        if best is None:
            missed.append({"fault": fault["id"], "check": fault["check"], "title": fault["title"]})
            continue
        (used_f if kind == "finding" else used_u).add(best[1])
        found.append({"fault": fault["id"], "item": best[2]["id"], "numbers_agree": not best[3], "mismatches": best[3], "summary": best[2]["summary"]})
    extra, consequences = [], []
    all_occ = {f["id"]: set(f.get("occurrences", [])) for f in ground_truth["faults"]}
    for i, f in enumerate(findings):
        if i in used_f:
            continue
        linked = [fid for fid, occ in all_occ.items() if occ & set(f["parts"])]
        row = {"id": f["id"], "severity": f["severity"], "summary": f["summary"]}
        (consequences if linked else extra).append({**row, "of": linked} if linked else row)
    extra_u, cons_u = [], []
    for i, u in enumerate(unknowns):
        if i in used_u:
            continue
        linked = [fid for fid, occ in all_occ.items() if occ & set(u["parts"])] + [
            f["id"] for f in ground_truth["faults"] if set(f.get("joints", [])) & set(u.get("joints", []))
        ]
        row = {"id": u["id"], "summary": u["summary"]}
        (cons_u if linked else extra_u).append({**row, "of": sorted(set(linked))} if linked else row)
    return {
        "robot": ground_truth.get("robot"),
        "variant": ground_truth.get("variant"),
        "faults": len(ground_truth["faults"]),
        "found": len(found),
        "found_with_numbers": sum(1 for f in found if f["numbers_agree"]),
        "missed": missed,
        "extra_findings": extra,
        "extra_unknowns": extra_u,
        "consequences_of_faults": consequences + cons_u,
        "matches": found,
        "ok": not missed and all(f["numbers_agree"] for f in found) and not extra and not extra_u,
    }
