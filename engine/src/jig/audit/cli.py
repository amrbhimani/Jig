"""`jig audit ...` commands. Standard library and jig.core only at the top.

    jig audit <snapshot-dir> [--checks a,b] [--focus ID ...] [--floor-mm 3] [--pictures DIR] [--out report.json]
    jig audit score <report.json> <ground-truth.json>
"""

from __future__ import annotations

import argparse
from pathlib import Path

from jig.audit.next_step import NEXT, with_next_step
from jig.core import JigError

TOP = 10


def register(subparsers) -> None:
    p = subparsers.add_parser(
        "audit",
        help="audit a robot snapshot (clashes, motion, clearance, modelling, drivetrain, rules, mass, unknowns)",
        description="jig audit <snapshot-dir> [options]   |   jig audit score <report.json> <ground-truth.json>",
    )
    p.add_argument("target", nargs="+", help="snapshot folder, or: score REPORT GROUND_TRUTH")
    p.add_argument("--checks", default=None, help="comma-separated: interference,modelling,motion,clearance,combined,drivetrain,rules,mass,unknowns")
    p.add_argument("--focus", action="append", default=None, metavar="OCCURRENCE_ID", help="only findings involving this occurrence (repeat for more)")
    p.add_argument("--floor-mm", type=float, default=3.0, help="clearance floor for moving parts (default 3)")
    p.add_argument("--preferred-mm", type=float, default=5.0, help="preferred clearance (default 5)")
    p.add_argument("--pictures", default=None, metavar="DIR", help="write one picture per finding here")
    p.add_argument("--out", default=None, help="full report path (default: audit-report.json beside the snapshot folder)")
    p.add_argument("--rules", default=None, help="rules JSON file (default: FTC 2026-2027)")
    p.add_argument("--workers", type=int, default=None, help="processes for exact geometry (default: from the machine)")
    p.add_argument("--include-reference", action="store_true", help="audit parts tagged 'reference' too")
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
    checks = [c.strip() for c in args.checks.split(",") if c.strip()] if args.checks else None
    report = run(
        snap,
        checks=checks,
        focus=_focus_ids(snap, args.focus),
        floor_mm=args.floor_mm,
        preferred_mm=args.preferred_mm,
        pictures_dir=args.pictures,
        rules=args.rules,
        workers=args.workers,
        exclude_tags=() if args.include_reference else ("reference",),
    )
    out = Path(args.out) if args.out else snap_dir.resolve().parent / "audit-report.json"
    path = report.write(out)
    return {
        "ok": True,
        "counts": report.counts(),
        "unknowns_count": len(report.unknowns),
        "top": [
            {k: f[k] for k in ("id", "severity", "confidence", "summary", "numbers", "limit", "pose", "picture") if f.get(k) not in (None, {}, [])}
            for f in report.findings[:TOP]
        ],
        "more_findings": max(0, len(report.findings) - TOP),
        "unknowns": [{"id": u["id"], "summary": u["summary"]} for u in report.unknowns],
        "report": path,
        "time_s": report.checked["run"]["time_s"],
    }
