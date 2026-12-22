"""Robot audit (spec 6.2): clashes, motion, clearances, modelling errors, drivetrain, rules, mass,
bought parts against their published sizes, and what the CAD cannot show. The interface is the audit-pipeline contract in
docs/ARCHITECTURE.md.

Public API:
- run(snap, checks=None, focus=None, poses=None, floor_mm=3.0, pictures_dir=None, **options) ->
  Report with .findings (ranked dicts), .unknowns (dicts) and .checked (what was examined).
- CHECKS: the check names, in the order they are listed.
- RUN_ORDER: the order they run in: what is quick and matters most first, the long searches last,
  so an audit cut off by its deadline still carries it.
- score(report, ground_truth) -> found / missed / extra against a test robot's ground truth.
- load_rules(rules=None): the league rules as data (default: FTC 2026-2027).
- incremental.audit_since(snap, since, ...): rerun only what changed since an earlier audit
  (`jig audit DIR --since OLD`).
"""

from __future__ import annotations

import tempfile
import time

CHECKS = ("interference", "modelling", "motion", "clearance", "combined", "drivetrain", "rules", "mass", "parts", "unknowns")
RUN_ORDER = ("rules", "mass", "parts", "interference", "drivetrain", "modelling", "motion", "clearance", "combined", "unknowns")
DEADLINE_S = 3300.0  # default wall-clock deadline: 55 minutes, so that the whole audit ends within the hour
# Each stage's share of the deadline. A stage must stop when the shares up to it are used; time a
# stage leaves is there for the ones after it. The saved pose's pairs are measured by the first
# check that needs them.
SHARES = {"rules": 1.0, "mass": 0.5, "parts": 1.0, "interference": 4.0, "drivetrain": 1.0, "modelling": 4.0, "motion": 29.0, "clearance": 2.0,
          "combined": 5.0, "unknowns": 0.5, "poses": 2.0, "pictures": 5.0}
PAIRS_SHARE = 46.0
ONE_PROCESS_BUDGET_S = 600.0  # CPU of the motion sweeps where they cannot be stopped one by one (the spec's 10 minutes)
PAIR_CHECKS = ("interference", "drivetrain", "modelling", "motion", "clearance", "combined")


