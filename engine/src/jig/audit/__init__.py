"""Robot audit (spec 6.2): clashes, motion, clearances, modelling errors, drivetrain, rules, mass,
and what the CAD cannot show. The interface is the audit-pipeline contract in
docs/ARCHITECTURE.md.

Public API:
- run(snap, checks=None, focus=None, poses=None, floor_mm=3.0, pictures_dir=None, **options) ->
  Report with .findings (ranked dicts), .unknowns (dicts) and .checked (what was examined).
- CHECKS: the check names, in the order they run.
- score(report, ground_truth) -> found / missed / extra against a test robot's ground truth.
- load_rules(rules=None): the league rules as data (default: FTC 2026-2027).
- incremental.audit_since(snap, since, ...): rerun only what changed since an earlier audit
  (`jig audit DIR --since OLD`).
"""

from __future__ import annotations

import time

CHECKS = ("interference", "modelling", "motion", "clearance", "combined", "drivetrain", "rules", "mass", "unknowns")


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
    motion_budget_s: float | None = 600.0,
):
    """Audit a loaded snapshot (or an overlay). See the module docstring and docs/modules/audit.md.

    poses: extra pose dicts to check for static interference and clearance, on top of the audit's
    own sampling (each is checked like the saved pose).
    workers: processes for the exact-geometry work (default: from the machine; 1 = this process).
    exact_cap_s: longest exact check of one part pair in the saved pose; a pair that runs past it
    is reported as an unknown (needs workers > 1; None: no limit).
    motion_budget_s: CPU the motion sweeps may use, per worker (the combined searches the same
    again); sweeps not started when it is spent are unknowns (None: no limit)."""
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
                           fix="use occurrence ids from the snapshot (`jig snapshot info` lists them); ids look like 'Parent:1+Child:1'")
    opt = Options(
        floor_mm=floor_mm,
        preferred_mm=preferred_mm,
        exclude_tags=tuple(exclude_tags),
        workers=parallel.default_workers() if workers is None else max(1, int(workers)),
        rules=rules if isinstance(rules, dict) or rules is None else str(rules),
        exact_cap_s=None if exact_cap_s is None or exact_cap_s <= 0 else float(exact_cap_s),
        motion_budget_s=None if motion_budget_s is None or motion_budget_s <= 0 else float(motion_budget_s),
    )
    from jig.audit import contact

    contact.clear_caches()  # they are keyed by component id: an overlay may have changed a part since
    ctx = Ctx(snap, opt, focus)
    report = Report()
    enabled = set(wanted)
    times = {}
    try:
        for name in CHECKS:
            if name not in enabled:
                continue
            t = time.perf_counter()
            mod = importlib.import_module(f"jig.audit.checks.{name}")
            mod.run(ctx, report, enabled)
            times[name] = time.perf_counter() - t
        # the caller's poses, then the snapshot's named poses (starting, deployed) the CAD can reach
        all_poses = [dict(p) for p in (poses or [])]
        if enabled & {"interference", "motion", "clearance"}:
            for p in ctx.named_poses()[0]:
                if p["values"] and p["values"] not in all_poses:
                    all_poses.append(dict(p["values"]))
        if all_poses:
            from jig.audit.checks import poses as extra

            t = time.perf_counter()
            extra.run(ctx, report, enabled, all_poses)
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

            t = time.perf_counter()
            report.checked["pictures"] = pictures.write_all(ctx, report.findings, pictures_dir)
            times["pictures"] = time.perf_counter() - t
    finally:
        parallel.shutdown()
        contact.clear_caches()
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
    }
    return report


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


def score(report, ground_truth):
    from jig.audit.scoring import score as _score

    return _score(report, ground_truth)


def load_rules(rules=None):
    from jig.audit.checks.rules import load_rules as _load

    return _load(rules)
