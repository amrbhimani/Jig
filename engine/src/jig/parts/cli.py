"""`jig parts`: look up published dimensions by part number; check a snapshot's bought parts."""

from __future__ import annotations

import time


def register(subparsers) -> None:
    p = subparsers.add_parser("parts", help="published dimensions of goBILDA and REV parts, and a check of "
                              "a snapshot's bought parts against them")
    sub = p.add_subparsers(dest="parts_command", required=True)
    q = sub.add_parser("lookup", help="the published dimensions of a part number, each with its source")
    q.add_argument("part_number", help="a part number such as 1120-0015-0384 or REV-41-1300, or a name "
                   "that contains one")
    q.set_defaults(func=_lookup)
    c = sub.add_parser("check", help="compare every part-numbered component's size (and mass, where "
                       "published) with the library; unknown part numbers are reported, never passed")
    c.add_argument("snapshot", help="snapshot folder")
    c.add_argument("--holes", action="store_true", help="also count and space the bores of channels "
                   "(exact shapes; about 0.5 s per channel)")
    c.add_argument("--tolerance-mm", type=float, default=None, help="size tolerance (default 0.5)")
    c.add_argument("--mass-tolerance", type=float, default=None,
                   help="mass tolerance as a fraction (default 0.15)")
    c.add_argument("--all", action="store_true", help="list passing parts too (default: mismatches "
                   "and unknowns only)")
    c.set_defaults(func=_check)


def _lookup(args) -> dict:
    from jig.parts.library import lookup_dict

    return {"ok": True, **lookup_dict(args.part_number)}


def _check(args) -> dict:
    from jig.parts.check import check_snapshot
    from jig.snapshot.loader import load

    t0 = time.perf_counter()
    tol = {}
    if args.tolerance_mm is not None:
        tol["length_mm"] = args.tolerance_mm
    if args.mass_tolerance is not None:
        tol["mass_fraction"] = args.mass_tolerance
    rep = check_snapshot(load(args.snapshot), holes=args.holes, tol=tol)
    if not args.all:
        rep["results"] = [r for r in rep["results"] if r["status"] != "pass"]
    return {"ok": True, "status": "fail" if rep["counts"]["mismatch"] else "pass", **rep,
            "total_s": round(time.perf_counter() - t0, 3)}