def run(
    snap,
    checks=None,
    focus=None,
    poses=None,
    floor_mm: float = 3.0,
    pictures_dir=None,
    *,
    preferred_mm: float = 5.0,
    rules=None,
    workers: int | None = None,
    exclude_tags=("reference", "removed"),
    exact_cap_s: float | None = 20.0,
    motion_budget_s: float | str | None = "auto",
    deadline_s: float | None = DEADLINE_S,
    changed=None,
    redo_joints=(),
    rerun: bool = False,
):
    """Audit a loaded snapshot (or an overlay). See the module docstring and docs/modules/audit.md.

    poses: extra pose dicts to check for static interference and clearance, on top of the audit's
    own sampling (each is checked like the saved pose).
    workers: processes for the exact-geometry work (default: from the machine; 1 = this process).
    exact_cap_s: longest exact check of one part pair in the saved pose; a pair that runs past it
    is reported as an unknown (needs workers > 1; None: no limit).
    motion_budget_s: CPU the motion sweeps may use, per worker (the combined searches the same
    again); sweeps not started when it is spent are unknowns (None or 0: no limit). "auto": none where workers
    can be used, as each sweep has a limit of its own there; 600 s per worker asked for where everything runs in one
    process all the same (workers=1, or an overlay as in the fit check) and nothing ends a sweep. A number holds always.
    rerun: the focus is what --since runs again, not parts asked about: the touch floor holds for them too.
    deadline_s: wall-clock time for the whole audit (None: no limit). Each stage has a share of it;
    what a stage has not measured by then is a counted unknown ("not measured: deadline"), never a
    pass, and checked["deadline"] says the audit was cut off. The report is always complete in form.
    changed, redo_joints: for an audit since an earlier one, with a focus on all it must do again: the
    new and changed parts among them (always swept exactly over a joint's whole turn), and joints with
    no limits whose free range is to be searched again whatever the focus is."""
    import importlib

    from jig.audit import parallel
    from jig.audit.context import Ctx, Options
    from jig.audit.report import Report, number_unknowns, rank
    from jig.core import JigError

    t0 = time.perf_counter()
    if isinstance(snap, (str, bytes)) or hasattr(snap, "__fspath__"):
        from jig.snapshot.loader import load

        snap = load(snap)
    wanted = list(CHECKS) if checks is None else [c.strip() for c in checks]
    bad = sorted(set(wanted) - set(CHECKS))
    if bad:
        raise JigError("unknown_check", f"unknown check names: {bad}", known=list(CHECKS), fix="use names from known, comma-separated")
    if floor_mm <= 0 or preferred_mm < floor_mm:
        raise JigError("bad_option", "floor_mm must be positive and preferred_mm at least floor_mm", floor_mm=floor_mm, preferred_mm=preferred_mm,
                       fix="give a floor above 0 and a preferred clearance at least as large (defaults 3 and 5 mm)")
    if focus:
        missing = sorted(set(focus) - set(snap.occurrences))
        if missing:
            raise JigError("unknown_occurrence", f"focus names unknown occurrences: {missing}", occurrences=missing,
                           fix="use occurrence ids from the snapshot (`jig snapshot measure <snapshot-dir> find <name>` gives the ids of the parts named so; `jig snapshot tree` shows what each joint moves); ids look like 'Parent:1+Child:1'")
        focus = subtree(snap, focus)
    opt = Options(
        floor_mm=floor_mm,
        preferred_mm=preferred_mm,
        exclude_tags=tuple(exclude_tags),
        workers=parallel.default_workers() if workers is None else max(1, int(workers)),
        rules=rules if isinstance(rules, dict) or rules is None else str(rules),
        exact_cap_s=None if exact_cap_s is None or exact_cap_s <= 0 else float(exact_cap_s),
        motion_budget_s=None if motion_budget_s in (None, "auto") or motion_budget_s <= 0 else float(motion_budget_s),
    )
    from jig.audit import contact

    contact.clear_caches()  # they are keyed by component id: an overlay may have changed a part since
    ctx = Ctx(snap, opt, focus)
    if motion_budget_s == "auto" and not parallel.can_fork(ctx):
        opt.motion_budget_s = ONE_PROCESS_BUDGET_S
    ctx.changed = set(changed) if changed is not None and focus else None
    ctx.whole = set(redo_joints)
    scratch = tempfile.TemporaryDirectory(prefix="jig-audit-", ignore_cleanup_errors=True) if parallel.can_fork(ctx) else None
    opt.scratch_dir = scratch.name if scratch is not None else None
    if rerun:
        ctx.protect = set()
    report = Report()
    enabled = set(wanted)
    times = {}
    limit = None if deadline_s is None or deadline_s <= 0 else float(deadline_s)
    ends = _stage_ends([c for c in RUN_ORDER if c in enabled] + ["poses"] + (["pictures"] if pictures_dir is not None else []))

    def begin(stage: str) -> float:
        ctx.stop_at = None if limit is None else t0 + limit * ends[stage]
        return time.perf_counter()

    paired = False
    try:
        for name in RUN_ORDER:
            if name not in enabled:
                continue
            t = begin(name)
            if name in PAIR_CHECKS and not paired:  # the pairs' own share ends first, so that this check keeps its own
                paired = True
                begin("pairs")
                ctx.pairs()
                begin(name)
            mod = importlib.import_module(f"jig.audit.checks.{name}")
            mod.run(ctx, report, enabled)
            if name == "motion":
                _clashing_pairs_not_swept(ctx, report)
            times[name] = time.perf_counter() - t
        # the caller's poses, then the snapshot's named poses (starting, deployed) the CAD can reach
        all_poses = [dict(p) for p in (poses or [])]
        if enabled & {"interference", "motion", "clearance"}:
            for p in ctx.named_poses()[0]:
                if p["values"] and p["values"] not in all_poses:
                    all_poses.append(dict(p["values"]))
        if all_poses:
            from jig.audit.checks import poses as extra

            before = len(report.findings)

            t = begin("poses")
            extra.run(ctx, report, enabled, all_poses)
            _touches_in_poses(ctx, report, before)
            times["poses"] = time.perf_counter() - t
        _mark_approximate(ctx, report.findings)
        rank(report.findings)
        number_unknowns(report.unknowns)
        if focus:
            # what concerns the focus: its parts, or a joint that moves them or brings parts near them
            report.unknowns = [u for u in report.unknowns
                               if not u["parts"] or set(u["parts"]) & set(focus) or set(u.get("joints") or []) & ctx.focus_joints]
        if pictures_dir is not None:
            from jig.audit import pictures

            t = begin("pictures")
            report.checked["pictures"] = pictures.write_all(ctx, report.findings, pictures_dir)
            times["pictures"] = time.perf_counter() - t
    finally:
        parallel.shutdown()
        contact.clear_caches()
        if scratch is not None:
            opt.scratch_dir = None
            scratch.cleanup()
    # closest approach of parts that move relative to each other (motion sweeps and given poses);
    # pairs further apart than closest_search_mm everywhere were not measured
    if "motion" in enabled or poses:
        report.checked["closest"] = sorted(ctx.closest.values(), key=lambda c: (c["clearance_mm"], c["parts"]))
        report.checked["closest_search_mm"] = max(opt.floor_mm, opt.preferred_mm)
    # ranking sizes, kept so an incremental audit (`--since`) can rank merged findings the same way
    report.checked["finding_sizes"] = {f["id"]: f.get("_size", 0.0) for f in report.findings}
    for f in report.findings:
        f.pop("_size", None)
        f.pop("_draw", None)
    report.checked["deadline"] = _deadline(limit, ctx.cut)
    if ctx.task_errors:
        report.checked["task_errors"] = task_errors(ctx.task_errors)
    if ctx.field_ids:  # one line: what the robot's size, mass and rules leave out
        tops = sorted({snap.occurrences[o].name for o in ctx.field_ids})
        report.checked["field"] = (f"{len(ctx.field_ids)} field part(s) left out of the robot's size, mass and rule checks "
                                   f"(their top is the floor): {', '.join(tops[:6])}{' ...' if len(tops) > 6 else ''}")
    report.checked["run"] = {
        "checks": [c for c in CHECKS if c in enabled],
        "occurrences": len(snap.structure.occurrences),
        "parts_with_geometry": len(ctx.geom_ids),
        "robot_parts": len(ctx.robot_ids),
        "field_parts": len(ctx.field_ids),
        "excluded_tags": list(exclude_tags),
        "focus": sorted(focus) if focus else None,
        "focus_joints": sorted(ctx.focus_joints) if focus else None,
        "workers": opt.workers,
        "time_s": time.perf_counter() - t0,
        "time_by_check_s": times,
        "exact_shapes_loaded": len(ctx._local),
        "worker_processes": {k: ctx.worker_events.get(k, 0) for k in parallel.EVENTS},
        "memory": dict(parallel.MEMORY_COUNT),
    }
    from jig.audit import groups

    report.lines = groups.read(snap, report, protect=ctx.protect)
    return report


