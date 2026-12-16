"""A whole print plate in one file: each part turned to its print orientation, set on the
bed (z = 0) and laid out without overlap inside the printer's bed, written as 3MF or STEP."""

from __future__ import annotations

import time
from pathlib import Path

import numpy as np

from jig.core import JigError

DOWN = np.array([0.0, 0.0, -1.0])


def _unit(v, what: str) -> np.ndarray:
    a = np.asarray(v, dtype=np.float64).reshape(3)
    n = np.linalg.norm(a)
    if n < 1e-9:
        raise JigError("bad_orientation", f"{what} has zero length", value=list(map(float, a)))
    return a / n


def orientation_matrix(bed_normal=(0, 0, -1), bed_x=None) -> np.ndarray:
    """Rotation (3x3) taking the part frame to the bed frame: `bed_normal` (the part-frame
    direction that points down into the bed) goes to -Z, and `bed_x` (optional, square to it)
    to +X. The same convention as the brief's print_orientation."""
    n = _unit(bed_normal, "bed_normal")
    if bed_x is None:
        # any x square to the normal: the part frame's X, Y or Z, whichever is most square
        cand = np.eye(3)[np.argsort(np.abs(np.eye(3) @ n))]
        x = cand[0] - (cand[0] @ n) * n
    else:
        x = _unit(bed_x, "bed_x")
        if abs(x @ n) > 1e-6:
            raise JigError("bad_orientation", "bed_x must be square to bed_normal",
                           bed_normal=n.tolist(), bed_x=x.tolist())
    x = x / np.linalg.norm(x)
    # rows: where the bed's X, Y, Z axes point in the part frame
    z_part = -n
    y_part = np.cross(z_part, x)
    return np.stack([x, y_part, z_part])


def _part_file(path: Path):
    """Build a .yaml part file; its optional top-level `print_orientation` ({bed_normal,
    bed_x}) is read here, since the part format itself has no such field yet."""
    from jig.part import build
    from jig.part.schema import read_yaml  # YAML 1.2 booleans, as the part loader reads

    data = read_yaml(path.read_text(encoding="utf-8"))
    po = data.pop("print_orientation", None) if isinstance(data, dict) else None
    shape = build(data).shape()
    return shape, po, data.get("name") or path.stem


def _entries(parts) -> list[dict]:
    from jig.render.mesh import load_shape

    if isinstance(parts, (str, Path, dict)) or hasattr(parts, "wrapped"):
        parts = [parts]
    out = []
    for i, p in enumerate(parts):
        e = dict(p) if isinstance(p, dict) else {"shape": p}
        src = e.pop("shape", None) or e.pop("path", None) or e.pop("geom", None)
        po = e.get("print_orientation")
        name = e.get("name")
        if isinstance(src, (str, Path)):
            sp = Path(src)
            if sp.suffix.lower() in (".yaml", ".yml"):
                src, file_po, file_name = _part_file(sp)
                po = po or file_po
                name = name or file_name
            else:
                name = name or sp.stem
                src = load_shape(sp)
        if src is None or not hasattr(src, "wrapped"):
            raise JigError("bad_shape", "a plate entry needs a shape, a .brep/.step path or a "
                           ".yaml part file", index=i)
        po = po or {}
        if hasattr(po, "bed_normal"):  # a brief's PrintOrientation
            po = {"bed_normal": po.bed_normal, "bed_x": po.bed_x}
        copies = int(e.get("copies", 1))
        if copies < 1:
            raise JigError("bad_option", "copies must be at least 1", part=name, copies=copies)
        for k in range(copies):
            out.append({"name": (name or f"part{i + 1}") + (f" #{k + 1}" if copies > 1 else ""),
                        "shape": src, "bed_normal": po.get("bed_normal", (0, 0, -1)),
                        "bed_x": po.get("bed_x"), "fixed_x": po.get("bed_x") is not None})
    if not out:
        raise JigError("nothing_to_export", "no parts given for the plate")
    return out


def _transform(shape, m4):
    import build123d as bd
    from OCP.gp import gp_Trsf

    t = gp_Trsf()
    t.SetValues(*[float(v) for v in m4[:3].reshape(12)])
    return shape.moved(bd.Location(t))


