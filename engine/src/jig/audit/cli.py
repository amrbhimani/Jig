"""`jig audit ...` commands. Standard library and jig.core only at the top.

    jig audit <snapshot-dir> [--checks a,b] [--focus ID ...] [--floor-mm 3] [--pictures DIR] [--out report.json]
    jig audit <snapshot-dir> --since <old-snapshot-dir or old report.json>
    jig audit score <report.json> <ground-truth.json>
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from jig.audit.next_step import NEXT, with_next_step
from jig.core import JigError

TOP = 10
REPLY_BYTES = 8000  # the reply a person or an agent reads; everything else is in the report file


def register(subparsers) -> None:
    p = subparsers.add_parser(
        "audit",
        help="audit a robot snapshot (clashes, motion, clearance, modelling, drivetrain, rules, mass, parts, unknowns)",
        description="jig audit <snapshot-dir> [options]   |   jig audit score <report.json> <ground-truth.json>",
    )
    p.add_argument("target", nargs="+", help="snapshot folder, or: score REPORT GROUND_TRUTH")
    p.add_argument("--checks", default=None, help="comma-separated: interference,modelling,motion,clearance,combined,drivetrain,rules,mass,parts,unknowns")
    p.add_argument("--focus", action="append", default=None, metavar="OCCURRENCE_ID", help="only findings involving this occurrence; a subassembly stands for every part under it (repeat for more)")
    p.add_argument("--floor-mm", type=float, default=3.0, help="clearance floor for moving parts (default 3)")
    p.add_argument("--preferred-mm", type=float, default=5.0, help="preferred clearance (default 5)")
    p.add_argument("--pictures", default=None, metavar="DIR", help="write one picture per finding here")
    p.add_argument("--out", default=None, help="full report path (default: audit-report.json beside the snapshot folder)")
    p.add_argument("--rules", default=None, help="rules JSON file (default: FTC 2026-2027)")
    p.add_argument("--workers", type=int, default=None, help="processes for exact geometry (default: from the machine)")
    p.add_argument("--exact-cap-s", type=float, default=20.0, metavar="SECONDS",
                   help="longest exact check of one part pair; a pair past it is an unknown, never a pass (default 20; 0: no limit)")
    p.add_argument("--motion-budget-s", type=float, default=None, metavar="SECONDS",
                   help="CPU the motion sweeps may use per worker (the combined searches the same); sweeps not run are unknowns (default: no limit with workers, 600 with --workers 1; 0: no limit)")
    p.add_argument("--deadline-s", type=float, default=None, metavar="SECONDS",
                   help="wall-clock time for the whole audit; what is not measured by then is a counted unknown, never a pass, "
                        "and the reply says cut_off (default 3300, 55 minutes; 0: no limit)")
    p.add_argument("--include-reference", action="store_true", help="audit parts tagged 'reference' too")
    p.add_argument("--since", default=None, metavar="OLD",
                   help="rerun what changed since an earlier audit and everything connected to it (on a large robot nearly all of it): the old snapshot folder (its audit-report.json beside it) "
                        "or the old report; the rest is carried over, marked carried_over")
    p.set_defaults(func=_main)


def _focus_ids(snap, values):
    if not values:
        return None
    out = []
    for v in values:
        if v in snap.occurrences:
            out.append(v)
        else:
            out.extend(x.strip() for x in v.split(",") if x.strip())
    return out


def _times(by_check: dict) -> str:
    """One line of what the run spent its time on, slowest first; the rest under 0.1 s are left out."""
    rows = sorted(by_check.items(), key=lambda kv: -kv[1])
    return ", ".join(f"{k} {v:.1f} s" for n, (k, v) in enumerate(rows) if n == 0 or v >= 0.1)


@with_next_step
def _main(args: argparse.Namespace) -> dict:
    if args.target[0] == "score":
        if len(args.target) != 3:
            raise JigError("bad_arguments", "usage: jig audit score <report.json> <ground-truth.json>",
                           fix="give a report written by `jig audit --out` and the robot's ground-truth.json")
        from jig.audit.scoring import score

        for f in args.target[1:]:
            if not Path(f).is_file():
                raise JigError("file_not_found", f"no file {f}", path=f, fix="check the path")
        return {"ok": True, **score(args.target[1], args.target[2])}
    if len(args.target) != 1:
        raise JigError("bad_arguments", "usage: jig audit <snapshot-dir> [options]", fix="give one snapshot folder; options go after it (`jig audit -h`)")
    from jig.audit import run
    from jig.snapshot.loader import load

    snap_dir = Path(args.target[0])
    if not snap_dir.is_dir():
        raise JigError("snapshot_not_found", f"no snapshot folder {snap_dir}", path=str(snap_dir), fix=NEXT["snapshot_not_found"])
    snap = load(snap_dir)
    from jig.audit import CHECKS, DEADLINE_S, incremental

    deadline = DEADLINE_S if args.deadline_s is None else args.deadline_s
    budget = "auto" if args.motion_budget_s is None else args.motion_budget_s
    checks = [c.strip() for c in args.checks.split(",") if c.strip()] if args.checks else None
    excl = ("removed",) if args.include_reference else ("reference", "removed")
    out = Path(args.out) if args.out else snap_dir.resolve().parent / "audit-report.json"
    if args.since:
        if args.focus:
            raise JigError("bad_arguments", "--since and --focus do not go together",
                           fix="use --since for a whole-robot audit after an edit, or --focus for some parts")
        since = Path(args.since)
        # the old report is read before the new one is written over it
        report = incremental.audit_since(snap, since, checks=checks, floor_mm=args.floor_mm, preferred_mm=args.preferred_mm,
                                         rules=args.rules, workers=args.workers, exclude_tags=excl, pictures_dir=args.pictures,
                                         exact_cap_s=args.exact_cap_s, motion_budget_s=budget,
                                         deadline_s=deadline)
    else:
        focus = _focus_ids(snap, args.focus)
        report = run(
            snap,
            checks=checks,
            focus=focus,
            floor_mm=args.floor_mm,
            preferred_mm=args.preferred_mm,
            pictures_dir=args.pictures,
            rules=args.rules,
            workers=args.workers,
            exclude_tags=excl,
            exact_cap_s=args.exact_cap_s,
            motion_budget_s=budget,
            deadline_s=deadline,
        )
        report.checked["signatures"] = incremental.signatures(snap)
        report.checked["settings"] = incremental.settings(checks or list(CHECKS), args.floor_mm, args.preferred_mm, args.rules, excl)
    if report.lines is None:  # findings merged from two runs (--since)
        from jig.audit import groups

        report.lines = groups.read(snap, report)
    path = report.write(out)
    inc = report.checked.get("incremental")
    cut = report.checked["deadline"]
    errors = report.checked.get("task_errors") or {}
    thin = (report.checked.get("interference") or {}).get("overlaps_counted_as_touches") or []
    return _short(report.lines, {
        "ok": True,
        **({"cut_off": cut["summary"]} if cut["cut_off"] else {}),
        **({"internal_error": errors["summary"]} if "summary" in errors else {}),
        **({"task_errors": errors["count"]} if errors else {}),
        **({"about": report.lines["about"]} if report.findings else {}),
        "counts": report.counts(),
        "unknowns_count": len(report.unknowns),
        **({"touches": len(thin), "touches_are": "overlaps so thin that two surfaces are drawn in one place: listed in the report, not findings"} if thin else {}),
        "report": path,
        **({"field": report.checked["field"]} if report.checked.get("field") else {}),
        "time_s": report.checked["run"]["time_s"],
        "time_by_check": _times(report.checked["run"].get("time_by_check_s") or {}),
        **({"incremental": {k: inc[k] for k in ("full", "reason", "added", "removed", "changed", "joints_changed",
                                                 "rerun_focus", "rerun_checks", "carried_over") if k in inc}} if inc else {}),
    })


def _short(lines: dict, base: dict) -> dict:
    """The reply: the most serious lines, and every unknown when they fit in REPLY_BYTES, else one row per kind
    of unknown with its count and an example. Whatever it holds, never longer than that."""
    from jig.core import round_floats

    found, unknown = lines["findings"], lines["unknowns"]
    front = ("ok", "cut_off", "internal_error", "task_errors", "about", "counts", "unknowns_count")

    def reply(n: int, chars: int, by_kind: bool, example: int, listed: int, kinds: int) -> dict:
        top = [{"line": x["line"], "findings": x["findings"][0] if x["count"] == 1 else f"{x['findings'][0]} and {x['count'] - 1} more",
                **{k: x[k] for k in ("severity", "confidence", "approximate", "summary", "numbers", "limit", "pose", "picture") if x.get(k) not in (None, {}, [])}} for x in found[:n]]
        for t in top:
            t["summary"] = _cut(t["summary"], chars)
        if by_kind:
            of: dict[str, list] = {}
            for u in unknown:
                of.setdefault(u["kind"], []).append(u)
            rows = [{"kind": k, "count": sum(u["count"] for u in us), "example" if len(us) > 1 or us[0]["count"] > 1 else "summary": _cut(us[0]["summary"], example)}
                    for k, us in sorted(of.items(), key=lambda kv: -sum(u["count"] for u in kv[1]))]
            if len(rows) > kinds:
                rows = [*rows[:kinds], {"kind": f"{len(rows) - kinds} more kinds", "count": sum(r["count"] for r in rows[kinds:])}]
        else:
            rows = [{"kind": u["kind"], **({"count": u["count"]} if u["count"] > 1 else {}), "summary": u["summary"]} for u in unknown]
        by = {s: sum(x["severity"] == s for x in found) for s in ("blocker", "warning", "note")}
        rest = found[len(top):]
        hidden = sum(x["severity"] == "blocker" and any(p.get("hidden") for p in x["places"]) for x in rest)
        head = {k: v if not isinstance(v, str) else _cut(v, max(chars, 200)) for k, v in base.items() if k in front}
        tail = {k: _shorter(v, listed, max(chars, 200)) for k, v in base.items() if k not in front}
        return {**head, "lines": {"findings": len(found), **by}, "top": top, "more_lines": len(rest), "more_findings": sum(x["count"] for x in rest),
                **({"more_blocker_lines": sum(x["severity"] == "blocker" for x in rest)} if rest else {}),
                **({"more_blocker_lines_with_hidden_parts": hidden} if hidden else {}),
                "unknowns_by_kind" if by_kind else "unknowns": rows, **tail}

    big = 10**6
    for args in ((TOP, big, False, 0, big, big), (TOP, big, False, 0, 10, big), (TOP, 400, True, 300, 10, big), (TOP, 300, True, 160, 5, 40), (TOP, 220, True, 100, 5, 40),
                 (5, 200, True, 60, 3, 40), (3, 120, True, 30, 0, 40), (1, 80, True, 10, 0, 5)):
        out = reply(*args)
        if len(json.dumps(round_floats(out), separators=(",", ":"))) <= REPLY_BYTES:
            return out
    keep = ("ok", "task_errors", "counts", "unknowns_count", "lines", "more_lines", "more_findings", "report")
    return {k: v for k, v in out.items() if k in keep}


def _shorter(v, listed: int, chars: int):
    """A value of the reply with its lists cut to `listed` items and a count of the rest, its texts to `chars`."""
    if isinstance(v, dict):
        return {k: _shorter(x, listed, chars) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return list(v) if len(v) <= listed else [*v[:listed], f"{len(v) - listed} more"]
    return _cut(v, chars) if isinstance(v, str) and "/" not in v and "\\" not in v else v


def _cut(text: str, n: int) -> str:
    return text if len(text) <= n else text[: n - 4].rstrip() + " ..."
