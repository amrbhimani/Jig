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
"""

from __future__ import annotations

FIT_CHECKS = ("interference", "motion", "clearance", "combined", "unknowns")
PREFERRED_MM = 5.0  # the audit looks for closest approaches out to max(floor, this)


def run_audit(overlay, *, focus: list[str], poses: list[dict], floor_mm: float, pictures_dir=None) -> dict:
    from jig import audit

    rep = audit.run(overlay, checks=list(FIT_CHECKS), focus=focus, poses=poses, floor_mm=floor_mm,
                    pictures_dir=pictures_dir, preferred_mm=max(PREFERRED_MM, floor_mm))
    focus_set = set(focus)
    findings = [dict(f) for f in rep.findings if focus_set & set(f.get("parts", []))]
    checked = dict(rep.checked)
    closest = [c for c in checked.get("closest", []) if focus_set & set(c.get("parts", []))]
    run = checked.get("run", {})
    return {
        "search_mm": checked.get("closest_search_mm"),
        "findings": findings,
        "unknowns": list(rep.unknowns),
        "closest": min(closest, key=lambda c: c["clearance_mm"]) if closest else None,
        "closest_all": sorted(closest, key=lambda c: c["clearance_mm"]),
        "focus_joints": list(run.get("focus_joints", [])),
        "given_poses": len(checked.get("given_poses", [])),
        "time_s": run.get("time_s"),
        "time_by_check_s": run.get("time_by_check_s", {}),
    }