def _touches_in_poses(ctx, report, start: int) -> None:
    """The named poses measure a pair under the touch floor as it is drawn. Where such a pose finds nothing deeper
    than the floor either, it stays a touch."""
    from jig.audit.checks.interference import SKIN_MM, protected

    keep = report.findings[:start]
    for f in report.findings[start:]:
        a, b = f["parts"] if len(f["parts"]) == 2 else (None, None)
        p = ctx.pairs().get((a, b)) or ctx.pairs().get((b, a))
        if p is not None and p.skin and f["numbers"].get("overlap_depth_mm", 1.0) < SKIN_MM and not protected(ctx, a, b):
            report.checked.setdefault("interference", {}).setdefault("overlaps_counted_as_touches", []).append(
                {"parts": f["parts"], "pose": f["pose"], "depth_mm": f["numbers"]["overlap_depth_mm"]})
        else:
            keep.append(f)
    report.findings[:] = keep


def _clashing_pairs_not_swept(ctx, report) -> None:
    """Pairs that already overlap in the saved pose are left out of the sweeps and searches: that they were not
    checked in motion is an unknown for each joint, not something the report leaves unsaid."""
    from jig.audit.context import INTENDED_OVERLAP
    from jig.audit.report import unknown

    pairs = ctx.pairs()
    for label, info in sorted((ctx.sweeps.get("plan") or {}).items()):
        left = []
        for a, b in info.get("pairs_overlapping_in_saved_pose_left_to_static") or []:
            p = pairs.get((a, b) if a < b else (b, a))
            listed = info.get("overlapping_pairs_not_swept") or []  # the motion check has said it of these itself
            if p is not None and p.kind not in INTENDED_OVERLAP and ctx.in_focus([a, b]) and (a, b) not in listed:
                left.append((a, b))
        if not left:
            continue
        parts = sorted({o for ab in left for o in ab})
        report.unknowns.append(unknown(
            "motion", "clashing_pairs_not_swept",
            f"{len(left)} pair{'s' if len(left) > 1 else ''} of parts that already overlap{'' if len(left) > 1 else 's'} in the saved pose "
            f"{'were' if len(left) > 1 else 'was'} not checked as {label} moves, alone or with another joint: "
            "a deeper clash, or one elsewhere, is possible.",
            parts=parts, names=[ctx.name(o) for o in parts], joints=[info["joint"]], numbers={"pairs": len(left), "parts": len(parts)},
            reason="already overlapping in the saved pose"))
        report.unknowns[-1]["pairs"] = [[a, b] if a < b else [b, a] for a, b in left]


