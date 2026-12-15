"""`jig testrobot ...` commands. Standard library and jig.core only at the top."""

from __future__ import annotations

import argparse

from jig.core import JigError


def register(subparsers) -> None:
    p = subparsers.add_parser("testrobot", help="synthetic test robot with planted faults")
    sub = p.add_subparsers(dest="testrobot_command", required=True)
    s = sub.add_parser("make", help="write the test robot snapshot, ground truth and definition")
    s.add_argument("out_dir")
    s.add_argument("--clean", action="store_true", help="plant no faults (the control)")
    s.add_argument("--faults", default=None, help="comma-separated fault names to plant (default: all)")
    s.add_argument("--scale", type=int, default=None, metavar="N", help="add filler to reach about N occurrences")
    s.add_argument("--unique", type=int, default=150, help="unique parts to reach with --scale (default 150)")
    s.set_defaults(func=_make)
    s = sub.add_parser("faults", help="list the fault names")
    s.set_defaults(func=_faults)


def _make(args: argparse.Namespace) -> dict:
    from jig.testrobot.write import make_snapshot

    if args.clean and args.faults:
        raise JigError("bad_option", "use --clean or --faults, not both")
    faults = None
    if args.clean:
        faults = set()
    elif args.faults is not None:
        faults = {f.strip() for f in args.faults.split(",") if f.strip()}
    return {"ok": True, **make_snapshot(args.out_dir, faults=faults, scale=args.scale, unique=args.unique)}


def _faults(args: argparse.Namespace) -> dict:
    from jig.testrobot.robot import FAULTS

    return {"ok": True, "faults": FAULTS}
