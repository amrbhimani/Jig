"""`jig export`: write a part to STEP, STL, 3MF or BREP and check it by re-importing."""

from __future__ import annotations

import time
from pathlib import Path

from jig.core import JigError

FORMATS = ("step", "stl", "3mf", "brep")


def register(subparsers) -> None:
    p = subparsers.add_parser("export", help="write a .brep/.step part as STEP, STL, 3MF or "
                              "BREP, then re-import it and compare volume and bounding box")
    p.add_argument("file", help=".brep or .step file")
    p.add_argument("--to", required=True, choices=FORMATS, help="output format")
    p.add_argument("-o", "--output", default=None, help="output path (default: next to input)")
    p.add_argument("--tolerance-mm", type=float, default=None,
                   help="mesh tolerance for STL and 3MF (default: 0.02%% of the part size)")
    p.add_argument("--name", default=None, help="body name (default: input name)")
    p.set_defaults(func=run)

    q = subparsers.add_parser("plate", help="lay parts out on a print bed, each in its print "
                              "orientation, and write one 3MF (or STEP) for the plate")
    q.add_argument("parts", nargs="+", help=".yaml part files (their print_orientation is "
                   "used), .brep or .step files; NAME=N after a file prints N copies")
    q.add_argument("--bed-mm", nargs="+", type=float, required=True, metavar="MM",
                   help="bed size x y [z] in mm, e.g. 256 256 256")
    q.add_argument("-o", "--output", default="plate.3mf", help="output .3mf or .step")
    q.add_argument("--spacing-mm", type=float, default=5.0, help="gap between parts (mm)")
    q.set_defaults(func=run_plate)


def run(args) -> dict:
    t0 = time.perf_counter()
    from jig.export.formats import SUFFIX, round_trip
    from jig.render.mesh import load_shape

    src = Path(args.file)
    if not src.exists():
        raise JigError("file_not_found", f"no file at {src}", path=str(src))
    shape = load_shape(src)
    out = Path(args.output) if args.output else src.with_suffix(SUFFIX[args.to])
    if out.resolve() == src.resolve():
        raise JigError("same_file", "output would overwrite the input", path=str(src))
    kw = {"tolerance_mm": args.tolerance_mm} if args.to in ("stl", "3mf") else {}
    r = round_trip([(args.name or src.stem, shape)], out, args.to, **kw)
    return {"ok": True, **r, "total_s": time.perf_counter() - t0}


def run_plate(args) -> dict:
    t0 = time.perf_counter()
    from jig.export.plate import check_plate, export_plate

    parts = []
    for a in args.parts:
        if "=" in a and not Path(a).exists():
            f, n = a.rsplit("=", 1)
            parts.append({"path": f, "copies": int(n)})
        else:
            parts.append({"path": a})
    for p in parts:
        if not Path(p["path"]).exists():
            raise JigError("file_not_found", f"no file at {p['path']}", path=p["path"])
    r = export_plate(parts, args.output, args.bed_mm, spacing_mm=args.spacing_mm)
    r["check"] = check_plate(r["path"], args.bed_mm, args.spacing_mm)
    return {"ok": not r["check"]["problems"], **r, "total_s": time.perf_counter() - t0}
