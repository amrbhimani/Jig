"""`jig render`: pictures of a .brep, .step or .stl file, or of a robot snapshot."""

from __future__ import annotations

import time
from pathlib import Path

from jig.core import JigError

SHADED = ("iso", "front", "top", "right", "back", "left", "bottom")
CHOICES = SHADED + ("sheet", "drawing")


def register(subparsers) -> None:
    p = subparsers.add_parser("render", help="pictures of a part (shaded views, contact sheet, "
                              "labelled line drawing) or of a robot snapshot at any pose")
    p.add_argument("file", nargs="?", help=".brep, .step or .stl file")
    p.add_argument("--snapshot", metavar="DIR", help="draw a robot snapshot instead of a file")
    p.add_argument("--pose", nargs="+", default=[], metavar="JOINT=VALUE",
                   help="joint values (mm or deg), e.g. Lift=100 Turret=90")
    p.add_argument("--focus", nargs="+", default=[], metavar="NAME",
                   help="occurrence ids or names (a subsystem name selects all inside it): "
                        "drawn in colour among the ghosted robot")
    p.add_argument("--near", metavar="X,Y,Z,RADIUS", help="only the parts near a point (mm)")
    p.add_argument("--show-hidden", action="store_true",
                   help="draw parts hidden in the CAD's saved view (hatched)")
    p.add_argument("--color-by", choices=("subsystem", "material"), default=None,
                   help="colour parts by subsystem or material, with a legend")
    p.add_argument("--strip", metavar="JOINT",
                   help="pose strip: the same view at several values of this joint")
    p.add_argument("--strip-values", nargs="+", type=float, default=None, metavar="V",
                   help="joint values for the strip (default: 5 across its limits)")
    p.add_argument("--views", nargs="+", default=None, choices=CHOICES, metavar="VIEW",
                   help=f"any of {', '.join(CHOICES)} (default for a file: iso front top right "
                        "sheet; for a snapshot: iso front top sheet)")
    p.add_argument("--out", default="renders", help="output folder (default: renders)")
    p.add_argument("--size", type=int, default=1024, help="picture size in px")
    p.add_argument("--name", default=None, help="file name prefix (default: input name)")
    p.set_defaults(func=run)


def run(args) -> dict:
    if getattr(args, "snapshot", None):
        return _run_snapshot(args)
    if not args.file:
        raise JigError("nothing_to_draw", "give a part file or --snapshot DIR")
    t0 = time.perf_counter()
    import build123d  # noqa: F401  (load the kernel first so its cost is reported apart)

    t_kernel = time.perf_counter() - t0
    from jig.render.drawing import line_drawing
    from jig.render.items import Item
    from jig.render.views import standard_views

    views = args.views or ["iso", "front", "top", "right", "sheet"]
    path = Path(args.file)
    if not path.exists():
        raise JigError("file_not_found", f"no file at {path}", path=str(path))
    name = args.name or path.stem
    t1 = time.perf_counter()
    item = Item(path, name)
    if path.suffix.lower() != ".stl":
        item.shape  # noqa: B018  (load now, so load time is reported on its own)
    item.mesh()
    t_load = time.perf_counter() - t1
    pictures = []
    shaded = [v for v in views if v in SHADED]
    if shaded or "sheet" in views:
        r = standard_views(item, args.out, views=shaded or ["iso", "front", "top", "right"],
                           size_px=args.size, sheet="sheet" in views, name=name)
        pictures += r["pictures"]
    if "drawing" in views:
        r = line_drawing(item, args.out, name=name, size_px=args.size)
        pictures += r["pictures"]
    return {"ok": True, "file": str(path), "pictures": pictures, "kernel_import_s": t_kernel,
            "load_s": t_load, "time_s": time.perf_counter() - t0}


def _run_snapshot(args) -> dict:
    t0 = time.perf_counter()
    from jig.render.robot import parse_pose, pose_strip, render_snapshot
    from jig.snapshot.loader import load

    snap = load(args.snapshot)
    pose = parse_pose(args.pose)
    name = args.name or "robot"
    views = args.views or ["iso", "front", "top", "sheet"]
    near = None
    if args.near:
        try:
            near = [float(v) for v in args.near.split(",")]
        except ValueError:
            near = []
        if len(near) != 4:
            raise JigError("bad_option", "--near takes x,y,z,radius in mm", value=args.near)
    if args.strip:
        shaded = [v for v in views if v in SHADED]
        r = pose_strip(snap, args.strip, Path(args.out) / f"{name}_strip_{args.strip}.png",
                       values=args.strip_values, view=shaded[0] if shaded else "iso",
                       base_pose=pose, focus=args.focus or None, show_hidden=args.show_hidden)
        return {"ok": True, **r, "total_s": time.perf_counter() - t0}
    r = render_snapshot(snap, args.out, views=[v for v in views if v in SHADED] or ["iso"],
                        pose=pose, focus=args.focus or None, near=near,
                        show_hidden=args.show_hidden, color_by=args.color_by,
                        size_px=args.size, name=name, sheet="sheet" in views)
    return {"ok": True, "snapshot": str(args.snapshot), **r, "total_s": time.perf_counter() - t0}
