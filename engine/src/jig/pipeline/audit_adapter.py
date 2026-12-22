"""The one place the pipeline calls jig.audit (contract in docs/ARCHITECTURE.md).

The fit stage never reimplements the audit's clash and clearance checks; it calls
``jig.audit.run(overlay, checks=FIT_CHECKS, focus=<new parts>, poses=<saved + named poses>,
floor_mm=<the requirement's minimum>)`` here.

Which audit checks the fit stage runs (FIT_CHECKS): interference (the saved pose), motion (every
joint swept through its range by conservative advancement, only pairs that involve a new part),
clearance (the floor, parts turning on their own axis, belt runs), combined (two joints at once)
and unknowns (joints with no limits, poses not modelled). Modelling, drivetrain, rules and mass
are about the robot, not the new part's fit, and are left to `jig audit`.

What the fit stage reads from the report:
- ``findings``: dicts as in the contract; those whose ``parts`` include a focus part count.
- ``unknowns``: passed through word for word (the audit already keeps those that concern the
  focus: its parts, or a joint that moves them or brings parts near them).
- ``checked["closest"]``: the closest approach of every moving pair that involves a focus part;
  the smallest one is the measured clearance. Empty with ``checked["closest_search_mm"]`` means
  no moving pair came within that distance, so the clearance is at least that much.
- ``checked["run"]["focus_joints"]``: the joints the audit found moving the new parts or bringing
  parts near them (the "nearby joints").
- ``checked["deadline"]``: whether the audit was cut off (``cut_off``), and what it did not measure.
- ``checked["interference"]``: ``contacts`` (parts that touch in the saved pose) and
  ``intended_overlaps`` (press fits, threads) that involve a focus part.
- ``unmeasured``: the unknowns that are work the audit set out to do and did not finish (the kinds in
  UNMEASURED: its deadline, the exact check's per-pair limit or the memory limit, the motion
  budget, a sweep's own limit, a boolean the kernel could not compute). A clearance resting on
  such work is unknown, never a pass (fit.check_clearance).
"""

from __future__ import annotations

import re

FIT_CHECKS = ("interference", "motion", "clearance", "combined", "unknowns")
PREFERRED_MM = 5.0  # the audit looks for closest approaches out to max(floor, this)

# Unknown kinds that mean "this pair, sweep or search was not measured" (docs/modules/audit.md:
# exact check, deadline, motion budget, combined search). Every other unknown is about the CAD
# (a joint with no limits, a belt length that cannot be read) and is passed through as it is.
# tests/pipeline/test_fit_unmeasured.py fails when the audit gains a kind of this sort not listed.
UNMEASURED = frozenset({
    "contact_not_measured", "overlap_not_measured", "pairs_not_measured",  # saved pose: per-pair limit, memory, failed boolean, deadline
    "part_box_not_known",  # an old snapshot, a part whose mesh has a gap: what is near the gap was perhaps never looked at
    "pose_pairs_not_measured",  # named and given poses: deadline
    "sweeps_not_run", "sweep_not_finished", "sweep_boolean_failed", "overlapping_pair_not_swept",  # motion: budget or deadline, own limit, failed boolean
    "clearances_not_measured",  # parts turning on their own axis: deadline
    "combined_searches_not_run", "combined_search_not_finished",  # two joints at once: deadline, budget or limit
    "joint_not_movable_alone",  # a joint in a closed loop: "its sweep was not done"
    "pose_not_modelled", "named_pose_not_modelled",  # positions the CAD cannot take: never measured there
})
# A kind of the same family the audit may add later ("..._not_measured", "..._failed"): taken as
# unmeasured until it is listed above, so that a new kind can never pass by default.
_FAMILY = re.compile(r"_not_(measured|run|finished|compared|done|swept)$|_failed$|_cut_off$")
PART_LIST_CAP = 40  # the audit lists at most this many parts in an unknown


def is_unmeasured(u: dict) -> bool:
    k = str(u.get("kind") or "")
    return k in UNMEASURED or bool(_FAMILY.search(k)) or not_swept(u)


def not_swept(u: dict) -> bool:
    """A slide with an open end: the audit has no range to sweep it over, so it did not. (A turning
    joint with no limits is swept a full turn against the parts in focus, which is how the fit stage asks.)"""
    return u.get("kind") == "joint_no_limits" and bool((u.get("numbers") or {}).get("not_swept"))


def parts_list_complete(u: dict) -> bool:
    """Whether an unmeasured unknown's part list names every part it is about: not empty, not cut
    at the audit's cap, and no count in its numbers saying there are more. Only then does a part
    missing from it prove that part was measured."""
    parts = u.get("parts") or []
    n = (u.get("numbers") or {}).get("parts")
    return 0 < len(parts) < PART_LIST_CAP and (not isinstance(n, (int, float)) or n <= len(parts))


def run_audit(overlay, *, focus: list[str], poses: list[dict], floor_mm: float, pictures_dir=None,
              deadline_s: float | None = None) -> dict:
    """deadline_s: the audit's wall-clock deadline (None: the audit's own default)."""
    from jig import audit

    kw = {} if deadline_s is None else {"deadline_s": deadline_s}
    rep = audit.run(overlay, checks=list(FIT_CHECKS), focus=focus, poses=poses, floor_mm=floor_mm,
                    pictures_dir=pictures_dir, preferred_mm=max(PREFERRED_MM, floor_mm), **kw)
    focus_set = set(focus)
    findings = [dict(f) for f in rep.findings if focus_set & set(f.get("parts", []))]
    checked = dict(rep.checked)
    closest = [c for c in checked.get("closest", []) if focus_set & set(c.get("parts", []))]
    run = checked.get("run", {})
    inter = checked.get("interference") or {}
    unknowns = list(rep.unknowns)
    deadline = dict(checked.get("deadline") or {})
    return {
        "search_mm": checked.get("closest_search_mm"),
        "findings": findings,
        "unknowns": unknowns,
        "unmeasured": [u for u in unknowns if is_unmeasured(u)],
        "cut_off": deadline.get("summary") if deadline.get("cut_off") else None,
        "deadline": deadline,
        "counts": _counts(checked),
        "closest": min(closest, key=lambda c: c["clearance_mm"]) if closest else None,
        "closest_all": sorted(closest, key=lambda c: c["clearance_mm"]),
        "focus_joints": list(run.get("focus_joints", [])),
        "contacts": [c for c in [*inter.get("contacts", []), *inter.get("intended_overlaps", [])] if focus_set & set(c["parts"])],
        "given_poses": len(checked.get("given_poses", [])),
        "time_s": run.get("time_s"),
        "time_by_check_s": run.get("time_by_check_s", {}),
    }


def _counts(checked: dict) -> dict:
    """How much the audit measured, from its checked block (what a reader needs to judge a pass)."""
    out = {}
    inter = checked.get("interference") or {}
    for k in ("pairs_tested", "not_measured", "touching_pairs"):
        if k in inter:
            out[f"saved_pose_{k}"] = inter[k]
    clr = checked.get("clearance") or {}
    for k in ("moving_pairs_swept", "turning_parts_pairs_measured"):
        if k in clr:
            out[k] = clr[k]
    out["given_poses"] = len(checked.get("given_poses", []))
    return out
