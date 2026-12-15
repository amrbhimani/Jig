"""STEP, binary STL, 3MF and BREP export, plus re-import for round-trip checks."""

from __future__ import annotations

import time
from pathlib import Path

import numpy as np

from jig.core import JigError

FORMATS = ("step", "stl", "3mf", "brep")
SUFFIX = {"step": ".step", "stl": ".stl", "3mf": ".3mf", "brep": ".brep"}


def named_shapes(things) -> list[tuple[str, object]]:
    """A shape, a path, a (name, shape) pair, a dict {name, shape}, or a list of these,
    to [(name, shape)]. Unnamed shapes are called body1, body2, ..."""
    from jig.render.mesh import load_shape

    if things is None:
        raise JigError("nothing_to_export", "no shapes given")
    if (isinstance(things, (str, Path, dict)) or hasattr(things, "wrapped")
            or (isinstance(things, tuple) and len(things) == 2 and isinstance(things[0], str))):
        things = [things]
    out = []
    for i, t in enumerate(things):
        if isinstance(t, dict):
            name, shape = t.get("name"), t.get("shape", t.get("geom"))
        elif isinstance(t, tuple):
            name, shape = t
        else:
            name, shape = None, t
        if isinstance(shape, (str, Path)):
            name = name or Path(shape).stem
            shape = load_shape(shape)
        if shape is None or not hasattr(shape, "wrapped"):
            raise JigError("bad_shape", "expected a build123d shape or a .brep/.step path",
                           index=i)
        if shape.is_empty:
            raise JigError("empty_shape", "the shape is empty", index=i)
        out.append((name or getattr(shape, "label", "") or f"body{i + 1}", shape))
    if not out:
        raise JigError("nothing_to_export", "no shapes given")
    return out


def _labelled_compound(pairs):
    import build123d as bd

    children = []
    for name, shape in pairs:
        s = shape.copy() if hasattr(shape, "copy") else shape
        s.label = name
        children.append(s)
    comp = bd.Compound(children=children)
    comp.label = pairs[0][0] if len(pairs) == 1 else "assembly"
    return comp


def _default_tolerance(shapes) -> float:
    import build123d as bd

    bb = bd.Compound([s for _, s in shapes]).bounding_box()
    diag = float(np.linalg.norm([bb.size.X, bb.size.Y, bb.size.Z]))
    return float(np.clip(diag * 2e-4, 0.001, 0.05))  # fine enough for printing


def export_step(things, path) -> dict:
    """STEP AP214 in mm, one named body per shape."""
    import build123d as bd

    t0 = time.perf_counter()
    pairs = named_shapes(things)
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    shape = _labelled_compound(pairs) if len(pairs) > 1 else _single(pairs[0])
    ok = bd.export_step(shape, str(p), unit=bd.Unit.MM)
    if not ok or not p.exists():
        raise JigError("export_failed", "STEP writer failed", path=str(p))
    return _result("step", p, pairs, t0)


def _single(pair):
    name, shape = pair
    s = shape.copy() if hasattr(shape, "copy") else shape
    s.label = name
    return s


def export_brep(things, path) -> dict:
    """OpenCascade BREP (exact, fastest to reload). BREP keeps geometry, not names."""
    import build123d as bd

    t0 = time.perf_counter()
    pairs = named_shapes(things)
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    shape = pairs[0][1] if len(pairs) == 1 else bd.Compound([s for _, s in pairs])
    if not bd.export_brep(shape, str(p)):
        raise JigError("export_failed", "BREP writer failed", path=str(p))
    r = _result("brep", p, pairs, t0)
    r["names_kept"] = False
    return r


def _mesh_all(pairs, tolerance_mm, angle_deg):
    from jig.render.mesh import tessellate

    out = []
    for name, shape in pairs:
        m = tessellate(shape, tolerance_mm, angle_deg)
        out.append((name, m))
    return out


def export_stl(things, path, *, tolerance_mm: float | None = None,
               angle_deg: float = 10.0) -> dict:
    """Binary STL in mm. All bodies go into one file (STL has no names or units)."""
    t0 = time.perf_counter()
    pairs = named_shapes(things)
    tol = tolerance_mm or _default_tolerance(pairs)
    meshes = _mesh_all(pairs, tol, angle_deg)
    tris = np.concatenate([m.vertices[m.triangles] for _, m in meshes]).astype(np.float32)
    n = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])
    norm = np.linalg.norm(n, axis=1, keepdims=True)
    n = (n / np.where(norm == 0, 1, norm)).astype(np.float32)
    rec = np.zeros(len(tris), dtype=np.dtype([("n", "<f4", 3), ("v", "<f4", (3, 3)),
                                               ("a", "<u2")]))
    rec["n"], rec["v"] = n, tris
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    header = b"Jig binary STL, units mm".ljust(80, b" ")
    with open(p, "wb") as fh:
        fh.write(header)
        fh.write(np.uint32(len(tris)).tobytes())
        fh.write(rec.tobytes())
    r = _result("stl", p, pairs, t0)
    r.update(triangles=len(tris), tolerance_mm=tol, angle_deg=angle_deg, names_kept=False)
    return r


