"""`jig audit --since OLD`: audit a new snapshot by rerunning only what an edit can reach.

The old audit (a report written by `jig audit`, or the old snapshot folder with its report
beside it) records a signature for every occurrence (its part's geometry, materials,
placement, hidden flag, tags, parent), every joint, the team file, the notes, the import issues
and the audit settings. The new snapshot's signatures are compared with those:

- Changed occurrences: added, removed or with a different signature. A changed joint adds the
  parts it moves (before and after) and its two sides. A changed team file (named poses) or a
  change of settings reruns everything.
- What those changes can reach, grown until nothing more is added: the parts touching a changed
  part before or after (a bearing that bridged a shaft and a plate, the support of a part that
  might now float), every occurrence of the same part (findings are grouped by part), and every
  part of an old finding or unknown that involves one of them.
- The pair checks (interference, modelling, motion, clearance, combined, drivetrain) rerun with
  that set as their focus; the whole-robot checks (rules, mass, unknowns) rerun in full (they
  are cheap). Every other old finding and unknown of a pair check is carried over, marked
  `carried_over: true`.

The result is the report a full audit would give (tests/audit/test_incremental.py checks that
on edits of each kind), with one thing more: where a joint has no limits, what it drives a new or
changed part into (or the reverse) is a finding of its own, measured over the whole turn, also past the
free range; `checked.incremental` says what was compared, what was rerun and what
was carried over, and why when the audit had to run in full.
"""

from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path

from jig.audit import DEADLINE_S
from jig.core import JigError

PAIR_CHECKS = ("interference", "modelling", "motion", "clearance", "combined", "drivetrain")
GLOBAL_CHECKS = ("rules", "mass", "parts", "unknowns")
TOUCH_MM = 0.5  # parts this close (by their boxes) count as touching when growing the rerun set
SIGNATURE_VERSION = 2  # 2: a joint with no limits has a free range


def _h(obj) -> str:
    data = obj if isinstance(obj, bytes) else json.dumps(obj, sort_keys=True, default=str).encode()
    return hashlib.sha256(data).hexdigest()[:20]


def _file_hash(path: Path) -> str:
    return _h(path.read_bytes()) if path.is_file() else "missing"


def signatures(snap) -> dict:
    """Per-occurrence, per-joint and whole-snapshot signatures (see the module docstring)."""
    from jig.snapshot import store

    root = Path(snap.root)
    comp_sig = {}
    for cid, c in snap.components.items():
        geo = c.geometry
        brep = _file_hash(root / geo.brep) if geo is not None and geo.brep else None
        comp_sig[cid] = _h({"brep": brep, "fingerprint": c.fingerprint,
                            "bodies": [b.model_dump(mode="json") for b in c.bodies]})
    occ = {}
    for o in snap.structure.occurrences:
        occ[o.id] = _h({"component": o.component, "part": comp_sig.get(o.component),
                        "placement": [round(float(x), 9) for x in o.placement], "hidden": o.hidden,
                        "tags": sorted(o.tags), "parent": o.parent, "grounded": o.grounded})
    joints, moves = {}, {}
    for name, j in snap.joints.items():
        joints[name] = _h(j.model_dump(mode="json", exclude={"moves"}))
        try:
            moves[name] = sorted(snap.moved_by(name)) if j.type != "rigid" else []
        except JigError:
            moves[name] = []
    return {
        "version": SIGNATURE_VERSION,
        "snapshot": str(root.resolve()),
        "occurrences": occ,
        "joints": joints,
        "joint_moves": moves,
        "rigid_groups": _h([g.model_dump(mode="json") for g in snap.motion.rigid_groups]),
        "team": _file_hash(root / store.TEAM),
        "notes": _h([_file_hash(p) for p in sorted((root / store.NOTES_DIR).glob("*"))] + [_file_hash(root / store.NOTES)]),
        "issues": _h([i.model_dump(mode="json") for i in snap.manifest.issues]),
    }


def settings(checks, floor_mm, preferred_mm, rules, exclude_tags) -> dict:
    from jig.audit.checks.rules import load_rules

    return {"checks": sorted(checks), "floor_mm": float(floor_mm), "preferred_mm": float(preferred_mm),
            "rules": _h(load_rules(rules)), "exclude_tags": sorted(exclude_tags)}


