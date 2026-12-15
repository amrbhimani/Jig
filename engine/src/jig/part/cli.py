"""`jig build`: build a part file natively and report what came out."""

from __future__ import annotations

from jig.core import JigError


def parse_sets(items: list[str] | None) -> dict:
    out = {}
    for it in items or []:
        name, eq, value = it.partition("=")
        if not eq or not name.strip():
            raise JigError("bad_set", f"--set {it!r}: write it as name=value, e.g. --set plate_t=5", value=it)
        out[name.strip()] = value.strip()
    return out


def _build(args) -> dict:
    from jig.part import build

    r = build(args.part, parse_sets(args.set))
    out = {"ok": True, **r.summary(), "params": r.params}
    if args.features:
        out["feature_list"] = [
            {"name": f.name, "kind": f.kind, "volume_mm3": f.metrics["volume_mm3"], "faces": f.metrics["faces"],
             "time_s": f.time_s}
            for f in r.features
        ]
    if args.step or args.brep:
        from build123d import export_brep, export_step

        shape = r.shape()
        if args.step:
            export_step(shape, args.step)
            out["step"] = args.step
        if args.brep:
            export_brep(shape, args.brep)
            out["brep"] = args.brep
    return out


def register(sub) -> None:
    p = sub.add_parser("build", help="build a part file natively (volume, bounding box, faces, timings)")
    p.add_argument("part", help="part .yaml file")
    p.add_argument("--set", action="append", metavar="NAME=VALUE", help="override a parameter (repeatable)")
    p.add_argument("--features", action="store_true", help="also list each feature's volume and faces")
    p.add_argument("--step", metavar="PATH", help="write the result as STEP")
    p.add_argument("--brep", metavar="PATH", help="write the result as BREP")
    p.set_defaults(func=_build)
