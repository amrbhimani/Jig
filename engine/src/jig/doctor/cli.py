"""`jig doctor [--skip-mcp]`: this computer's readiness for Jig, as one JSON document."""

from __future__ import annotations

import argparse
import sys


def register(subparsers) -> None:
    p = subparsers.add_parser("doctor", help="check that this computer can run Jig (Python, uv, kernel, memory, disk, "
                                             "MCP server, team config and snapshot) and say what to fix")
    p.add_argument("--skip-mcp", action="store_true", help="do not start the MCP server to list its tools")
    p.set_defaults(func=_doctor)


def _doctor(args: argparse.Namespace) -> dict:
    from jig.doctor.checks import run
    from jig.pipeline.cli import FailedResult

    r = run(sys.executable, skip_mcp=args.skip_mcp)
    out = {"ok": not r.failed, "checks": r.items}
    if r.failed:
        raise FailedResult(out)
    return out
