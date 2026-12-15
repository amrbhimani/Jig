"""`jig measure`: exact measurements of a part file, STEP or BREP, as one JSON document."""

from __future__ import annotations

from jig.core import JigError


def _floats(text: str, n: int, what: str) -> list[float]:
    try:
        vals = [float(v) for v in text.split(",")]
    except ValueError:
        vals = []
    if len(vals) != n:
        raise JigError("bad_value", f"{what}: expected {n} numbers separated by commas, got {text!r}")
    return vals


def _section_args(text: str):
    t = text.strip().lower()
    if "=" in t and t[0] in "xyz":
        axis, _, val = t.partition("=")
        v = float(val)
        normal = {"x": (1, 0, 0), "y": (0, 1, 0), "z": (0, 0, 1)}[axis.strip()]
        return tuple(c * v for c in normal), normal
    vals = _floats(text, 6, "--section")
    return tuple(vals[:3]), tuple(vals[3:])


def _measure(args) -> dict:
    from jig import measure as m
    from jig.part.cli import parse_sets

    shape = m.load_shape(args.file, parse_sets(args.set))
    out = {"ok": True, "file": args.file, **m.summary(shape, args.density)}
    if args.holes:
        out["holes"] = m.holes(shape)["holes"]
    if args.min_wall:
        out["min_wall"] = m.min_wall(shape, spacing_mm=args.wall_spacing)
    if args.point:
        out["points"] = [m.point_inside(shape, _floats(p, 3, "--point")) for p in args.point]
    if args.distance:
        other = m.load_shape(args.distance)
        out["distance"] = m.min_distance(shape, other)
    if args.section:
        out["sections"] = [m.section(shape, *_section_args(s)) for s in args.section]
    return out


def register(sub) -> None:
    p = sub.add_parser("measure", help="exact measurements: volume, box, mass, holes, wall, distance, sections")
    p.add_argument("file", help="part .yaml (built natively), .step or .brep")
    p.add_argument("--set", action="append", metavar="NAME=VALUE", help="override a part parameter")
    p.add_argument("--density", type=float, metavar="G_PER_CM3", help="material density for mass properties")
    p.add_argument("--holes", action="store_true", help="list round holes")
    p.add_argument("--min-wall", action="store_true", help="thinnest wall (approximate, by rays)")
    p.add_argument("--wall-spacing", type=float, default=1.0, metavar="MM", help="sample spacing for --min-wall")
    p.add_argument("--point", action="append", metavar="X,Y,Z", help="is this point inside? (repeatable)")
    p.add_argument("--distance", metavar="FILE", help="minimum distance to another part or shape file")
    p.add_argument("--section", action="append", metavar="z=5 | ox,oy,oz,nx,ny,nz",
                   help="section properties of a planar cut (repeatable)")
    p.set_defaults(func=_measure)
