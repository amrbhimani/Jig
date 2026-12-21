"""`jig testrobot ...` commands. Standard library and jig.core only at the top."""

from __future__ import annotations

import argparse

from jig.core import JigError


def register(subparsers) -> None:
    p = subparsers.add_parser("testrobot", help="synthetic test robot with planted faults")
    sub = p.add_subparsers(dest="testrobot_command", required=True)
    s = sub.add_parser("make", help="write the test robot snapshot, ground truth and definition")
    s.add_argument("out_dir", help="folder to write the robot to (snapshot/, ground-truth.json, robot-definition.json)")
    s.add_argument("--clean", action="store_true", help="plant no faults (the control)")
    s.add_argument("--faults", default=None, help="comma-separated fault names to plant (default: all)")
    s.add_argument("--scale", type=int, default=None, metavar="N", help="add filler to reach about N occurrences")
    s.add_argument("--unique", type=int, default=150, help="unique parts to reach with --scale (default 150)")
    s.add_argument("--dense", type=int, default=None, metavar="N",
                   help="add dense modules (plates, channels, fasteners in holes, threads, tyres) to reach about N occurrences")
    s.add_argument("--revision", type=int, default=None, help="geometry revision (default: the current one, 3; 2 is the REX revision built in Fusion, 1 the robot first built in the sandbox Fusion)")
    s.set_defaults(func=_make)
    s = sub.add_parser("faults", help="list the fault names")
    s.set_defaults(func=_faults)
    s = sub.add_parser("fusion-scripts", help="write the Fusion scripts that build the robot in the sandbox test-robot folder")
    s.add_argument("definition", help="robot-definition.json from `jig testrobot make`")
    s.add_argument("out_dir", help="folder to write the scripts to")
    s.add_argument("--prefix", default="", help="prefix for the Fusion document names")
    s.add_argument("--local-config", help="path to jig-local.json (default: found in a parent folder)")
    s.set_defaults(func=_fusion_scripts)
    s = sub.add_parser("fusion-motion-script", help="write the Fusion script that poses the built robot and records placements")
    s.add_argument("definition", help="robot-definition.json from `jig testrobot make`")
    s.add_argument("-o", "--output", required=True, help="the script file to write")
    s.add_argument("--out", required=True, help="JSON the script writes the placements to")
    s.add_argument("--doc-name", default="jig-test-robot", help="the Fusion document holding the built robot")
    s.add_argument("--local-config", help="path to jig-local.json (default: found in a parent folder)")
    s.set_defaults(func=_motion_script)
    s = sub.add_parser("roundtrip", help="compare the native snapshot with the one imported back from Fusion")
    s.add_argument("native", help="the native snapshot folder (ready)")
    s.add_argument("imported", help="the imported snapshot folder (prepared)")
    s.add_argument("--motion", help="placements the motion script wrote: also compare poses")
    s.add_argument("--markdown", action="store_true", help="add the tables as Markdown")
    s.set_defaults(func=_roundtrip)


def _make(args: argparse.Namespace) -> dict:
    from jig.testrobot.write import make_snapshot

    if args.clean and args.faults:
        raise JigError("bad_option", "use --clean or --faults, not both")
    faults = None
    if args.clean:
        faults = set()
    elif args.faults is not None:
        faults = {f.strip() for f in args.faults.split(",") if f.strip()}
    return {"ok": True, **make_snapshot(args.out_dir, faults=faults, scale=args.scale, unique=args.unique, revision=args.revision, dense=args.dense)}


def _faults(args: argparse.Namespace) -> dict:
    from jig.testrobot.robot import FAULTS

    return {"ok": True, "faults": FAULTS}


def _local(args: argparse.Namespace):
    from pathlib import Path

    from jig.fusion.writer import find_local_config

    return Path(args.local_config) if args.local_config else find_local_config(Path.cwd())


def _fusion_scripts(args: argparse.Namespace) -> dict:
    from jig.testrobot.fusion import write_scripts

    return write_scripts(args.definition, args.out_dir, local_config=_local(args), prefix=args.prefix)


def _motion_script(args: argparse.Namespace) -> dict:
    from pathlib import Path

    from jig.testrobot.fusion import motion_plan, script_text

    plan = motion_plan(args.definition, args.doc_name, args.out, local_config=_local(args))
    Path(args.output).write_text(script_text(plan), encoding="utf-8")
    return {"ok": True, "script": args.output, "poses": len(plan["poses"]), "out": plan["out"],
            "run": "readOnly: false; ends in a JIG_ROLLBACK error on purpose, which undoes the joint moves"}


def _roundtrip(args: argparse.Namespace) -> dict:
    from jig.testrobot.roundtrip import compare, compare_motion, markdown

    out = compare(args.native, args.imported)
    if args.motion:
        from jig.testrobot.fusion import read_motion

        out["motion"] = compare_motion(args.native, args.imported, read_motion(args.motion))
        out["ok"] = out["ok"] and out["motion"]["ok"]
    if args.markdown:
        out["markdown"] = markdown(out["rows"], ["what", "compared", "mismatched", "worst", "tolerance", "ok"])
        if args.motion:
            out["motion"]["markdown"] = markdown(out["motion"]["rows"], ["pose", "values", "import_values", "moved",
                                                 "native_vs_fusion_mm", "import_vs_fusion_mm", "native_vs_import_mm", "ok"])
    return out
