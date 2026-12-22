"""Unknowns: what the CAD cannot show. Joints with no limits, poses not modelled (a joint locked to
one value, a slide with an open end), suppressed joints and closed loops, parts marked as
differing from the real robot, problems the import recorded, and team notes that disagree with
the CAD (the note, the CAD value and the difference)."""

from __future__ import annotations

import re

from jig.audit.context import Ctx
from jig.audit.report import unknown

DIFFERS_TAGS = ("differs", "not_as_built", "not-as-built", "differs_from_robot")

# Import issues that are facts about the CAD, read in full (worded "From the import"), and ones the
# import or prepare already dealt with (not unknowns at all). Any other code is a read failure.
IMPORT_NOTES = {"linked_out_of_date", "occurrence_name_repeated", "joint_name_repeated", "joint_no_limits", "joint_locked",
                "joint_moves_nothing", "closed_loop", "occurrence_suppressed", "rigid_group_suppressed"}
IMPORT_RESOLVED = {"child_geometry_removed"}
JOINT_CHECK_COVERS = {"joint_no_limits", "closed_loop"}  # reported above, per joint, already


PARTS_CAP = 20  # parts an unknown about a joint lists


def _left_out(*parts) -> dict:
    """{"parts": how many there are} when the list is cut, so that a part missing from it is not read as
    one the unknown does not concern."""
    n = len(set().union(*parts))
    return {"parts": n} if n > PARTS_CAP else {}


def run(ctx: Ctx, report, enabled: set[str]) -> None:
    checked = {"joints": [], "notes": []}
    for j in ctx.snap.motion.joints:
        if j.type == "rigid":
            continue
        parts = [o for o in (j.occurrence_one, j.occurrence_two)]
        moving = ctx.moved_by(j.name) if not j.suppressed else []
        if j.suppressed:
            report.unknowns.append(unknown("unknowns", "joint_suppressed", f"The {j.name} joint is suppressed: how those parts move is not in the CAD.", parts=parts, joints=[j.name], reason="suppressed joint"))
            continue
        err = ctx.moved_error(j.name)
        if err:
            two = ctx.between_grounds(j.name)
            why = (f"is on a way between {ctx.name(two[0])} and {ctx.name(two[1])}, which are both grounded in the CAD, and cannot be moved on its own: its sweep was "
                   "not done. If only one of them is really fixed, unground the other in Fusion and import again" if two else
                   "is in a closed loop and cannot be moved on its own: its sweep was not done")
            report.unknowns.append(unknown("unknowns", "joint_not_movable_alone", f"The {j.name} joint {why}.", parts=sorted({*parts, *two}), joints=[j.name], reason=err))
        for d in j.dofs:
            lo = d.min_deg if d.kind == "rotate" else d.min_mm
            hi = d.max_deg if d.kind == "rotate" else d.max_mm
            unit = "deg" if d.kind == "rotate" else "mm"
            row = {"joint": j.name, "dof": d.name, "limits": d.limits, "min": lo, "max": hi}
            checked["joints"].append(row)
            label = j.name if len(j.dofs) == 1 else f"{j.name} {d.name}"
            if d.limits != "both":
                if d.kind == "rotate":
                    free = d.limits == "none" and (ctx.focus is None or ctx.changed is not None)
                    how = "it is checked only as far as it turns freely" if free else "the sweeps cover a full turn"
                else:
                    how = "the slide was not swept"
                report.unknowns.append(
                    unknown(
                        "unknowns",
                        "joint_no_limits",
                        f"The {label} joint has {'no limits' if d.limits == 'none' else 'a limit at one end only'}: its real range is unknown, so {how}.",
                        parts=sorted(set(moving) | set(parts))[:PARTS_CAP],
                        joints=[j.name],
                        numbers={**{k: v for k, v in ((f"min_{unit}", lo), (f"max_{unit}", hi)) if v is not None},
                                 **({} if d.kind == "rotate" else {"not_swept": 1}), **_left_out(moving, parts)},
                        reason=f"limits: {d.limits}",
                    )
                )
            elif hi - lo <= 1e-9:
                report.unknowns.append(
                    unknown(
                        "unknowns",
                        "pose_not_modelled",
                        f"The {label} joint can only sit at {lo:g} {unit} in the CAD: its other positions (for example where it is deployed) are not modelled, "
                        "so clearances, clashes and the expansion envelope there are unknown.",
                        parts=sorted(set(moving) | set(parts))[:PARTS_CAP],
                        joints=[j.name],
                        numbers={f"min_{unit}": lo, f"max_{unit}": hi, **_left_out(moving, parts)},
                        reason="minimum and maximum are equal",
                    )
                )
    marked = dict(getattr(ctx.snap, "differs", {}) or {})  # team.json (format 1.1): with the team's reason
    for o in ctx.robot_ids:
        tags = set(ctx.occ[o].tags) & set(DIFFERS_TAGS)  # older snapshots: tags only
        d = marked.get(o)
        if d is not None:
            who = f" ({d.noted_by}{', ' + d.noted_at if d.noted_at else ''})" if d.noted_by else ""
            report.unknowns.append(unknown("unknowns", "differs_from_robot",
                                           f"{ctx.label(o)} is not as built on the real robot{who}: \"{d.reason}\". Findings about it may not hold.",
                                           parts=[o], names=[ctx.name(o)], reason=d.reason))
        elif tags:
            report.unknowns.append(unknown("unknowns", "differs_from_robot", f"{ctx.label(o)} is marked as different from the real robot: findings about it may not hold.", parts=[o], names=[ctx.name(o)], reason="tag " + ",".join(sorted(tags))))
    for occ in sorted(set(marked) - set(ctx.occ)):
        report.unknowns.append(unknown("unknowns", "differs_unknown_occurrence",
                                       f"team.json marks {occ!r} as different from the real robot, but the snapshot has no such part (renamed or removed since).",
                                       reason="occurrence not in the snapshot"))
    for p in ctx.named_poses()[1]:
        joints = [p["joint"]] if p.get("joint") else []
        moving = sorted({m for j in joints for m in ctx.moved_by(j)}) if joints else []
        report.unknowns.append(unknown(
            "unknowns", "named_pose_not_modelled",
            f"The team's {p['kind']} pose {p['name']!r} cannot be set in the CAD ({p['message']}): clashes, clearances and sizes in that pose are unknown.",
            parts=moving[:PARTS_CAP], joints=joints,
            numbers={**{k: v for k, v in p.items() if k.startswith(("value_", "min_", "max_")) and v is not None}, **_left_out(moving)},
            reason=p["error"]))
    checked["named_poses"] = {"checked": [p["name"] for p in ctx.named_poses()[0]], "not_modelled": [p["name"] for p in ctx.named_poses()[1]]}
    for iss in ctx.snap.manifest.issues:
        if iss.code in IMPORT_RESOLVED or (iss.code in JOINT_CHECK_COVERS and iss.joint):
            continue
        parts = [p for p in (iss.occurrence,) if p]
        lead = "From the import" if iss.code in IMPORT_NOTES else "The import could not read everything"
        report.unknowns.append(unknown("unknowns", "import_issue", f"{lead}: {iss.message}", parts=parts, joints=[iss.joint] if iss.joint else [], reason=iss.code))
    _notes(ctx, report, checked)
    report.checked["unknowns"] = checked


