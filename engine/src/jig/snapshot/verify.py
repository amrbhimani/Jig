"""Check the stored geometry of every unique part against the source CAD's own numbers
(spec 6.1 "Check the import"): volume, bounding box, face count, centre of mass, body count.

A mesh-only part (geometry.mesh_only: a hidden part that came across as triangles) is checked
with tolerances sized by its mesh deviation d: volume within 2 d x area, box and centre of mass
within the usual tolerance plus d, body count exactly; its face count cannot be compared and is
listed under `approximate`, never as a pass. More faces than the source, with everything else
matching, is a translation splitting closed faces at a seam: listed under `faces_split`.

A part translated from another kernel (any source application but Jig's own) whose volume differs
by more than 0.01 % but at most 0.1 % is a kernel difference (decision 012): listed under
`kernel_difference`, not a mismatch, unless its stored solid is invalid. Two kernels integrate the
same solid differently by about that much; Fusion's own accuracy levels spread as far on one part.
Jig's own geometry keeps the 0.01 % of spec G8."""

from __future__ import annotations

from pathlib import Path

from jig.core import JigError
from jig.snapshot import store

VOLUME_REL_TOL = 1e-4  # 0.01 %, as in spec 12 G8
KERNEL_VOLUME_REL_TOL = 1e-3  # 0.1 %: a translated part's volume up to this is a kernel difference (decision 012)
SAME_KERNEL = {"jig.testrobot"}  # source applications whose geometry Jig's own kernel (OCC) made
MESH_BBOX_MM = 0.002  # chord deviation of the mesh a failing bounding box is checked on
ADAPTIVE_EPS = 1e-6  # relative accuracy of the second, adaptive volume measurement
VOLUME_ABS_TOL_MM3 = 1e-3
BBOX_TOL_MM = 0.01
COM_TOL_MM = 0.01