def export_3mf(things, path, *, tolerance_mm: float | None = None,
               angle_deg: float = 10.0) -> dict:
    """3MF in millimetres, one mesh object per body, body names kept."""
    import warnings

    import build123d as bd

    t0 = time.perf_counter()
    pairs = named_shapes(things)
    tol = tolerance_mm or _default_tolerance(pairs)
    mesher = bd.Mesher(unit=bd.Unit.MM)
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        for name, shape in pairs:
            s = shape.copy() if hasattr(shape, "copy") else shape
            s.label = name
            mesher.add_shape(s, linear_deflection=tol, angular_deflection=np.radians(angle_deg))
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    mesher.write(str(p))
    r = _result("3mf", p, pairs, t0)
    r.update(triangles=int(sum(mesher.triangle_counts)), objects=int(mesher.mesh_count),
             tolerance_mm=tol, angle_deg=angle_deg, names_kept=True)
    if caught:
        r["warnings"] = sorted({str(w.message).split(" - ")[0][:120] for w in caught})
    return r


def _result(fmt, p: Path, pairs, t0) -> dict:
    return {"format": fmt, "path": str(p), "bodies": [n for n, _ in pairs],
            "bytes": p.stat().st_size, "time_s": time.perf_counter() - t0}


def export(things, path, fmt: str | None = None, **kw) -> dict:
    """Export to the format named by `fmt` or by the file suffix."""
    p = Path(path)
    fmt = (fmt or p.suffix.lstrip(".")).lower()
    fmt = {"stp": "step"}.get(fmt, fmt)
    fn = {"step": export_step, "stl": export_stl, "3mf": export_3mf, "brep": export_brep}.get(fmt)
    if fn is None:
        raise JigError("unsupported_format", f"cannot export {fmt!r}", format=fmt,
                       formats=list(FORMATS))
    if fmt in ("step", "brep") and kw:
        kw = {}
    return fn(things, p, **kw)


# ---- reading back, for round-trip checks -------------------------------------------------


def mesh_volume_mm3(vertices: np.ndarray, triangles: np.ndarray) -> float:
    """Signed volume of a closed, outward-wound triangle mesh (divergence theorem)."""
    v = vertices[triangles]
    return float(np.einsum("ij,ij->i", v[:, 0], np.cross(v[:, 1], v[:, 2])).sum() / 6.0)


def read_back(path) -> list[dict]:
    """Re-import an exported file: per body, name (when the format keeps it), volume (mm3)
    and bounding box (mm)."""
    import build123d as bd

    p = Path(path)
    suf = p.suffix.lower()
    out = []
    if suf in (".step", ".stp", ".brep"):
        shape = bd.import_step(str(p)) if suf != ".brep" else bd.import_brep(str(p))
        bodies = list(shape.children) if getattr(shape, "children", None) else [shape]
        for b in bodies:
            bb = b.bounding_box()
            out.append({"name": b.label or "", "volume_mm3": float(b.volume),
                        "bbox_mm": [list(bb.min), list(bb.max)]})
    elif suf == ".stl":
        from jig.render.mesh import load_stl

        m = load_stl(p)
        out.append({"name": "", "volume_mm3": mesh_volume_mm3(m.vertices, m.triangles),
                    "bbox_mm": [m.vertices.min(0).tolist(), m.vertices.max(0).tolist()],
                    "triangles": len(m.triangles)})
    elif suf == ".3mf":
        out = _read_3mf(p)
    else:
        raise JigError("unsupported_format", f"cannot read {suf}", path=str(p))
    return out


def _read_3mf(p: Path) -> list[dict]:
    from lib3mf import get_wrapper

    w = get_wrapper()
    model = w.CreateModel()
    model.QueryReader("3mf").ReadFromFile(str(p))
    scale = {0: 1e-3, 1: 1.0, 2: 10.0, 3: 25.4, 4: 304.8, 5: 1000.0}  # micron..metre to mm
    unit_mm = scale.get(int(model.GetUnit()), 1.0)
    out = []
    it = model.GetMeshObjects()
    while it.MoveNext():
        obj = it.GetCurrentMeshObject()
        verts = np.array([tuple(v.Coordinates) for v in obj.GetVertices()], float) * unit_mm
        tris = np.array([tuple(t.Indices) for t in obj.GetTriangleIndices()], np.int64)
        out.append({"name": obj.GetName(), "volume_mm3": mesh_volume_mm3(verts, tris),
                    "bbox_mm": [verts.min(0).tolist(), verts.max(0).tolist()],
                    "triangles": len(tris), "unit_mm": unit_mm})
    return out


def round_trip(things, path, fmt: str | None = None, **kw) -> dict:
    """Export, read back, and compare total volume and overall bounding box with the source.

    Returns the export result plus `check`: source and re-imported volume (mm3), the volume
    difference as a ratio, and the largest bounding-box corner difference (mm)."""
    import build123d as bd

    pairs = named_shapes(things)
    r = export(pairs, path, fmt, **kw)
    t0 = time.perf_counter()
    back = read_back(r["path"])
    src_vol = float(sum(s.volume for _, s in pairs))
    bb = bd.Compound([s for _, s in pairs]).bounding_box()
    src_box = np.array([tuple(bb.min), tuple(bb.max)])
    got_vol = float(sum(b["volume_mm3"] for b in back))
    lo = np.min([b["bbox_mm"][0] for b in back], axis=0)
    hi = np.max([b["bbox_mm"][1] for b in back], axis=0)
    r["check"] = {
        "volume_mm3": src_vol,
        "reimported_volume_mm3": got_vol,
        "volume_error_ratio": abs(got_vol - src_vol) / src_vol if src_vol else 0.0,
        "bbox_error_mm": float(np.abs(np.array([lo, hi]) - src_box).max()),
        "bodies_back": len(back),
        "names_back": [b["name"] for b in back] if r.get("names_kept", True) else [],
        "time_s": time.perf_counter() - t0,
    }
    return r
