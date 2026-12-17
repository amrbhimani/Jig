"""`jig physics list | describe <calc> | run <calc> --json '{...}'`."""

from __future__ import annotations

import argparse
import json

from jig.core import JigError


def _list(args: argparse.Namespace) -> dict:
    from jig.physics.catalog import list_calcs

    return {"ok": True, "calcs": list_calcs()}


def _describe(args: argparse.Namespace) -> dict:
    from jig.physics.catalog import describe

    return {"ok": True, **describe(args.calc)}


def _run(args: argparse.Namespace) -> dict:
    from jig.physics.catalog import run

    try:
        inputs = json.loads(args.json) if args.json else {}
    except json.JSONDecodeError as err:
        raise JigError("invalid_json", f"--json is not valid JSON: {err.msg}", pos=err.pos) from err
    return run(args.calc, inputs).to_dict()


def register(subparsers: argparse._SubParsersAction) -> None:
    p = subparsers.add_parser("physics", help="closed-form engineering calculations")
    sub = p.add_subparsers(dest="physics_command", required=True)
    sub.add_parser("list", help="names and one-line descriptions").set_defaults(func=_list)
    d = sub.add_parser("describe", help="inputs of one calculation, with units")
    d.add_argument("calc", help="calculation name from `jig physics list`")
    d.set_defaults(func=_describe)
    r = sub.add_parser("run", help="run one calculation")
    r.add_argument("calc", help="calculation name from `jig physics list`")
    r.add_argument("--json", default="{}", help="inputs as a JSON object")
    r.set_defaults(func=_run)
