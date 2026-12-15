"""`jig snapshot ...` commands. Standard library and jig.core only at the top."""

from __future__ import annotations

import argparse

from jig.core import JigError


def register(subparsers) -> None:
    p = subparsers.add_parser("snapshot", help="robot snapshot: info, verify, pose, prepare, bench")
    sub = p.add_subparsers(dest="snapshot_command", required=True)

    s = sub.add_parser("info", help="counts, joints, unknowns and sizes")
    s.add_argument("dir")
    s.set_defaults(func=_info)

    s = sub.add_parser("verify", help="recompute volume, bounding box and face count; list disagreements")
    s.add_argument("dir")
    s.add_argument("--source", choices=["brep", "step", "both"], default="brep")
    s.set_defaults(func=_verify)

    s = sub.add_parser("pose", help="move joints; print placements that changed")
    s.add_argument("dir")
    s.add_argument("--joint", action="append", default=[], metavar="NAME=VALUE", help="joint value (deg or mm); NAME.DOF=VALUE for multi-dof joints")
    s.set_defaults(func=_pose)

    s = sub.add_parser("bench", help="load time, sizes, peak memory, STEP vs BREP read times")
    s.add_argument("dir")
    s.add_argument("--no-formats", action="store_true", help="skip the STEP/BREP format comparison")
    s.set_defaults(func=_bench)

    s = sub.add_parser("prepare", help="build the BREP cache, meshes and links for a raw snapshot")
    s.add_argument("dir")
    s.set_defaults(func=_prepare)


def _info(args: argparse.Namespace) -> dict:
    from jig.snapshot.summary import info

    return {"ok": True, **info(args.dir)}


def _verify(args: argparse.Namespace) -> dict:
    from jig.snapshot.verify import verify

    return verify(args.dir, source=args.source)


def parse_pose(items: list[str]) -> dict:
    pose: dict = {}
    for item in items:
        name, sep, value = item.rpartition("=")
        if not sep or not name:
            raise JigError("bad_joint_value", "use --joint NAME=VALUE", given=item)
        try:
            v = float(value)
        except ValueError:
            raise JigError("bad_joint_value", "joint value must be a number", given=item) from None
        joint, dot, dof = name.partition(".")
        if dot:
            pose.setdefault(joint, {})
            if not isinstance(pose[joint], dict):
                raise JigError("bad_joint_value", "joint given both with and without a dof name", joint=joint)
            pose[joint][dof] = v
        else:
            pose[joint] = v
    return pose


def _pose(args: argparse.Namespace) -> dict:
    import numpy as np

    from jig.snapshot import transforms as tf
    from jig.snapshot.loader import load

    snap = load(args.dir)
    pose = parse_pose(args.joint)
    before = snap.placements(None)
    after = snap.placements(pose)
    changed = []
    for i, oid in enumerate(snap._order):
        if not np.allclose(before[i], after[i], atol=1e-9):
            changed.append({"occurrence": oid, "placement": tf.to_flat(after[i])})
    return {"ok": True, "pose": pose, "changed_count": len(changed), "changed": changed}


def _bench(args: argparse.Namespace) -> dict:
    from jig.snapshot.bench import bench

    return bench(args.dir, formats=not args.no_formats)


def _prepare(args: argparse.Namespace) -> dict:
    from jig.snapshot.prepare import prepare

    return {"ok": True, **prepare(args.dir)}
