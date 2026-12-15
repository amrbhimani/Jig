"""Check the stored geometry of every unique part against the source CAD's own numbers
(spec 6.1 "Check the import"): volume, bounding box, face count, centre of mass, body count."""

from __future__ import annotations

from pathlib import Path

from jig.core import JigError
from jig.snapshot import store

VOLUME_REL_TOL = 1e-4  # 0.01 %, as in spec 12 G8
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
) -> dict:
    """Recompute each part's numbers from its stored geometry and list every disagreement.

    source: "brep" (the cache), "step" (the file as it arrived) or "both".
    """
    from jig.snapshot import geometry as geo

    root = Path(root)
    if source not in ("brep", "step", "both"):
        raise JigError("bad_option", "source must be brep, step or both", source=source)
    store.read_manifest(root)
    structure = store.read_structure(root)
    kinds = ["brep", "step"] if source == "both" else [source]
    mismatches: list[dict] = []
    unchecked: list[dict] = []
    checked = 0
    for comp in structure.components:
        if comp.geometry is None:
            if comp.bodies:
                unchecked.append({"component": comp.id, "reason": "no geometry"})
            continue
        for kind in kinds:
            rel = comp.geometry.brep if kind == "brep" else comp.geometry.step
            if rel is None or not (root / rel).is_file():
                unchecked.append({"component": comp.id, "source": kind, "reason": "file missing"})
                continue
            if comp.source is None:
                unchecked.append({"component": comp.id, "source": kind, "reason": "no source numbers recorded"})
                continue
            try:
                shape = geo.read_shape(root / rel)
                densities = [b.density_g_per_cm3 for b in comp.bodies]
                m = geo.measure(shape, densities)
            except JigError as err:
                mismatches.append({"component": comp.id, "name": comp.name, "source": kind, "checks": [{"what": "readable", "error": err.message}]})
                continue
            checked += 1
            bad = _compare(comp, m, volume_rel_tol, bbox_tol_mm, com_tol_mm)
            if bad:
                mismatches.append({"component": comp.id, "name": comp.name, "source": kind, "checks": bad})
    return {
        "ok": not mismatches and not unchecked,
        "checked": checked,
        "mismatch_count": len(mismatches),
        "mismatches": mismatches,
        "unchecked": unchecked,
        "tolerances": {
            "volume_rel_ratio": volume_rel_tol,
            "volume_abs_mm3": VOLUME_ABS_TOL_MM3,
            "bbox_mm": bbox_tol_mm,
            "com_mm": com_tol_mm,
            "face_count": 0,
        },
    }


def _compare(comp, m: dict, vol_rel: float, bbox_tol: float, com_tol: float) -> list[dict]:
    s = comp.source
    bad: list[dict] = []
    if m["body_count"] != len(comp.bodies):
        bad.append({"what": "body_count", "source": len(comp.bodies), "measured": m["body_count"]})
    dv = abs(m["volume_mm3"] - s.volume_mm3)
    tol_v = max(VOLUME_ABS_TOL_MM3, vol_rel * abs(s.volume_mm3))
    if dv > tol_v:
        bad.append({"what": "volume_mm3", "source": s.volume_mm3, "measured": m["volume_mm3"], "diff": dv, "tolerance": tol_v})
    for key, src in (("bbox_min_mm", s.bbox_min_mm), ("bbox_max_mm", s.bbox_max_mm)):
        diff = max(abs(a - b) for a, b in zip(m[key], src))
        if diff > bbox_tol:
            bad.append({"what": key, "source": list(src), "measured": list(m[key]), "diff": diff, "tolerance": bbox_tol})
    if m["face_count"] != s.face_count:
        bad.append({"what": "face_count", "source": s.face_count, "measured": m["face_count"]})
    diff = max(abs(a - b) for a, b in zip(m["com_mm"], s.com_mm))
    if diff > com_tol:
        bad.append({"what": "com_mm", "source": list(s.com_mm), "measured": list(m["com_mm"]), "diff": diff, "tolerance": com_tol})
    return bad