def _pack(sizes, bed_w, bed_d, gap, can_turn):
    """Shelf packing of footprints (w, d), tallest-first, turning a part a quarter turn when
    that helps it fit. Returns [(x, y, turned)] (front-left corners) or the indices that do
    not fit."""
    order = sorted(range(len(sizes)), key=lambda i: -max(sizes[i]) if can_turn[i] else -sizes[i][1])
    pos: dict[int, tuple[float, float, bool]] = {}
    shelves: list[list[float]] = []  # [y, depth, x_used]
    y_top = gap
    missing = []
    for i in order:
        w, d = sizes[i]
        opts = [(w, d, False)] + ([(d, w, True)] if can_turn[i] and abs(w - d) > 1e-9 else [])
        if can_turn[i] and d > w:  # lay long parts along x so shelves stay shallow
            opts.reverse()
        placed = False
        for sh in shelves:
            for ww, dd, turned in opts:
                if sh[2] + ww + gap <= bed_w and dd <= sh[1] + 1e-9:
                    pos[i] = (sh[2], sh[0], turned)
                    sh[2] += ww + gap
                    placed = True
                    break
            if placed:
                break
        if not placed:
            for ww, dd, turned in opts:
                if gap + ww + gap <= bed_w + 1e-9 and y_top + dd + gap <= bed_d + 1e-9:
                    shelves.append([y_top, dd, gap + ww + gap])
                    pos[i] = (gap, y_top, turned)
                    y_top += dd + gap
                    placed = True
                    break
        if not placed:
            missing.append(i)
    return pos, missing


def layout_plate(parts, bed_mm, *, spacing_mm: float = 5.0) -> list[dict]:
    """Orient every part for printing and lay them out on the bed (origin at the bed's front
    left corner, z = 0 the bed). Returns per part: name, shape (placed), matrix (4x4, part
    frame to bed), footprint_mm, height_mm, turned."""
    bed = np.asarray(bed_mm, dtype=np.float64).reshape(-1)
    if len(bed) == 2:
        bed = np.r_[bed, np.inf]
    if len(bed) != 3 or np.any(bed[:2] <= 0):
        raise JigError("bad_bed", "bed_mm is [x, y] or [x, y, z] in mm", bed_mm=list(map(float, bed)))
    ents = _entries(parts)
    sizes, oriented = [], []
    for e in ents:
        r = orientation_matrix(e["bed_normal"], e["bed_x"])
        m = np.eye(4)
        m[:3, :3] = r
        s = _transform(e["shape"], m)
        bb = s.bounding_box()
        lo, hi = np.array(tuple(bb.min)), np.array(tuple(bb.max))
        oriented.append((m, lo, hi))
        sizes.append((hi[0] - lo[0], hi[1] - lo[1]))
        if hi[2] - lo[2] > bed[2] + 1e-9:
            raise JigError("part_too_tall", f"{e['name']} is {hi[2] - lo[2]:.1f} mm tall printed "
                           f"this way; the printer takes {bed[2]:g} mm", part=e["name"],
                           height_mm=float(hi[2] - lo[2]), bed_z_mm=float(bed[2]))
    pos, missing = _pack(sizes, bed[0], bed[1], spacing_mm, [not e["fixed_x"] for e in ents])
    if missing:
        raise JigError("plate_too_small", "not every part fits on one plate",
                       bed_mm=bed[:2].tolist(), spacing_mm=spacing_mm,
                       not_placed=[{"part": ents[i]["name"], "footprint_mm": list(sizes[i])}
                                   for i in missing],
                       placed=len(pos))
    out = []
    for i, e in enumerate(ents):
        m, lo, hi = oriented[i]
        x, y, turned = pos[i]
        turn = np.eye(4)
        if turned:  # quarter turn about z, then back into the positive quadrant
            turn[:3, :3] = [[0, -1, 0], [1, 0, 0], [0, 0, 1]]
        m2 = turn @ m
        corners = np.array([[a, b, c] for a in (lo[0], hi[0]) for b in (lo[1], hi[1])
                            for c in (lo[2], hi[2])])
        rc = corners @ turn[:3, :3].T
        shift = np.array([x, y, 0.0]) - rc.min(axis=0)
        m2[:3, 3] += shift
        placed = _transform(e["shape"], m2)
        bb = placed.bounding_box()
        out.append({"name": e["name"], "shape": placed, "matrix": m2,
                    "footprint_mm": [bb.size.X, bb.size.Y], "height_mm": bb.size.Z,
                    "min_mm": list(bb.min), "max_mm": list(bb.max),
                    "turned": bool(turned)})
    return out


