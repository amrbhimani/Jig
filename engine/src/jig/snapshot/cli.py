"""`jig snapshot ...` commands. Standard library and jig.core only at the top."""

from __future__ import annotations

import argparse

from jig.core import JigError


def register(subparsers) -> None:
    p = subparsers.add_parser("snapshot", help="robot snapshot: info, verify, pose, poses, differs, field, tree, measure, prepare, bench")
    sub = p.add_subparsers(dest="snapshot_command", required=True)

    s = sub.add_parser("info", help="counts, joints, unknowns and sizes")
    s.add_argument("dir", help="robot snapshot folder (the one holding manifest.json)")
    s.set_defaults(func=_info)

    s = sub.add_parser("verify", help="recompute volume, bounding box and face count; list disagreements")
    s.add_argument("dir", help="robot snapshot folder (the one holding manifest.json)")
    s.add_argument("--source", choices=["brep", "step", "both"], default="brep", help="geometry to recompute from (default brep, the cache)")
    s.set_defaults(func=_verify)

    s = sub.add_parser("pose", help="move joints (or set a named pose); print placements that changed")
    s.add_argument("dir", help="robot snapshot folder (the one holding manifest.json)")
    s.add_argument("--joint", action="append", default=[], metavar="NAME=VALUE", help="joint value (deg or mm); NAME.DOF=VALUE for multi-dof joints")
    s.add_argument("--name", default=None, help="start from this named pose (team.json); --joint values go on top")
    s.set_defaults(func=_pose)

    s = sub.add_parser("poses", help="named poses stored with the snapshot (starting, deployed): list, set, remove")
    s.add_argument("dir", help="robot snapshot folder (the one holding manifest.json)")
    s.add_argument("action", choices=["list", "set", "remove"], nargs="?", default="list", help="list (default), set NAME J=v ..., or remove NAME")
    s.add_argument("name", nargs="?", help="pose name (set, remove)")
    s.add_argument("values", nargs="*", metavar="JOINT=VALUE", help="joint values for set (deg or mm); JOINT.DOF=VALUE for multi-dof joints")
    s.add_argument("--kind", choices=["starting", "deployed", "other"], default="other", help="starting: the audit measures the starting size here")
    s.add_argument("--description", default=None, help="what the pose is, in the team's words")
    s.set_defaults(func=_poses)

    s = sub.add_parser("differs", help="mark a part as different from the real robot (or --clear), or list the marked parts")
    s.add_argument("dir", help="robot snapshot folder (the one holding manifest.json)")
    s.add_argument("occurrence", nargs="?", help="occurrence id; leave out to list")
    s.add_argument("--reason", default=None, help="how the real part differs, in the team's words")
    s.add_argument("--by", default=None, help="who says so")
    s.add_argument("--date", default=None, help="when (ISO date)")
    s.add_argument("--clear", action="store_true", help="remove the mark")
    s.set_defaults(func=_differs)

    s = sub.add_parser("field", help="field components (floor tiles: not the robot): list, --add, --remove, --propose")
    s.add_argument("dir", help="robot snapshot folder (the one holding manifest.json)")
    s.add_argument("--add", action="append", default=[], metavar="NAME|ID",
                   help="mark as field: an occurrence id, a name, or a base name (every instance); its children follow")
    s.add_argument("--remove", action="append", default=[], metavar="NAME|ID", help="mark as robot again (also a part tagged or proposed as field)")
    s.add_argument("--propose", action="store_true", help="list what the proposal rules would add, changing nothing")
    s.set_defaults(func=_field)

    s = sub.add_parser("tree", help="the kinematic roots and the joint tree forward kinematics walks")
    s.add_argument("dir", help="robot snapshot folder (the one holding manifest.json)")
    s.set_defaults(func=_tree)

    s = sub.add_parser("measure", help="measure the robot for a brief: find, joints, box, axes, planes, distance, near (robot frame, mm)")
    s.add_argument("dir", help="robot snapshot folder (the one holding manifest.json)")
    s.add_argument("what", choices=["find", "joints", "box", "axes", "planes", "distance", "near"],
                   help="find TEXT | joints | box OCC | axes OCC | planes OCC | distance A B | near OCC MM")
    s.add_argument("args", nargs="*", help="OCC is an occurrence id or text matching exactly one occurrence")
    s.add_argument("--joint", action="append", default=[], metavar="NAME=VALUE", help="measure in this pose (absolute joint values)")
    s.add_argument("--name", default=None, help="measure in this named pose (team.json); --joint values go on top")
    s.add_argument("--normal", choices=["x", "y", "z", "any"], default="any", help="planes: only faces facing along this axis")
    s.set_defaults(func=_measure)

    s = sub.add_parser("bench", help="load time, sizes, peak memory, STEP vs BREP read times")
    s.add_argument("dir", help="robot snapshot folder (the one holding manifest.json)")
    s.add_argument("--no-formats", action="store_true", help="skip the STEP/BREP format comparison")
    s.set_defaults(func=_bench)

    s = sub.add_parser("prepare", help="build the BREP cache, meshes and links for a raw snapshot")
    s.add_argument("dir", help="robot snapshot folder (the one holding manifest.json)")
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
            raise JigError("bad_joint_value", "use --joint NAME=VALUE", given=item, fix="write each joint as NAME=VALUE, e.g. Lift=120")
        try:
            v = float(value)
        except ValueError:
            raise JigError("bad_joint_value", "joint value must be a number", given=item, fix="give the value in deg or mm, e.g. Turret=90") from None
        joint, dot, dof = name.partition(".")
        if dot:
            pose.setdefault(joint, {})
            if not isinstance(pose[joint], dict):
                raise JigError("bad_joint_value", "joint given both with and without a dof name", joint=joint,
                               fix="give a multi-dof joint as NAME.DOF=VALUE only")
            pose[joint][dof] = v
        else:
            pose[joint] = v
    return pose


