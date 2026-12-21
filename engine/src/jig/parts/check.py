"""Compare a snapshot's bought parts with their published dimensions.

For each component with a goBILDA or REV part number:

- **Overall size.** The entry's envelope dims (overall length, width, a diameter counted on two
  axes ...) are matched to the component's bounding box in its part frame, one box axis per
  published value, choosing the pairing with the smallest worst difference. The box is the source
  CAD's own (``Component.source``), or the coarse mesh's when the source gave none.
- **Mass**, where the vendor publishes one: the source CAD's mass, else body volume x density.
- **Bore spacing** (``holes=True``, channels only): the exact shape's 14 mm bores, counted and
  spaced along the channel (about 0.5 s per channel).

A comparison is within tolerance or it is a mismatch. A part number not in the library, or one
whose entry has nothing to compare with the box, is an unknown: never a pass. Box comparisons
use the part frame; a size that disagrees there is measured again in the part's own tightest box
(a part modelled at an angle in its frame), and is a mismatch only if that disagrees too.

A part number names a whole part. Pieces inside an assembly that carries the same number (a servo's
case, gears and stickers) are not compared with the whole part's size: such numbers are listed as
drawn in pieces, an unknown. Mass is not compared where a body has the design's default material,
which nobody chose.
"""

from __future__ import annotations

import itertools
import time

from jig.parts.library import DEFAULT_TOLERANCES, Entry, load_library, lookup

STATUSES = ("mismatch", "unknown", "pass")


def _box(comp) -> tuple[list[float] | None, str | None]:
    s = comp.source
    if s is not None:
        return [b - a for a, b in zip(s.bbox_min_mm, s.bbox_max_mm, strict=True)], "source CAD"
    g = comp.geometry
    if g is not None and g.mesh is not None:
        return [b - a for a, b in zip(g.mesh.bbox_min_mm, g.mesh.bbox_max_mm, strict=True)], "coarse mesh"
    return None, None


def _tight_box(shape) -> list[float]:
    """Extents of the shape's tightest box at any orientation (OpenCascade's optimal OBB)."""
    from OCP.Bnd import Bnd_OBB
    from OCP.BRepBndLib import BRepBndLib

    obb = Bnd_OBB()
    BRepBndLib.AddOBB_s(shape, obb, True, True, True)
    return [2 * obb.XHSize(), 2 * obb.YHSize(), 2 * obb.ZHSize()]


def _mass(comp) -> tuple[float | None, str | None]:
    if comp.source is not None and comp.source.mass_g:
        return float(comp.source.mass_g), "source CAD"
    if comp.bodies and all(b.mass_g for b in comp.bodies):
        return float(sum(b.mass_g for b in comp.bodies)), "source CAD (bodies)"
    if comp.bodies and all(b.volume_mm3 and b.density_g_per_cm3 for b in comp.bodies):
        return float(sum(b.volume_mm3 * b.density_g_per_cm3 / 1000.0 for b in comp.bodies)), "volume x density"
    return None, None


def match_envelope(expected: list[tuple[str, float]], extents: list[float]) -> list[tuple[str, float, float]]:
    """Pair each published size with a distinct box extent: the pairing with the smallest worst
    absolute difference (then smallest total). Returns [(dim, published, measured)]."""
    best = None
    for axes in itertools.permutations(range(len(extents)), len(expected)):
        diffs = [abs(extents[a] - v) for a, (_, v) in zip(axes, expected, strict=True)]
        key = (max(diffs), sum(diffs))
        if best is None or key < best[0]:
            best = (key, axes)
    return [(k, v, extents[a]) for a, (k, v) in zip(best[1], expected, strict=True)]


def _expected(entry: Entry) -> list[tuple[str, float]]:
    out = []
    for e in entry.envelope:
        v = entry.value(e["dim"])
        if isinstance(v, (int, float)):
            out += [(e["dim"], float(v))] * int(e.get("axes", 1))
    return out[:3]