def export_plate(parts, path, bed_mm, *, spacing_mm: float = 5.0, fmt: str | None = None,
                 tolerance_mm: float | None = None, estimate: dict | None = None) -> dict:
    """Write a whole plate for printing (3MF, or STEP for exchange).

    parts: shapes, .brep/.step paths, .yaml part files, or dicts {shape|path, name,
        print_orientation: {bed_normal, bed_x?} (part frame; bed_normal points into the
        bed; default the part's -Z), copies}. A .yaml part file may carry its own
        top-level print_orientation.
    bed_mm: [x, y] or [x, y, z] of the printer's bed. Parts are spaced by spacing_mm and
    turned a quarter turn when that fits better, unless bed_x fixes their direction.
    estimate: keyword arguments for estimate_print_time (layer_height_mm, infill_percent,
    wall_count, material, rate_mm3_s); the result gets a `print_time` entry. {} = defaults."""
    from jig.export.formats import export

    t0 = time.perf_counter()
    plate = layout_plate(parts, bed_mm, spacing_mm=spacing_mm)
    p = Path(path)
    fmt = (fmt or p.suffix.lstrip(".")).lower()
    if fmt not in ("3mf", "step", "stp"):
        raise JigError("unsupported_format", "a plate is written as 3MF or STEP", format=fmt)
    kw = {"tolerance_mm": tolerance_mm} if fmt == "3mf" and tolerance_mm else {}
    r = export([(e["name"], e["shape"]) for e in plate], p, fmt, **kw)
    bed = np.asarray(bed_mm, float)
    used = np.max([e["max_mm"][:2] for e in plate], axis=0)
    r.update(kind="plate", bed_mm=bed.tolist(), spacing_mm=spacing_mm,
             layout=[{k: e[k] for k in ("name", "min_mm", "max_mm", "height_mm", "turned")}
                     for e in plate],
             used_mm=used.tolist(), time_s=time.perf_counter() - t0)
    if estimate is not None:
        r["print_time"] = estimate_print_time(plate, **estimate)
    return r


def check_plate(path, bed_mm, spacing_mm: float = 0.0) -> dict:
    """Read a plate back: every body inside the bed, resting on z = 0, and no two footprints
    closer than spacing_mm. Returns the numbers; problems are listed, never hidden."""
    from jig.export.formats import read_back

    back = read_back(path)
    bed = np.asarray(bed_mm, float)
    problems = []
    for b in back:
        lo, hi = np.asarray(b["bbox_mm"][0]), np.asarray(b["bbox_mm"][1])
        if np.any(lo[:2] < -1e-3) or np.any(hi[:2] > bed[:2] + 1e-3):
            problems.append({"body": b["name"], "problem": "outside the bed"})
        if abs(lo[2]) > 1e-3:
            problems.append({"body": b["name"], "problem": "not on the bed", "min_z_mm": lo[2]})
    gaps = []
    for i in range(len(back)):
        for j in range(i + 1, len(back)):
            a0, a1 = np.asarray(back[i]["bbox_mm"][0][:2]), np.asarray(back[i]["bbox_mm"][1][:2])
            b0, b1 = np.asarray(back[j]["bbox_mm"][0][:2]), np.asarray(back[j]["bbox_mm"][1][:2])
            gap = float(np.max(np.maximum(b0 - a1, a0 - b1)))
            gaps.append(gap)
            if gap < spacing_mm - 1e-3:
                problems.append({"bodies": [back[i]["name"], back[j]["name"]],
                                 "problem": "footprints too close", "gap_mm": gap})
    return {"bodies": len(back), "min_gap_mm": min(gaps) if gaps else None,
            "problems": problems, "volumes_mm3": {b["name"]: b["volume_mm3"] for b in back}}


