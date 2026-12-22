"""`jig brief validate|show|freeze|diff`, `jig check`, `jig style` (spec 6.3-6.5).

Each prints one compact JSON document. An error says what to do next in its `fix` field
(jig.audit.next_step fills it for errors from the modules these commands call).
"""

from __future__ import annotations

import argparse
import datetime as _dt
import json
from pathlib import Path

from jig.audit.next_step import with_next_step
from jig.core import JigError, emit


@with_next_step
def _validate(args: argparse.Namespace) -> dict:
    from jig.pipeline.brief import KINDS, load, stage_of

    b = load(args.brief)
    stages: dict[str, int] = {}
    for r in b.requirements:
        s = stage_of(r)
        stages[s] = stages.get(s, 0) + 1
    unknown_kinds = sorted({r.kind for r in b.requirements} - KINDS)
    return {"ok": True, "brief": b.name, "parts": [p.id for p in b.parts], "requirements": len(b.requirements),
            "interfaces": len(b.interfaces), "by_stage": stages, "unknown_kinds": unknown_kinds}


@with_next_step
def _show(args: argparse.Namespace) -> dict:
    from jig.pipeline.brief import load
    from jig.pipeline.brief_view import part_view

    return part_view(load(args.brief), args.part, args.stage)


@with_next_step
def _freeze(args: argparse.Namespace) -> dict:
    from jig.pipeline.brief import freeze

    on = args.on or _dt.date.today().isoformat()
    return {"ok": True, **freeze(args.brief, approved_by=args.by, approved_on=on, note=args.note)}


@with_next_step
def _diff(args: argparse.Namespace) -> dict:
    from jig.pipeline.brief import read_lock, read_raw
    from jig.pipeline.impact import diff_briefs

    new_path = Path(args.brief)
    if args.old:
        old_path = Path(args.old)
    else:
        lock = read_lock(new_path)
        if not lock or not lock.get("versions"):
            raise JigError("brief_not_approved", "no approved version to compare with; pass the old brief as a second argument", brief=str(new_path),
                           fix=f"run `jig brief diff {new_path} <old-brief.json>`, or approve a version first with `jig brief freeze`")
        old_path = new_path.parent / lock["versions"][-1]["file"]
    return {"ok": True, "old": str(old_path), "new": str(new_path), **diff_briefs(read_raw(old_path), read_raw(new_path))}


@with_next_step
def _check(args: argparse.Namespace) -> dict:
    from jig.pipeline.runner import STAGE_ORDER, run, summary_file

    stages = STAGE_ORDER if args.stage == "all" else (args.stage,)
    run_dir = Path(args.run_dir) if args.run_dir else Path(args.brief).parent / "run"
    summary = run(args.brief, args.parts, run_dir=run_dir, snapshot=args.snapshot, stages=stages,
                  tokens_used=args.tokens_used, token_budget=args.token_budget, stop_on_fail=not args.keep_going,
                  workers=args.workers, part=args.part, audit_deadline_s=args.audit_deadline_s)
    out = {"ok": summary["status"] == "pass", "run_dir": str(run_dir), **(summary if args.full else compact(summary)),
           "summary": str(summary_file(run_dir, args.part))}
    if args.pictures:
        from jig.pipeline.present import present

        pres = present(run_dir, args.brief, snapshot=args.snapshot)
        out["presentation"] = str(run_dir / "presentation.json")
        out["pictures"] = [f for p in pres["pictures"] for f in p["files"] if f.endswith(".png")]
    if not out["ok"]:
        raise FailedResult(out)
    return out


# what `jig check` prints by default; the rest is in run/summary.json and the stage files (or --full)
COMPACT_KEEP = ("status", "message", "part", "left_out", "stages", "failures", "next_failure", "back_to_planner", "stopped_on", "to_reviewer",
                "audit_cut_off", "moving_contacts", "positions_not_checked", "accepted_not_swept", "differs_nearby",
                "rebuilt", "tokens_used", "tokens_added", "token_budget", "time_s")


def compact(summary: dict) -> dict:
    """The short reply: statuses and counts, the failures with their messages, what the planner must
    act on, and how much reran; lists of reused checks, consequences and restated values are left to
    summary.json."""
    out = {k: summary[k] for k in COMPACT_KEEP if k in summary}
    out["rerun_count"] = len(summary.get("rerun", []))
    out["reused_count"] = len(summary.get("reused", []))
    if summary.get("tightest"):
        out["tightest"] = summary["tightest"][0]
    for k in ("unknowns", "to_check", "consequences", "restated"):
        if summary.get(k):
            out[f"{k}_count"] = len(summary[k])
    return out