# ---------------------------------------------------------------- team notes


def _claim_tolerance(value: float) -> float:
    return max(1.0, 0.02 * abs(value))


def measure_claim(ctx: Ctx, c) -> tuple[float | None, str, str]:
    """(CAD value, unit, how it was measured) or (None, unit, why not)."""
    from jig.audit import geom

    q = (c.quantity or "").lower()
    refs = [r for r in c.refers_to if r in ctx.geom_set]
    if c.count is not None:
        for kind in ("motor", "servo"):
            if kind in q or kind in c.text.lower():
                n = sum(1 for o in ctx.robot_ids if ctx.kind.get(o) == kind)
                return float(n), "count", f"{kind}s counted in the CAD"
        return None, "count", "the claim counts something the audit cannot count"
    if c.value_g is not None:
        from jig.audit.checks.mass import part_mass

        occs = refs or ctx.robot_ids
        return sum(part_mass(ctx.comp_of[o])[0] for o in occs), "g", "sum of recorded masses"
    if c.value_mm is not None:
        if len(refs) == 2 and re.search(r"width|distance|gap|spacing|between|apart|clearance", q + " " + (c.how_to_measure or "").lower()):
            d = geom.distance(ctx.shape(refs[0]), ctx.shape(refs[1]))
            return d.distance_mm, "mm", "shortest distance between the two parts"
        if len(refs) == 1:
            lo, hi = geom.bbox(ctx.shape(refs[0]))
            ext = sorted((hi - lo).tolist())
            if "height" in q:
                return float(hi[2] - lo[2]), "mm", "height of the part's box"
            if "length" in q or "long" in q:
                return ext[2], "mm", "longest side of the part's box"
            if "width" in q or "wide" in q:
                return ext[1], "mm", "middle side of the part's box"
            if "diameter" in q:
                rs = [r for r in ctx.rounds(refs[0]) if r.convex]
                if rs:
                    return 2 * max(r.radius_mm for r in rs), "mm", "largest round face"
        return None, "mm", "the claim does not say which parts or how to measure in a way the audit can follow"
    if c.value_deg is not None:
        return None, "deg", "angles in notes are not checked yet"
    return None, "", "no number in the claim"


def _notes(ctx: Ctx, report, checked: dict) -> None:
    for n in ctx.snap.notes.notes:
        for c in n.claims:
            value = c.value_mm if c.value_mm is not None else c.value_g if c.value_g is not None else c.count if c.count is not None else c.value_deg
            cad, unit, how = measure_claim(ctx, c)
            row = {"note": n.id, "claim": c.id, "text": c.text, "note_value": value, "cad_value": cad, "unit": unit, "how": how}
            checked["notes"].append(row)
            refs = [r for r in c.refers_to if r in ctx.occ]
            if cad is None:
                report.unknowns.append(unknown("unknowns", "note_not_checked", f"Note {n.title!r}: \"{c.text}\" could not be checked against the CAD ({how}).", parts=refs, names=[ctx.name(r) for r in refs], reason=how))
                continue
            tol = 0.5 if unit == "count" else _claim_tolerance(value)
            row["tolerance"] = tol
            if abs(cad - value) <= tol:
                row["agrees"] = True
                continue
            row["agrees"] = False
            u = "" if unit == "count" else unit
            key = {"mm": "_mm", "g": "_g", "count": "", "deg": "_deg"}[unit]
            report.unknowns.append(
                unknown(
                    "unknowns",
                    "note_contradicts_cad",
                    f"Note {n.title!r} ({n.written_at or 'undated'}) says \"{c.text}\"; the CAD has {cad:.1f}{(' ' + u) if u else ''} "
                    f"({how}), {abs(cad - value):.1f}{(' ' + u) if u else ''} different. Which one is the real robot?",
                    parts=refs,
                    names=[ctx.name(r) for r in refs],
                    numbers={f"note_value{key}": float(value), f"cad_value{key}": float(cad), f"difference{key}": float(abs(cad - value))},
                    reason="team note and CAD disagree; the audit cannot tell which matches the robot",
                )
            )