def _old(since: str | Path) -> tuple[dict, Path]:
    """The old report and the folder of the snapshot it audited."""
    p = Path(since)
    if p.is_dir():
        for cand in (p.resolve().parent / "audit-report.json", p / "audit-report.json"):
            if cand.is_file():
                p = cand
                break
        else:
            raise JigError("no_old_report", f"no audit-report.json beside the old snapshot {str(since)!r}", path=str(since),
                           fix=f"run `jig audit {since}` once, or give the old report with --since REPORT")
    if not p.is_file():
        raise JigError("file_not_found", f"no old snapshot or report at {str(since)!r}", path=str(since),
                       fix="give the old snapshot folder (with its audit-report.json beside it) or the old audit-report.json")
    try:
        rep = json.loads(p.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        raise JigError("bad_report", f"{p} is not an audit report", path=str(p), fix="give a report written by `jig audit`") from None
    return rep, p


def _whole_robot(f: dict) -> bool:
    """A finding about the whole robot that a focused rerun recomputes in full (parts left at the
    default material: its numbers are shares of the robot's mass)."""
    nums = f.get("numbers") or {}
    return f["check"] == "modelling" and ("bodies_at_default" in nums or "components_at_default" in nums)


def _met_past_free_range(info: dict) -> set[str]:
    """Every part the report names as what a joint with no limits hits, first or past its free range."""
    out = {p for h in info.get("first_hits", []) for p in h["parts"]}
    for kind in ("clash", "may_clash"):
        for a, others in info.get("beyond_free_range", {}).get(kind, {}).items():
            out |= {a, *others}
    return out


def _moved_dofs(f: dict) -> set[str]:
    """The joints (or joint.dof) of a finding's pose, by the names the motion check gives them."""
    return {x for j, v in (f.get("pose") or {}).items() for x in ([f"{j}.{k}" for k in v] if isinstance(v, dict) else [j])}


def _key(d: dict) -> str:
    return json.dumps([d.get("check"), d.get("kind"), d.get("severity"), sorted(d.get("parts") or []),
                       sorted(d.get("joints") or []), d.get("summary")], sort_keys=True)


def audit_since(snap, since, *, checks=None, floor_mm=3.0, preferred_mm=5.0, rules=None, workers=None,
                exclude_tags=("reference", "removed"), pictures_dir=None, exact_cap_s=20.0, motion_budget_s="auto",
                deadline_s=DEADLINE_S):
    """Audit `snap` (loaded) incrementally from an earlier audit. Returns the merged Report."""
    from jig.audit import CHECKS, run
    from jig.audit.report import Report, number_unknowns, rank
    from jig.snapshot.loader import load

    t0 = time.perf_counter()
    wanted = list(CHECKS) if checks is None else [c.strip() for c in checks]
    opts = {"floor_mm": floor_mm, "preferred_mm": preferred_mm, "rules": rules, "workers": workers, "exclude_tags": exclude_tags,
            "exact_cap_s": exact_cap_s, "motion_budget_s": motion_budget_s}

    def left() -> float | None:  # the deadline is for the whole call, whatever it runs
        return None if deadline_s is None or deadline_s <= 0 else max(1e-3, deadline_s - (time.perf_counter() - t0))
    new_sig = signatures(snap)
    new_set = settings(wanted, floor_mm, preferred_mm, rules, exclude_tags)
    old_rep, old_path = _old(since)
    old_checked = old_rep.get("checked") or {}
    old_sig = old_checked.get("signatures")
    why_full = None
    old_snap = None
    if not old_sig or old_sig.get("version") != SIGNATURE_VERSION:
        why_full = "the old report has no signatures, or older ones (an earlier Jig wrote it); audit it once more to start"
    elif old_checked.get("settings") != new_set:
        why_full = "the audit settings differ from the old audit's (checks, floor, preferred clearance, rules or excluded tags)"
    elif old_sig["team"] != new_sig["team"] or old_sig["rigid_groups"] != new_sig["rigid_groups"]:
        why_full = "the team file (named poses) or the rigid groups changed, which can move any part"
    elif (old_checked.get("deadline") or {}).get("cut_off"):
        why_full = "the old audit was cut off by its deadline, so what it did not measure cannot be carried over"
    elif old_checked.get("run", {}).get("focus"):
        why_full = "the old audit was focused on some parts; a full audit is needed to carry results over"
    else:
        old_dir = Path(old_sig["snapshot"])
        try:
            old_snap = load(old_dir) if old_dir.resolve() != Path(snap.root).resolve() else snap
        except JigError as e:
            why_full = f"the old snapshot {str(old_dir)!r} cannot be loaded ({e.code}), so what touched the changed parts is not known"
    if why_full:
        rep = run(snap, checks=wanted, pictures_dir=pictures_dir, deadline_s=left(), **opts)
        rep.checked["signatures"], rep.checked["settings"] = new_sig, new_set
        rep.checked["incremental"] = {"since": str(old_path), "full": True, "reason": why_full,
                                      "time_s": time.perf_counter() - t0}
        return rep

    # 1. what changed
    o_old, o_new = old_sig["occurrences"], new_sig["occurrences"]
    added = sorted(set(o_new) - set(o_old))
    removed = sorted(set(o_old) - set(o_new))
    changed = sorted(o for o in set(o_new) & set(o_old) if o_new[o] != o_old[o])
    j_old, j_new = old_sig["joints"], new_sig["joints"]
    joints_changed = sorted(n for n in set(j_old) | set(j_new) if j_old.get(n) != j_new.get(n)
                            or old_sig["joint_moves"].get(n) != new_sig["joint_moves"].get(n))  # also when another part's ground decides it
    seed = set(added) | set(removed) | set(changed)
    for n in joints_changed:
        seed |= set(old_sig["joint_moves"].get(n, [])) | set(new_sig["joint_moves"].get(n, []))
        for s in (old_snap, snap):
            j = s.joints.get(n)
            if j is not None:
                seed |= {j.occurrence_one, j.occurrence_two}

    # 2. what the changes can reach, grown to a fixed point
    old_pair_f = [f for f in old_rep.get("findings", []) if f["check"] in PAIR_CHECKS]
    old_pair_u = [u for u in old_rep.get("unknowns", []) if u["check"] in PAIR_CHECKS]
    affected = set(seed)
    touched_by: set[str] = set()
    for s in (old_snap, snap):
        for o in seed:
            if o in s.occurrences and s.components[s.occurrences[o].component].geometry is not None:
                touched_by |= set(s.near_occurrence(o, TOUCH_MM))
    affected |= touched_by
    by_comp: dict[str, set[str]] = {}
    for s in (old_snap, snap):
        for o in s.structure.occurrences:
            by_comp.setdefault(o.component, set()).add(o.id)
    while True:
        grow = set()
        for s in (old_snap, snap):
            for o in affected:
                if o in s.occurrences:
                    grow |= by_comp[s.occurrences[o].component]
        for d in old_pair_f + old_pair_u:
            if set(d.get("parts") or []) & affected or set(d.get("joints") or []) & set(joints_changed):
                grow |= set(d.get("parts") or [])
        if grow <= affected:
            break
        affected |= grow
    focus = sorted(a for a in affected if a in snap.occurrences)
    # a joint with no limits: its free range hangs on all its parts, so one that a change can reach is
    # searched again as a whole (motion.plan finds those the focus is near; here, those it was near)
    old_joints = (old_checked.get("motion") or {}).get("joints") or {}
    redo = sorted(label for label, info in old_joints.items() if _met_past_free_range(info) & affected)

    # 3. rerun
    pair_checks = [c for c in wanted if c in PAIR_CHECKS]
    global_checks = [c for c in wanted if c in GLOBAL_CHECKS]
    reports = []
    if global_checks:
        reports.append(run(snap, checks=global_checks, pictures_dir=pictures_dir, deadline_s=left(), **opts))
    if pair_checks and focus:
        reports.append(run(snap, checks=pair_checks, focus=focus, pictures_dir=pictures_dir, deadline_s=left(),
                           changed=[o for o in added + changed if o in snap.occurrences], redo_joints=redo, rerun=True, **opts))
    whole = {label for r in reports for label, info in (r.checked.get("motion") or {}).get("joints", {}).items() if "free_range" in info}

    # 4. merge: the new results, then what the old audit found that no change can reach
    old_sizes = old_checked.get("finding_sizes", {})
    # new results are kept as they are (two findings can share parts and wording: two loose
    # parts of the same kind); a carried item is dropped only when the rerun gave the same one
    from collections import Counter

    findings = []
    for r in reports:
        sizes = r.checked.get("finding_sizes", {})
        findings += [{**f, "_size": sizes.get(f["id"], 0.0)} for f in r.findings]
    fresh = Counter(_key(f) for f in findings)
    carried_f = 0
    for f in old_pair_f:
        if set(f["parts"]) & affected or not set(f["parts"]) <= set(snap.occurrences):
            continue
        if "modelling" in pair_checks and focus and _whole_robot(f):
            continue  # the rerun gave the whole robot's version
        if f["check"] in ("motion", "clearance") and _moved_dofs(f) & whole:
            continue  # nor what the rerun measured for a joint as a whole
        if fresh[_key(f)] > 0:
            fresh[_key(f)] -= 1
            continue
        findings.append({**f, "carried_over": True, "_size": old_sizes.get(f["id"], 0.0)})
        carried_f += 1
    unknowns = [dict(u) for r in reports for u in r.unknowns]
    fresh_u = Counter(_key(u) for u in unknowns)
    carried_u = 0
    for u in old_pair_u:
        if set(u.get("parts") or []) & affected or set(u.get("joints") or []) & set(joints_changed):
            continue
        if not set(u.get("parts") or []) <= set(snap.occurrences):
            continue
        if u["check"] == "motion" and set(u.get("joints") or []) & {v for x in whole for v in (x, x.rsplit(".", 1)[0])}:
            continue
        if fresh_u[_key(u)] > 0:
            fresh_u[_key(u)] -= 1
            continue
        unknowns.append({**u, "carried_over": True})
        carried_u += 1
    rank(findings)
    sizes = {f["id"]: f.pop("_size") for f in findings}
    number_unknowns(unknowns)

    rep = Report(findings=findings, unknowns=unknowns)
    checked = {k: v for k, v in old_checked.items() if k not in ("incremental", "pictures", "deadline")}
    for r in reports:
        for k, v in r.checked.items():
            if k not in ("run", "closest", "closest_search_mm", "finding_sizes"):
                checked[k] = v
    if "motion" in checked and checked["motion"] is not old_checked.get("motion"):
        for label, info in checked["motion"]["joints"].items():  # a free range nothing that changed can reach is as it was
            if "free_range" not in info and "free_range" in old_joints.get(label, {}):
                checked["motion"]["joints"][label] = {**old_joints[label], "carried_over": True}
    # overlaps under the touch floor: what the rerun found, and the old ones no change can reach
    touches = [t for t in (old_checked.get("interference") or {}).get("overlaps_counted_as_touches", [])
               if not set(t["parts"]) & affected and set(t["parts"]) <= set(snap.occurrences)]
    new = [t for r in reports for t in (r.checked.get("interference") or {}).get("overlaps_counted_as_touches", [])]
    if touches or new:
        checked["interference"] = {**checked.get("interference", {}), "overlaps_counted_as_touches": sorted(touches + new, key=lambda t: t["parts"])}
    closest = [c for c in old_checked.get("closest", []) if not set(c.get("parts") or []) & affected
               and set(c.get("parts") or []) <= set(snap.occurrences)]
    for r in reports:
        closest += r.checked.get("closest", [])
    if closest or "closest" in old_checked:
        best: dict[tuple, dict] = {}
        for c in closest:
            k = tuple(sorted(c.get("parts") or []))
            if k not in best or c["clearance_mm"] < best[k]["clearance_mm"]:
                best[k] = c
        checked["closest"] = sorted(best.values(), key=lambda c: (c["clearance_mm"], c["parts"]))
        checked["closest_search_mm"] = max(floor_mm, preferred_mm)
    from jig.audit import _deadline, _task_error_summary

    cut: dict[str, int] = {}
    for r in reports:
        for k, n in r.checked["deadline"]["not_measured"].items():
            cut[k] = cut.get(k, 0) + n
    checked["deadline"] = _deadline(None if deadline_s is None or deadline_s <= 0 else float(deadline_s), cut)
    failed = [e for r in reports for e in (r.checked.get("task_errors") or {}).get("errors", [])]
    checked.pop("task_errors", None)
    if failed:
        checked["task_errors"] = _task_error_summary(failed)
    runs = [r.checked["run"] for r in reports]
    checked["run"] = {**(runs[-1] if runs else {}), "checks": [c for c in CHECKS if c in wanted], "focus": None,
                      "time_s": time.perf_counter() - t0}
    checked["signatures"], checked["settings"], checked["finding_sizes"] = new_sig, new_set, sizes
    checked["incremental"] = {
        "since": str(old_path), "full": False,
        "added": added, "removed": removed, "changed": changed, "joints_changed": joints_changed,
        "touching_changed": len(touched_by - seed), "rerun_focus": len(focus),
        "rerun_checks": {"in_full": global_checks, "on_the_changed_parts": pair_checks if focus else []},
        "carried_over": {"findings": carried_f, "unknowns": carried_u},
        "time_s": time.perf_counter() - t0,
        "time_by_run_s": [r["time_s"] for r in runs],
    }
    rep.checked = checked
    return rep


__all__ = ["GLOBAL_CHECKS", "PAIR_CHECKS", "audit_since", "settings", "signatures"]