def _bores(shape, entry: Entry, tol_mm: float) -> dict | None:
    """Count and spacing of the entry's bores along the longest axis of the shape."""
    from build123d import Compound

    from jig import measure

    dia = entry.value(entry.holes["diameter"])
    found = measure.holes(Compound(shape))
    found = found if isinstance(found, list) else found.get("holes", [])
    groups: dict[tuple, list] = {}
    for h in found:
        if abs(h["diameter_mm"] - dia) <= tol_mm:
            key = tuple(round(abs(c), 3) for c in h["axis"])
            groups.setdefault(key, []).append(h["center_mm"])
    if not groups:
        return {"count": 0, "spacings_mm": []}
    centres = max(groups.values(), key=len)
    spread = [max(c[i] for c in centres) - min(c[i] for c in centres) for i in range(3)]
    axis = spread.index(max(spread))
    pos = sorted({round(c[axis], 2) for c in centres})
    return {"count": len(pos), "spacings_mm": [round(b - a, 3) for a, b in itertools.pairwise(pos)]}


def check_component(comp, entry: Entry | None, *, tol: dict | None = None, shape_fn=None, exact_fn=None,
                    default_material: str | None = None) -> dict:
    """One component against its library entry. ``shape_fn()`` returns the exact part-frame shape
    and is only called for the bore check; ``exact_fn()`` returns it too, and is only called when the
    box disagrees, to measure the part at any orientation. ``default_material``: the design's."""
    tol = {**DEFAULT_TOLERANCES, **(tol or {})}
    sources = load_library()["sources"]
    pn = comp.part_number.sku if comp.part_number else None
    out = {"component": comp.id, "name": comp.name, "part_number": pn, "status": "unknown",
           "listed": bool(entry and entry.listed), "checks": [], "unknown": []}
    if entry is None:
        out["unknown"].append(f"{pn} is not in the parts library")
        return out

    def src(key):
        d = entry.dims.get(key) or {}
        s = sources.get(d.get("source"), {})
        return {"source": s.get("title"), "url": s.get("url"), **({"note": d["note"]} if d.get("note") else {})}

    exp = _expected(entry)
    box, box_from = _box(comp)
    if exp and box and exact_fn is not None and any(abs(m - v) > tol["length_mm"] for _, v, m in match_envelope(exp, box)):
        tight = _tight_box(exact_fn())
        if all(abs(m - v) <= tol["length_mm"] for _, v, m in match_envelope(exp, tight)):
            box, box_from = tight, "exact shape, at the angle it is modelled"
    if exp and box:
        worst: dict[str, tuple[float, float, float, int]] = {}  # dim -> (published, modelled, diff, axes)
        for dim, pub, meas in match_envelope(exp, box):
            diff = meas - pub
            prev = worst.get(dim)
            axes = 1 + (prev[3] if prev else 0)
            if prev is None or abs(diff) > abs(prev[2]):
                worst[dim] = (pub, meas, diff, axes)
            else:
                worst[dim] = (*prev[:3], axes)
        for dim, (pub, meas, diff, axes) in worst.items():
            # A diameter spans two box axes: one check, the worse of the two.
            out["checks"].append({"what": "size", "dim": dim, "published_mm": pub, "modelled_mm": round(meas, 3),
                                  "diff_mm": round(diff, 3), "tolerance_mm": tol["length_mm"],
                                  "ok": abs(diff) <= tol["length_mm"], "measured_from": box_from,
                                  **({"axes": axes} if axes > 1 else {}), **src(dim)})
    elif exp:
        out["unknown"].append("the component has no bounding box to compare")
    mass_pub = entry.value("mass_g")
    if isinstance(mass_pub, (int, float)):
        m, m_from = _mass(comp)
        if default_material and any(b.material == default_material for b in comp.bodies):
            out["unknown"].append(f"published mass not compared: its material is the design's default ({default_material})")
        elif m is None:
            out["unknown"].append("published mass not compared: the component has no mass or material")
        else:
            frac = (m - mass_pub) / mass_pub
            out["checks"].append({"what": "mass", "dim": "mass_g", "published_g": mass_pub, "modelled_g": round(m, 2),
                                  "diff_fraction": round(frac, 3), "tolerance_fraction": tol["mass_fraction"],
                                  "ok": abs(frac) <= tol["mass_fraction"], "measured_from": m_from, **src("mass_g")})
    if shape_fn is not None and entry.holes:
        pitch, count = entry.value(entry.holes["pitch"]), entry.value(entry.holes["count"])
        if pitch is not None or count is not None:
            b = _bores(shape_fn(), entry, tol["pitch_mm"])
            if count is not None:
                out["checks"].append({"what": "bores", "dim": entry.holes["count"], "published": count,
                                      "modelled": b["count"], "ok": b["count"] == count, "measured_from": "exact shape",
                                      **src(entry.holes["count"])})
            if pitch is not None and b["spacings_mm"]:
                worst = max(b["spacings_mm"], key=lambda s: abs(s - pitch))
                out["checks"].append({"what": "bores", "dim": entry.holes["pitch"], "published_mm": pitch,
                                      "modelled_mm": worst, "diff_mm": round(worst - pitch, 3),
                                      "tolerance_mm": tol["pitch_mm"], "ok": abs(worst - pitch) <= tol["pitch_mm"],
                                      "measured_from": "exact shape (worst spacing)", **src(entry.holes["pitch"])})
    if not entry.listed:
        out["unknown"].append(f"{pn} is not listed in a vendor source; only the {entry.name} family's sizes were compared")
    if not out["checks"] and not out["unknown"]:
        out["unknown"].append("the library has no published overall size or mass for this part")
    if any(not c["ok"] for c in out["checks"]):
        out["status"] = "mismatch"
    elif out["checks"] and not out["unknown"]:
        out["status"] = "pass"
    return out