def _pose(args: argparse.Namespace) -> dict:
    import numpy as np

    from jig.snapshot import transforms as tf
    from jig.snapshot.loader import load

    snap = load(args.dir)
    pose = dict(snap.named_pose(args.name)) if args.name else {}
    pose.update(parse_pose(args.joint))
    before = snap.placements(None)
    after = snap.placements(pose)
    changed = []
    for i, oid in enumerate(snap._order):
        if not np.allclose(before[i], after[i], atol=1e-9):
            changed.append({"occurrence": oid, "placement": tf.to_flat(after[i])})
    return {"ok": True, "pose": pose, "changed_count": len(changed), "changed": changed}


def _poses(args: argparse.Namespace) -> dict:
    from jig.snapshot import store, team

    store.read_manifest(args.dir)  # a missing or non-snapshot folder is an error, not an empty list

    if args.action == "list":
        t = store.read_team(args.dir)
        return {"ok": True, "poses": [p.model_dump(mode="json") for p in t.poses]}
    if not args.name:
        raise JigError("bad_arguments", f"`poses {args.action}` needs a pose name", fix=f"jig snapshot poses DIR {args.action} NAME ...")
    if args.action == "remove":
        return {"ok": True, **team.remove_pose(args.dir, args.name)}
    return {"ok": True, **team.set_pose(args.dir, args.name, parse_pose(args.values), kind=args.kind, description=args.description)}


def _differs(args: argparse.Namespace) -> dict:
    from jig.snapshot import store, team

    store.read_manifest(args.dir)  # a missing or non-snapshot folder is an error, not an empty list
    if not args.occurrence:
        return {"ok": True, "differs": [d.model_dump(mode="json") for d in store.read_team(args.dir).differs]}
    if args.clear:
        return {"ok": True, **team.clear_differs(args.dir, args.occurrence)}
    return {"ok": True, **team.set_differs(args.dir, args.occurrence, args.reason or "", noted_by=args.by, noted_at=args.date)}


def _field(args: argparse.Namespace) -> dict:
    from jig.snapshot import field

    if args.propose:
        from jig.snapshot.loader import load

        return {"ok": True, "proposed": field.propose(load(args.dir)), **field.listing(args.dir)}
    if args.add or args.remove:
        return {"ok": True, **field.set_field(args.dir, args.add, args.remove)}
    return {"ok": True, **field.listing(args.dir)}


def _tree(args: argparse.Namespace) -> dict:
    from jig.snapshot.loader import load

    snap = load(args.dir)
    g = snap.graph
    return {"ok": True, "roots": snap.kinematic_roots(),
            "tree": [{"parent_link": e.parent, "child_link": e.child, "joint": e.joint, "inverse": e.inverse,
                      "moves": g.link_members[e.child]} for e in snap.joint_tree()]}


_MEASURE_ARGS = {"find": (1, "TEXT"), "joints": (0, ""), "box": (1, "OCC"), "axes": (1, "OCC"), "planes": (1, "OCC"),
                 "distance": (2, "A B"), "near": (2, "OCC MM")}


def _measure(args: argparse.Namespace) -> dict:
    from jig.measure import robot as rm
    from jig.snapshot.loader import load

    n, usage = _MEASURE_ARGS[args.what]
    a = list(args.args)
    if args.what == "find":
        a = [" ".join(a)] if a else []
    if len(a) != n:
        raise JigError("bad_arguments", f"`measure {args.what}` takes {usage or 'nothing'}", given=args.args,
                       fix=f"jig snapshot measure DIR {args.what} {usage}".rstrip())
    snap = load(args.dir)
    pose = dict(snap.named_pose(args.name)) if args.name else {}
    pose.update(parse_pose(args.joint))
    pose = pose or None
    if args.what == "find":
        out = rm.find(snap, a[0])
    elif args.what == "joints":
        out = rm.joints(snap)
    elif args.what in ("box", "axes"):
        out = getattr(rm, args.what)(snap, rm.resolve(snap, a[0]), pose)
    elif args.what == "planes":
        out = rm.planes(snap, rm.resolve(snap, a[0]), pose, args.normal)
    elif args.what == "distance":
        out = rm.distance(snap, rm.resolve(snap, a[0]), rm.resolve(snap, a[1]), pose)
    else:
        try:
            mm = float(a[1])
        except ValueError:
            raise JigError("bad_value", f"{a[1]!r} is not a distance in mm", fix="jig snapshot measure DIR near OCC 10") from None
        out = rm.near(snap, rm.resolve(snap, a[0]), mm, pose)
    return {"ok": True, "pose": pose or {}, **out}


def _bench(args: argparse.Namespace) -> dict:
    from jig.snapshot.bench import bench

    return bench(args.dir, formats=not args.no_formats)


def _prepare(args: argparse.Namespace) -> dict:
    from jig.snapshot.prepare import prepare

    return {"ok": True, **prepare(args.dir)}
