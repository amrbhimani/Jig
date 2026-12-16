"""`jig view`: write the read-only 3D viewer page for a part or a robot snapshot."""

from __future__ import annotations

import time
from pathlib import Path

from jig.core import JigError


def register(subparsers) -> None:
    p = subparsers.add_parser("view", help="write a self-contained HTML 3D viewer (read-only) "
                              "for a part file or a robot snapshot")
    p.add_argument("source", help=".yaml part file, .brep, .step, or a snapshot folder")
    p.add_argument("-o", "--output", default="viewer.html", help="HTML file (default viewer.html)")
    p.add_argument("--pose", nargs="+", default=[], metavar="JOINT=VALUE",
                   help="starting joint values, e.g. Lift=100")
    p.add_argument("--report", default=None, help="audit-report.json: findings as markers")
    p.add_argument("--include-reference", action="store_true",
                   help="also show parts tagged reference (spares, scale filler)")
    p.set_defaults(func=run)


def run(args) -> dict:
    t0 = time.perf_counter()
    src = Path(args.source)
    if not src.exists():
        raise JigError("file_not_found", f"no file or folder at {src}", path=str(src))
    if src.is_dir():
        from jig.render.robot import parse_pose
        from jig.viewer import view_snapshot

        if args.report and not Path(args.report).is_file():
            raise JigError("file_not_found", f"no report at {args.report}", path=args.report)
        r = view_snapshot(src, args.output, pose=parse_pose(args.pose), report=args.report,
                          exclude_tags=() if args.include_reference else ("reference",))
    else:
        if args.pose or args.report:
            raise JigError("bad_option", "--pose and --report apply to a snapshot folder only")
        from jig.viewer import view_part

        r = view_part(src, args.output)
    return {"ok": True, **r, "total_s": time.perf_counter() - t0}