def _mark_approximate(ctx, findings: list[dict]) -> None:
    """Dimensions measured on a part known only as a mesh (a hidden part imported from Fusion as
    STL) are the mesh's, not exact geometry's: findings that report one, and closest approaches, are
    marked approximate. A finding with no dimension (a material, a count) is not."""
    def mesh_parts(parts) -> list[str]:
        out = []
        for p in parts:
            g = getattr(ctx.comp_of.get(p), "geometry", None)
            if g is not None and g.mesh_only:
                out.append(p)
        return out

    for f in findings:
        if not any(k.endswith(("_mm", "_mm3", "_deg")) for k in f.get("numbers") or {}):
            continue
        hit = mesh_parts(f["parts"])
        if hit:
            f["approximate"] = True
            f["approximate_parts"] = hit
            names = sorted({ctx.name(p) for p in hit})
            f["summary"] = f"{f['summary'].rstrip()} (Approximate: {', '.join(names)} known only as a mesh.)"
    for c in ctx.closest.values():
        if mesh_parts(c["parts"]):
            c["approximate"] = True


def _stage_ends(stages: list[str]) -> dict[str, float]:
    """The fraction of the deadline by which each stage, in the order they run, must stop."""
    weight = {s: SHARES[s] for s in stages}
    first = next((s for s in stages if s in PAIR_CHECKS), None)
    if first is not None:
        stages = [x for s in stages for x in (["pairs", s] if s == first else [s])]
        weight["pairs"] = PAIRS_SHARE
    total, used, ends = sum(weight.values()), 0.0, {}
    for s in stages:
        used += weight[s]
        ends[s] = used / total
    return ends


def subtree(snap, ids) -> list[str]:
    """The occurrences named and every one under them: a subassembly stands for all its parts."""
    kids: dict[str, list[str]] = {}
    for o in snap.structure.occurrences:
        if o.parent:
            kids.setdefault(o.parent, []).append(o.id)
    out, todo = [], list(ids)
    while todo:
        o = todo.pop()
        if o not in out:
            out.append(o)
            todo.extend(kids.get(o, []))
    return sorted(out)


MANY_ERRORS = 0.25  # the same error in more than this share of a stage's tasks: the stage did not do its job


def task_errors(stages: list[tuple]) -> dict:
    """What errors inside tasks cost: how many tasks, and each different error with its stage, place, count,
    share of the stage and one traceback. "summary" only when one stopped a large share of a stage."""
    rows: dict[tuple, dict] = {}
    of: dict[str, int] = {}
    for stage, n, errors in stages:
        of[stage] = of.get(stage, 0) + n
        for task, e in errors:
            r = rows.setdefault((stage, e.error, e.at), {"stage": stage, "error": e.error, "at": e.at, "message": e.message, "tasks": 0, "first_task": task, "traceback": e.trace})
            r["tasks"] += 1
    for r in rows.values():
        r["of"] = of[r["stage"]]
    return _task_error_summary(sorted(rows.values(), key=lambda r: -r["tasks"]))


def _task_error_summary(rows: list[dict]) -> dict:
    out = {"count": sum(r["tasks"] for r in rows), "errors": rows}
    many = [r for r in rows if r["tasks"] > MANY_ERRORS * r["of"]]
    if many:
        out["summary"] = ("A bug in Jig stopped a large part of this audit: "
                          + "; ".join(f"{r['error']} at {r['at']} in {r['tasks']} of {r['of']} {r['stage']} checks" for r in many)
                          + ". What they would have measured is unknown, not passed.")
    return out


def _deadline(limit: float | None, cut: dict[str, int]) -> dict:
    out = {"deadline_s": limit, "cut_off": bool(cut), "not_measured": dict(cut)}
    if cut:
        out["summary"] = (f"This audit was cut off by its {limit:g} s deadline. Not measured: {', '.join(f'{n} {k}' for k, n in cut.items())}. "
                          "They are unknowns, not passes. For more, give a longer --deadline-s (0: no limit), or audit one mechanism with --focus.")
    return out


def score(report, ground_truth):
    from jig.audit.scoring import score as _score

    return _score(report, ground_truth)


def load_rules(rules=None):
    from jig.audit.checks.rules import load_rules as _load

    return _load(rules)
