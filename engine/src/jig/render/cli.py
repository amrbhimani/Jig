"""`jig render`: pictures of a .brep or .step file."""

from __future__ import annotations

import time
from pathlib import Path

from jig.core import JigError

SHADED = ("iso", "front", "top", "right", "back", "left", "bottom")
CHOICES = SHADED + ("sheet", "drawing")


def register(subparsers) -> None:
    p = subparsers.add_parser("render", help="pictures of a part: shaded views, contact "
                              "sheet, labelled line drawing (PNG)")
    p.add_argument("file", help=".brep, .step or .stl file")
    p.add_argument("--views", nargs="+", default=["iso", "front", "top", "right", "sheet"],
                   choices=CHOICES, metavar="VIEW",
                   help=f"any of {', '.join(CHOICES)} (default: iso front top right sheet)")
    p.add_argument("--out", default="renders", help="output folder (default: renders)")
    p.add_argument("--size", type=int, default=1024, help="picture size in px")
    p.add_argument("--name", default=None, help="file name prefix (default: input name)")
    p.set_defaults(func=run)


def run(args) -> dict:
    t0 = time.perf_counter()
    import build123d  # noqa: F401  (load the kernel first so its cost is reported apart)

    t_kernel = time.perf_counter() - t0
    from jig.render.drawing import line_drawing
    from jig.render.items import Item
    from jig.render.views import standard_views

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
    shaded = [v for v in args.views if v in SHADED]
    if shaded or "sheet" in args.views:
        r = standard_views(item, args.out, views=shaded or ["iso", "front", "top", "right"],
                           size_px=args.size, sheet="sheet" in args.views, name=name)
        pictures += r["pictures"]
    if "drawing" in args.views:
        r = line_drawing(item, args.out, name=name, size_px=args.size)
        pictures += r["pictures"]
    return {"ok": True, "file": str(path), "pictures": pictures, "kernel_import_s": t_kernel,
            "load_s": t_load, "time_s": time.perf_counter() - t0}