def verify(
    root: str | Path,
    *,
    source: str = "brep",
    volume_rel_tol: float = VOLUME_REL_TOL,
    bbox_tol_mm: float = BBOX_TOL_MM,
    com_tol_mm: float = COM_TOL_MM,
    kernel_volume_rel_tol: float = KERNEL_VOLUME_REL_TOL,
) -> dict:
    """Recompute each part's numbers from its stored geometry and list every disagreement.

    source: "brep" (the cache), "step" (the file as it arrived) or "both".
    """
    from jig.snapshot import geometry as geo

    root = Path(root)
    if source not in ("brep", "step", "both"):
        raise JigError("bad_option", "source must be brep, step or both", source=source)
    manifest = store.read_manifest(root)
    translated = manifest.source_application not in SAME_KERNEL
    structure = store.read_structure(root)
    kinds = ["brep", "step"] if source == "both" else [source]
    mismatches: list[dict] = []
    unchecked: list[dict] = []
    approximate: list[dict] = []
    split: list[dict] = []
    kernel: list[dict] = []
    checked = 0
    for comp in structure.components:
        if comp.geometry is None:
            if comp.bodies:
                unchecked.append({"component": comp.id, "reason": "no geometry"})
            continue
        g = comp.geometry
        mesh_dev = (g.mesh_deviation_mm or 0.05) if g.mesh_only else None
        if mesh_dev is not None:
            approximate.append({"component": comp.id, "name": comp.name, "mesh_deviation_mm": mesh_dev,
                                "not_compared": ["face_count"]})
        for kind in kinds:
            if kind == "brep":
                rels = [g.brep] if g.brep else []
            else:
                rels = [g.step] if g.step else list(g.stl)
            if not rels or not all((root / r).is_file() for r in rels):
                unchecked.append({"component": comp.id, "source": kind, "reason": "file missing"})
                continue
            if comp.source is None:
                unchecked.append({"component": comp.id, "source": kind, "reason": "no source numbers recorded"})
                continue
            try:
                shape = geo.read_shape(root / rels[0]) if len(rels) == 1 else geo.read_stl_solids([root / r for r in rels])
                if len(geo.solids(geo.unwrap(shape))) > len(comp.bodies) > 0:
                    shape = geo.own_solids(shape, comp.bodies) or shape  # as prepare does: drop the children's solids
                densities = [b.density_g_per_cm3 for b in comp.bodies]
                m = geo.measure(shape, densities)
            except JigError as err:
                mismatches.append({"component": comp.id, "name": comp.name, "source": kind, "checks": [{"what": "readable", "error": err.message}]})
                continue
            checked += 1
            bad = _compare(comp, m, volume_rel_tol, bbox_tol_mm, com_tol_mm, mesh_dev)
            if mesh_dev is None and any(b["what"] in ("volume_mm3", "com_mm") for b in bad):
                # OCC's default volume integration is inexact on freeform faces: measure again
                # adaptively before calling it a mismatch (only here, as it is several times slower).
                m = geo.measure(shape, densities, eps=ADAPTIVE_EPS)
                bad = _compare(comp, m, volume_rel_tol, bbox_tol_mm, com_tol_mm, mesh_dev)
            if mesh_dev is None and any(b["what"].startswith("bbox") for b in bad):
                # The exact box can be loose on trimmed freeform faces: check it on a fine mesh, whose
                # box is at most MESH_BBOX_MM smaller than the shape's.
                lo, hi = geo.mesh_bbox(shape, MESH_BBOX_MM)
                m = {**m, "bbox_min_mm": lo, "bbox_max_mm": hi}
                bad = _compare(comp, m, volume_rel_tol, bbox_tol_mm + MESH_BBOX_MM, com_tol_mm, mesh_dev)
            if bad and not geo.is_valid(shape):
                bad.append({"what": "valid", "measured": False,
                            "note": "the stored solid fails OCC's validity check: the translation broke it"})
            elif translated and mesh_dev is None:
                small = [b for b in bad if b["what"] == "volume_mm3"
                         and b["diff"] <= kernel_volume_rel_tol * abs(b["source"])]
                for b in small:
                    bad.remove(b)
                    kernel.append({"component": comp.id, "name": comp.name, "source": kind,
                                   "volume_source_mm3": b["source"], "volume_measured_mm3": b["measured"],
                                   "volume_rel_diff": b["diff"] / abs(b["source"])})
            if mesh_dev is None and m["face_count"] > comp.source.face_count and kind == kinds[0]:
                # More faces than the source with the shape otherwise matching: the file format split
                # faces (closed and periodic surfaces are cut at a seam). Noted, not a mismatch;
                # fewer faces would mean lost geometry and is a mismatch.
                split.append({"component": comp.id, "source_faces": comp.source.face_count, "measured_faces": m["face_count"]})
            if bad:
                mismatches.append({"component": comp.id, "name": comp.name, "source": kind, "checks": bad})
    return {
        "ok": not mismatches and not unchecked,
        "checked": checked,
        "mismatch_count": len(mismatches),
        "mismatches": mismatches,
        "unchecked": unchecked,
        "approximate": approximate,
        "faces_split": split,
        "kernel_difference": kernel,
        "translated": translated,
        "tolerances": {
            "volume_rel_ratio": volume_rel_tol,
            "kernel_volume_rel_ratio": kernel_volume_rel_tol if translated else None,
            "volume_abs_mm3": VOLUME_ABS_TOL_MM3,
            "bbox_mm": bbox_tol_mm,
            "com_mm": com_tol_mm,
            "face_count": 0,
        },
    }


def _compare(comp, m: dict, vol_rel: float, bbox_tol: float, com_tol: float, mesh_dev: float | None = None) -> list[dict]:
    s = comp.source
    bad: list[dict] = []
    if m["body_count"] != len(comp.bodies):
        bad.append({"what": "body_count", "source": len(comp.bodies), "measured": m["body_count"]})
    dv = abs(m["volume_mm3"] - s.volume_mm3)
    tol_v = max(VOLUME_ABS_TOL_MM3, vol_rel * abs(s.volume_mm3))
    if mesh_dev is not None:
        tol_v = max(tol_v, 2.0 * mesh_dev * s.area_mm2 if s.area_mm2 else 0.01 * abs(s.volume_mm3))
        bbox_tol, com_tol = bbox_tol + mesh_dev, com_tol + mesh_dev
    if dv > tol_v:
        bad.append({"what": "volume_mm3", "source": s.volume_mm3, "measured": m["volume_mm3"], "diff": dv, "tolerance": tol_v})
    for key, src in (("bbox_min_mm", s.bbox_min_mm), ("bbox_max_mm", s.bbox_max_mm)):
        diff = max(abs(a - b) for a, b in zip(m[key], src))
        if diff > bbox_tol:
            bad.append({"what": key, "source": list(src), "measured": list(m[key]), "diff": diff, "tolerance": bbox_tol})
    if mesh_dev is None and m["face_count"] < s.face_count:
        bad.append({"what": "face_count", "source": s.face_count, "measured": m["face_count"]})
    diff = max(abs(a - b) for a, b in zip(m["com_mm"], s.com_mm))
    if diff > com_tol:
        bad.append({"what": "com_mm", "source": list(s.com_mm), "measured": list(m["com_mm"]), "diff": diff, "tolerance": com_tol})
    return bad