def pieces(snap) -> dict[str, str]:
    """Occurrences that are one piece of a part drawn as an assembly: {occurrence: the assembly's
    occurrence id}. The assembly carries the same part number and holds other geometry too."""
    occs, comps = snap.occurrences, snap.components
    holds: dict[str, int] = {}  # occurrences with bodies at or under each one
    for o in occs.values():
        if comps[o.component].bodies:
            p = o.id
            while p is not None:
                holds[p] = holds.get(p, 0) + 1
                p = occs[p].parent
    out = {}
    for o in occs.values():
        pn = comps[o.component].part_number
        if pn is None or not comps[o.component].bodies:
            continue
        p = o.parent
        while p is not None:
            up = comps[occs[p].component].part_number
            if up is not None and up.sku == pn.sku and holds[p] > 1:
                out[o.id] = p
            p = occs[p].parent
    return out


def check_snapshot(snap, *, holes: bool = False, tol: dict | None = None, occurrences=None) -> dict:
    """Every component with a part number, checked once (results list its occurrences). With
    ``occurrences``, only components that have one of those occurrences (and only those listed)."""
    t0 = time.perf_counter()
    keep = None if occurrences is None else set(occurrences)
    occ: dict[str, list[str]] = {}
    for o in snap.structure.occurrences:
        if keep is None or o.id in keep:
            occ.setdefault(o.component, []).append(o.id)
    results, no_pn, in_pieces = [], 0, {}
    piece = pieces(snap)
    for comp in snap.components.values():
        if comp.id not in occ or not comp.bodies:
            continue
        if comp.part_number is None:
            no_pn += 1
            continue
        part_of = [piece[o] for o in occ[comp.id] if o in piece]
        if part_of:
            in_pieces.setdefault(comp.part_number.sku, set()).update(part_of)
            occ[comp.id] = [o for o in occ[comp.id] if o not in piece]
            if not occ[comp.id]:
                continue
        entry = lookup(comp.part_number.sku)
        shape_fn = (lambda cid=comp.id: snap.local_shape(cid)) if holes else None
        r = check_component(comp, entry, tol=tol, shape_fn=shape_fn, exact_fn=lambda cid=comp.id: snap.local_shape(cid),
                            default_material=snap.manifest.default_material)
        r["occurrences"] = occ[comp.id]
        results.append(r)
    results.sort(key=lambda r: (STATUSES.index(r["status"]), r["part_number"] or "", r["component"]))
    counts = {s: sum(r["status"] == s for r in results) for s in STATUSES}
    return {"counts": {**counts, "no_part_number": no_pn, "drawn_in_pieces": len(in_pieces)},
            "drawn_in_pieces": {k: sorted(v) for k, v in sorted(in_pieces.items())}, "tolerance": {**DEFAULT_TOLERANCES, **(tol or {})},
            "holes_checked": holes, "results": results, "time_s": round(time.perf_counter() - t0, 3)}