# Print-time estimate ---------------------------------------------------------------------------
#
# Spec section 5 quotes a plate's print time. This is a rough estimate from geometry only, for
# when no slicer is to hand; a slicer's figure always wins. Method:
#   shell volume   = surface area x shell thickness (wall_count lines of line_width_mm), at most
#                    the part's volume: walls, top and bottom skins are printed solid;
#   infill volume  = (volume - shell) x infill fraction;
#   extrusion time = shell / (rate / 2) + infill / rate   (outer walls run at about half speed);
#   layer time     = plate height / layer height x layer_overhead_s (travel, retraction, z move);
#   plate time     = start_overhead_s (heating, levelling, purge) + the sum of the above.
# Rates are solid volumetric flows at typical hobby settings (mm3/s), the same rough rates the
# ftc-cad skill uses. Not yet compared with a slicer: the band is a guess, -40 % to +60 %.

PRINT_RATES_MM3_S = {"PLA": 15.0, "PETG": 12.0, "ABS": 12.0, "ASA": 12.0, "PC": 10.0, "PA": 8.0,
                     "TPU": 3.0}
ESTIMATE_BAND = (0.6, 1.6)  # low and high as fractions of the estimate


def print_rate_mm3_s(material: str | None) -> float:
    """Rough solid flow for a material name ('PETG', 'bambu_petg_basic', 'TPU 95A'...)."""
    m = (material or "PETG").upper().replace("_", " ")
    for key in ("TPU", "PETG", "PLA", "ABS", "ASA", "PC", "PA"):  # PETG before PLA, PA last
        if key in m.split() or any(w.startswith(key) for w in m.split()):
            return PRINT_RATES_MM3_S[key]
    return 10.0


def estimate_print_time(plate, *, layer_height_mm: float = 0.2, infill_percent: float = 15.0,
                        wall_count: int = 3, line_width_mm: float = 0.45,
                        material: str | None = "PETG", rate_mm3_s: float | None = None,
                        layer_overhead_s: float = 4.0, start_overhead_s: float = 360.0) -> dict:
    """Estimate how long a laid-out plate takes to print. `plate` is layout_plate's result (or
    any list of dicts with a placed `shape`). Returns hours with a low-high band, the inputs and
    the method. An estimate, never a slicer figure."""
    if layer_height_mm <= 0 or not 0 <= infill_percent <= 100 or wall_count < 1:
        raise JigError("bad_option", "layer height > 0, infill 0 to 100 %, at least one wall",
                       layer_height_mm=layer_height_mm, infill_percent=infill_percent,
                       wall_count=wall_count)
    rate = rate_mm3_s or print_rate_mm3_s(material)
    shell_t = wall_count * line_width_mm
    per_part, extrude_s, top = [], 0.0, 0.0
    for e in plate:
        s = e["shape"]
        vol, area = float(s.volume), float(s.area)
        shell = min(vol, area * shell_t)
        infill = (vol - shell) * infill_percent / 100.0
        t = shell / (rate / 2.0) + infill / rate
        extrude_s += t
        bb = s.bounding_box()
        top = max(top, float(bb.max.Z))
        per_part.append({"name": e.get("name"), "volume_mm3": vol, "printed_mm3": shell + infill,
                         "extrude_s": t})
    layers = int(np.ceil(top / layer_height_mm)) if top > 0 else 0
    total_s = start_overhead_s + extrude_s + layers * layer_overhead_s
    hours = total_s / 3600.0
    return {"estimate": True, "hours": hours, "low_hours": hours * ESTIMATE_BAND[0],
            "high_hours": hours * ESTIMATE_BAND[1], "layers_count": layers,
            "printed_mm3": sum(p["printed_mm3"] for p in per_part),
            "inputs": {"layer_height_mm": layer_height_mm, "infill_percent": infill_percent,
                       "wall_count": wall_count, "line_width_mm": line_width_mm,
                       "material": material, "rate_mm3_s": rate,
                       "layer_overhead_s": layer_overhead_s, "start_overhead_s": start_overhead_s},
            "per_part": per_part,
            "method": "shell (area x walls) at half the solid rate + infill at the solid rate + "
                      "time per layer + start-up; not compared with a slicer, band -40 % to +60 %; "
                      "the slicer's figure wins"}
