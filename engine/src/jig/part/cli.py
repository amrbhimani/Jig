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

        for p in (args.step, args.brep):
            if p:
                _check_output(p)
        shape = r.shape()
        if args.step:
            _write(lambda: export_step(shape, args.step), args.step, "step_write_failed", "STEP")
            out["step"] = args.step
        if args.brep:
            _write(lambda: export_brep(shape, args.brep), args.brep, "brep_write_failed", "BREP")
            out["brep"] = args.brep
    return out


def _check_output(path: str) -> None:
    """An output path must be a file in a folder that exists: say so before building, not after."""
    from pathlib import Path

    p = Path(path)
    if p.is_dir():
        raise JigError("is_a_folder", f"{path} is a folder; give the file to write", path=path,
                       fix=f"give a file name inside it, e.g. {p / 'part.brep'}")
    if not p.parent.is_dir():
        raise JigError("folder_not_found", f"the folder {p.parent} does not exist", path=path,
                       fix=f"make the folder first (mkdir -p '{p.parent}') or write somewhere that exists")


def _write(do, path: str, code: str, kind: str) -> None:
    """Write a file and check it is there: build123d's writers can fail without raising."""
    from pathlib import Path

    try:
        ok = do()
    except Exception as e:  # noqa: BLE001 - the writer's own failure, reported with its reason
        ok, why = False, f"{type(e).__name__}: {e}"
    else:
        why = "the writer reported a failure"
    p = Path(path)
    if ok is False or not p.is_file() or p.stat().st_size == 0:
        raise JigError(code, f"the {kind} file {path} could not be written ({why})", path=path,
                       fix="check that the folder can be written and that there is free disk space")


def register(sub) -> None:
    p = sub.add_parser("build", help="build a part file natively (volume, bounding box, faces, timings)")
    p.add_argument("part", help="part .yaml file")
    p.add_argument("--set", action="append", metavar="NAME=VALUE", help="override a parameter (repeatable)")
    p.add_argument("--features", action="store_true", help="also list each feature's volume and faces")
    p.add_argument("--step", metavar="PATH", help="write the result as STEP")
    p.add_argument("--brep", metavar="PATH", help="write the result as BREP")
    p.set_defaults(func=_build)