def _summary(r: dict, bad: list[dict]) -> str:
    c = bad[0]
    if c["what"] == "mass":
        return (f"{r['name']} weighs {c['modelled_g']:g} g in the CAD; {r['part_number']} is published at "
                f"{c['published_g']:g} g ({c['diff_fraction']:+.0%}). Check its material or model.")
    if "published_mm" in c:
        return (f"{r['name']} is modelled {c['modelled_mm']:g} mm where {r['part_number']} is published at "
                f"{c['published_mm']:g} mm ({c['dim']}, {c['diff_mm']:+g} mm). Checks that use this part's size "
                f"may not match the real robot.")
    return f"{r['name']} has {c['modelled']} bores where {r['part_number']} has {c['published']}."


def audit_findings(snap, *, holes: bool = False, tol: dict | None = None,
                   occurrences=None) -> tuple[list[dict], list[dict], dict]:
    """The check as audit findings and unknowns, in jig.audit.report's shapes, plus what was checked
    (jig.audit's "parts" check). A part whose modelled size or mass disagrees with its published one
    is a finding. Part numbers the library does not list are one grouped unknown, numbers listed:
    never a pass. Any other part that could not be compared is an unknown of its own."""
    from jig.audit.report import finding, unknown

    rep = check_snapshot(snap, holes=holes, tol=tol, occurrences=occurrences)
    findings, unknowns = [], []
    missing = [r for r in rep["results"] if r["status"] == "unknown" and (r["part_number"] is not None)
               and (lookup(r["part_number"]) is None or not r["listed"])]
    if missing:
        nums = sorted({r["part_number"] for r in missing})
        occs = [o for r in missing for o in r["occurrences"]]
        unknowns.append(unknown(
            "parts", "parts_not_in_library",
            f"{len(nums)} part number(s) not listed in the parts library, so their sizes were not checked against "
            f"the vendor's: {', '.join(nums)}. Add them to the library (scripts/build_parts_library.py) or check them by hand.",
            parts=occs, names=[snap.occurrences[o].name for o in occs], numbers={"part_numbers": nums},
            reason="not in the parts library"))
    gone = {id(r) for r in missing}
    if rep["drawn_in_pieces"]:
        nums = list(rep["drawn_in_pieces"])
        occs = [o for v in rep["drawn_in_pieces"].values() for o in v]
        unknowns.append(unknown(
            "parts", "parts_drawn_in_pieces",
            f"{len(nums)} part number(s) are drawn as assemblies of several pieces, whose overall size was not "
            f"compared with the vendor's: {', '.join(nums)}.",
            parts=occs, names=[snap.occurrences[o].name for o in occs], numbers={"part_numbers": nums},
            reason="drawn as an assembly of pieces"))
    for r in rep["results"]:
        names = [snap.occurrences[o].name for o in r["occurrences"]]
        if r["status"] == "mismatch":
            bad = [c for c in r["checks"] if not c["ok"]]
            numbers, size = {}, 0.0
            for c in bad:
                if "published_mm" in c:
                    numbers[f"{c['dim']}_published"] = c["published_mm"]
                    numbers[f"{c['dim']}_modelled"] = c["modelled_mm"]
                    numbers[f"{c['dim']}_diff_mm"] = c["diff_mm"]
                    size = max(size, abs(c["diff_mm"]))
                elif "published_g" in c:
                    numbers.update(mass_published_g=c["published_g"], mass_modelled_g=c["modelled_g"])
                else:
                    numbers.update(bores_published=c["published"], bores_modelled=c["modelled"])
            only_mass = all(c["what"] == "mass" for c in bad)
            findings.append(finding(
                "parts", "note" if only_mass else "warning", "measured", r["occurrences"], names,
                _summary(r, bad), numbers=numbers,
                limit={"tolerance_mm": rep["tolerance"]["length_mm"], "mass_tolerance_fraction": rep["tolerance"]["mass_fraction"]},
                size=size))
        elif r["status"] == "unknown" and id(r) not in gone:
            unknowns.append(unknown(
                "parts", "part_not_checked", f"{r['name']}: {'; '.join(r['unknown'])}.",
                parts=r["occurrences"], names=names, reason=r["unknown"][0]))
    checked = {"parts_checked": len(rep["results"]), **rep["counts"], "not_in_library": len(missing),
               "holes_checked": holes, "time_s": rep["time_s"]}
    return findings, unknowns, checked