class FailedResult(SystemExit):
    """A command that ran and whose result is a failure: its JSON is printed as usual and the exit
    status is 1. The MCP server returns `result` as an ordinary result."""

    def __init__(self, result: dict):
        super().__init__(1)
        self.result = result
        emit(result)


@with_next_step
def _style(args: argparse.Namespace) -> dict:
    from jig.pipeline.style import compare, extract
    from jig.snapshot.loader import load

    snap = load(args.snapshot)
    profile = extract(snap)
    out = {"ok": True, "profile": profile}
    if args.part:
        from jig.measure import load_shape

        placement = json.loads(args.placement) if args.placement else None
        out["comparison"] = compare(profile, load_shape(args.part), name=Path(args.part).stem, material=args.material,
                                    placement=placement, attach_to=args.attach_to, snap=snap)
    return out


def register(subparsers: argparse._SubParsersAction) -> None:
    b = subparsers.add_parser("brief", help="brief contract: validate, show one part, freeze (approve), diff")
    sub = b.add_subparsers(dest="brief_command", required=True)
    v = sub.add_parser("validate", help="check a brief.json; every problem with where and how to fix it")
    v.add_argument("brief", help="the brief.json to check")
    v.set_defaults(func=_validate)
    sh = sub.add_parser("show", help="what the builder needs for one part: its spec, requirements, holes it shares; compact")
    sh.add_argument("brief", help="the brief.json")
    sh.add_argument("--part", required=True, help="the part's id in the brief")
    sh.add_argument("--stage", choices=("part", "fit", "physics", "all"), default="part",
                    help="requirements of this stage only (default part: what the part check verifies; fit adds placement, "
                         "motions, robot-frame holes, removed occurrences and accepted risks); the others are counted")
    sh.set_defaults(func=_show)
    f = sub.add_parser("freeze", help="record the user's approval: hash, keep a version, append to <brief>.lock.json")
    f.add_argument("brief", help="the brief.json to approve (a frozen copy is kept beside it)")
    f.add_argument("--by", required=True, help="who approved (a role or handle, e.g. 'user')")
    f.add_argument("--on", help="approval date, YYYY-MM-DD (default today)")
    f.add_argument("--note", help="what this version changes, in a few words")
    f.set_defaults(func=_freeze)
    d = sub.add_parser("diff", help="what an edit changes and which checks it reruns")
    d.add_argument("brief", help="the new brief")
    d.add_argument("old", nargs="?", help="the old brief (default: the last approved version)")
    d.set_defaults(func=_diff)

    c = subparsers.add_parser("check", help="run the verification stages for a frozen brief and its parts")
    c.add_argument("brief", help="the approved brief.json")
    c.add_argument("--parts", required=True, help="folder with the part files named in the brief")
    c.add_argument("--snapshot", help="prepared robot snapshot folder (needed by the fit stage)")
    c.add_argument("--stage", choices=("part", "fit", "physics", "all"), default="all", help="run this stage only (default all, in order)")
    c.add_argument("--part", help="with --stage part: only this part's own requirements, reading only its file (for one "
                   "builder of several working in parallel); results in run/stage-part.<id>.json and summary.<id>.json")
    c.add_argument("--run-dir", help="run folder (default: run/ next to the brief)")
    c.add_argument("--tokens-used", type=int, default=0, help="tokens spent since the last run (added to the run's running total in state.json; not the total so far)")
    c.add_argument("--token-budget", type=int, help="the whole run's budget: stop when the running total passes it")
    c.add_argument("--keep-going", action="store_true", help="run later stages even when an earlier one fails")
    c.add_argument("--pictures", action="store_true", help="also draw the picture set (stage 4)")
    c.add_argument("--workers", type=int, default=4, help="parallel checks within a stage (default 4)")
    c.add_argument("--audit-deadline-s", type=float, default=None, metavar="SECONDS",
                   help="wall-clock deadline of the fit stage's audit, for each clearance requirement (default the audit's, "
                        "3300; 0: no limit). What it does not measure in time makes the clearance unknown, never a pass; "
                        "a longer deadline reruns it")
    c.add_argument("--full", action="store_true", help="print the whole summary (default: the short reply; the whole one is always in run/summary.json)")
    c.set_defaults(func=_check)

    s = subparsers.add_parser("style", help="the robot's style profile; with --part, how a new part differs")
    s.add_argument("snapshot", help="prepared robot snapshot folder")
    s.add_argument("--part", help="a built part (.brep/.step) to compare")
    s.add_argument("--material", help="the new part's material, to compare with the robot's printed parts")
    s.add_argument("--placement", help="4x4 row-major matrix as JSON (part frame to robot frame)")
    s.add_argument("--attach-to", help="occurrence the part mounts on")
    s.set_defaults(func=_style)
