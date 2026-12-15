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
