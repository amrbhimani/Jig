"""Round trip: compare the test robot's native snapshot with the snapshot imported back from the
copy built in Fusion (spec 6.1 step 3). Both must be ready snapshots. Occurrences and joints match
by id and name; components match through the occurrences that use them.

`compare` gives one row per check (what, compared, mismatched, worst, tolerance, ok) plus the
mismatches themselves; `compare_motion` does the same for placements at given joint values, against
placements Fusion reported for the same values.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np

PLACEMENT_TOL_MM = 0.001
AXIS_TOL = 1e-6
VALUE_TOL = 1e-6
VOLUME_REL_TOL = 1e-6
BBOX_TOL_MM = 0.001


def placement_error_mm(a, b) -> float:
    """Largest difference between two placements: translation in mm, rotation as mm at 100 mm."""
    a = np.asarray(a, float).reshape(4, 4)
    b = np.asarray(b, float).reshape(4, 4)
    return float(max(np.abs(a[:3, 3] - b[:3, 3]).max(), 100.0 * np.abs(a[:3, :3] - b[:3, :3]).max()))


class _Table:
    def __init__(self) -> None:
        self.rows: list[dict] = []
        self.mismatches: list[dict] = []

    def row(self, what: str, compared: int, bad: list[dict], worst: float | None = None, tol: float | None = None) -> None:
        self.rows.append({"what": what, "compared": compared, "mismatched": len(bad), "worst": worst, "tolerance": tol,
                          "ok": not bad})
        for b in bad:
            self.mismatches.append({"what": what, **b})


def _axis_line_distance(p, origin, axis) -> float:
    d = np.asarray(p, float) - np.asarray(origin, float)
    a = np.asarray(axis, float)
    return float(np.linalg.norm(d - a * float(d @ a)))


def _dof_compare(nd, idf) -> tuple[list[str], float]:
    """Differences between two dofs. A flipped axis is the same joint with negated values and limits."""
    out = []
    na, ia = np.asarray(nd.axis, float), np.asarray(idf.axis, float)
    sign = 1.0 if float(na @ ia) >= 0 else -1.0
    axis_err = float(np.abs(na - sign * ia).max())
    if axis_err > AXIS_TOL:
        out.append(f"{nd.name}: axis {list(nd.axis)} vs {list(idf.axis)}")
    worst = axis_err
    if nd.kind == "rotate":
        dist = _axis_line_distance(idf.origin_mm, nd.origin_mm, na)
        worst = max(worst, dist)
        if dist > PLACEMENT_TOL_MM:
            out.append(f"{nd.name}: axis line {dist:.6f} mm apart")
        vals = [("value", nd.value_deg, idf.value_deg), ("min", nd.min_deg, idf.min_deg if sign > 0 else _neg(idf.max_deg)),
                ("max", nd.max_deg, idf.max_deg if sign > 0 else _neg(idf.min_deg))]
    else:
        vals = [("value", nd.value_mm, idf.value_mm), ("min", nd.min_mm, idf.min_mm if sign > 0 else _neg(idf.max_mm)),
                ("max", nd.max_mm, idf.max_mm if sign > 0 else _neg(idf.min_mm))]
    for label, a, b in vals:
        if label == "value" and b is not None:
            b = sign * b
        if (a is None) != (b is None) or (a is not None and abs(a - b) > VALUE_TOL):
            out.append(f"{nd.name}: {label} {a} vs {b}")
    if nd.limits != idf.limits:
        out.append(f"{nd.name}: limits {nd.limits} vs {idf.limits}")
    return out, worst


def _neg(v):
    return None if v is None else -v


def compare(native_root: str | Path, imported_root: str | Path) -> dict:
    from jig.snapshot.loader import load

    nat = load(native_root)
    imp = load(imported_root)
    t = _Table()

    # occurrences
    n_ids, i_ids = set(nat.occurrences), set(imp.occurrences)
    common = [o for o in nat._order if o in i_ids]
    bad = [{"occurrence": o, "detail": "missing from the import"} for o in nat._order if o not in i_ids]
    bad += [{"occurrence": o, "detail": "only in the import"} for o in imp._order if o not in n_ids]
    t.row("occurrences present", len(n_ids | i_ids), bad)

    np_, ip = nat.placements(), imp.placements()
    errs, bad = [], []
    for o in common:
        e = placement_error_mm(np_[nat._index[o]], ip[imp._index[o]])
        errs.append(e)
        if e > PLACEMENT_TOL_MM:
            bad.append({"occurrence": o, "detail": f"placement differs by {e:.6f} mm"})
    t.row("placements (saved pose)", len(common), bad, max(errs, default=0.0), PLACEMENT_TOL_MM)

    bad = [{"occurrence": o, "detail": f"hidden {nat.occurrences[o].hidden} vs {imp.occurrences[o].hidden}"}
           for o in common if nat.occurrences[o].hidden != imp.occurrences[o].hidden]
    t.row("hidden flags", len(common), bad)
    bad = [{"occurrence": o, "detail": f"parent {nat.occurrences[o].parent} vs {imp.occurrences[o].parent}"}
           for o in common if nat.occurrences[o].parent != imp.occurrences[o].parent]
    t.row("assembly tree (parents)", len(common), bad)

    # components, through the occurrences that use them
    pairs: dict[str, str] = {}
    bad = []
    for o in common:
        nc, ic = nat.occurrences[o].component, imp.occurrences[o].component
        if pairs.setdefault(nc, ic) != ic:
            bad.append({"component": nc, "detail": f"used as both {pairs[nc]} and {ic} in the import"})
    t.row("components (one import component per native one)", len(pairs), bad)
    ncs = [(nat.components[a], imp.components[b]) for a, b in pairs.items()]

    bad = [{"component": a.id, "detail": f"name {a.name!r} vs {b.name!r}"} for a, b in ncs if a.name != b.name]
    t.row("component names", len(ncs), bad)
    bad = [{"component": a.id, "detail": f"part number {_pn(a)} vs {_pn(b)}"} for a, b in ncs if _pn(a) != _pn(b)]
    t.row("part numbers", len(ncs), bad)

    ndocs = {d.key: d.name for d in nat.manifest.documents}
    idocs = {d.key: d.name for d in imp.manifest.documents}
    bad = []
    for a, b in ncs:
        na = (a.linked, None if not a.linked else ndocs.get(a.document))
        nb = (b.linked, None if not b.linked else idocs.get(b.document))
        if na != nb:
            bad.append({"component": a.id, "detail": f"linked/document {na} vs {nb}"})
    t.row("linked components and their documents", len(ncs), bad)

    bodies = 0
    bad = []
    for a, b in ncs:
        bodies += len(a.bodies)
        if [x.name for x in a.bodies] != [x.name for x in b.bodies]:
            bad.append({"component": a.id, "detail": f"bodies {[x.name for x in a.bodies]} vs {[x.name for x in b.bodies]}"})
            continue
        for x, y in zip(a.bodies, b.bodies, strict=True):
            want = x.material if x.material is not None else nat.manifest.default_material
            if want != y.material:
                bad.append({"component": a.id, "detail": f"body {x.name!r}: material {want!r} vs {y.material!r}"})
            if x.hidden != y.hidden:
                bad.append({"component": a.id, "detail": f"body {x.name!r}: hidden {x.hidden} vs {y.hidden}"})
    t.row("bodies, materials and body hidden flags", bodies, bad)

    vol_worst, bb_worst, bad, n = 0.0, 0.0, [], 0
    for a, b in ncs:
        if a.source is None or b.source is None:
            if (a.geometry is None) != (b.geometry is None):
                bad.append({"component": a.id, "detail": "geometry in one snapshot only"})
            continue
        n += 1
        rel = abs(a.source.volume_mm3 - b.source.volume_mm3) / max(abs(a.source.volume_mm3), 1e-9)
        bb = float(np.abs(np.r_[a.source.bbox_min_mm, a.source.bbox_max_mm] - np.r_[b.source.bbox_min_mm, b.source.bbox_max_mm]).max())
        vol_worst, bb_worst = max(vol_worst, rel), max(bb_worst, bb)
        if rel > VOLUME_REL_TOL:
            bad.append({"component": a.id, "detail": f"volume {a.source.volume_mm3:.4f} vs {b.source.volume_mm3:.4f} mm3"})
        if bb > BBOX_TOL_MM:
            bad.append({"component": a.id, "detail": f"bounding box differs by {bb:.6f} mm"})
        if a.source.face_count != b.source.face_count:
            bad.append({"component": a.id, "detail": f"faces {a.source.face_count} vs {b.source.face_count}"})
    t.row("part volume (relative), native vs Fusion", n, [x for x in bad if "volume" in x["detail"]], vol_worst, VOLUME_REL_TOL)
    t.row("part bounding box, native vs Fusion", n, [x for x in bad if "box" in x["detail"]], bb_worst, BBOX_TOL_MM)
    t.row("part face count, native vs Fusion", n, [x for x in bad if "faces" in x["detail"] or "one snapshot" in x["detail"]])

    # joints
    nj, ij = nat.joints, imp.joints
    bad = [{"joint": j, "detail": "missing from the import"} for j in nj if j not in ij]
    bad += [{"joint": j, "detail": "only in the import"} for j in ij if j not in nj]
    t.row("joints present", len(set(nj) | set(ij)), bad)
    both = [j for j in nj if j in ij]
    bad_kind, bad_dof, worst = [], [], 0.0
    for name in both:
        a, b = nj[name], ij[name]
        kind_a = (a.type, a.as_built, a.suppressed, {a.occurrence_one, a.occurrence_two})
        kind_b = (b.type, b.as_built, b.suppressed, {b.occurrence_one, b.occurrence_two})
        if kind_a != kind_b:
            bad_kind.append({"joint": name, "detail": f"{kind_a} vs {kind_b}"})
        if len(a.dofs) != len(b.dofs):
            bad_dof.append({"joint": name, "detail": f"{len(a.dofs)} vs {len(b.dofs)} degrees of freedom"})
            continue
        for x, y in zip(a.dofs, b.dofs, strict=True):
            diffs, w = _dof_compare(x, y)
            worst = max(worst, w)
            bad_dof += [{"joint": name, "detail": d} for d in diffs]
    t.row("joint type, sides, as-built and suppressed", len(both), bad_kind)
    t.row("joint axes, origins, values and limits", len(both), bad_dof, worst)

    no_lim_n = sorted(j for j, x in nj.items() if any(d.limits == "none" for d in x.dofs))
    no_lim_i = sorted(j for j, x in ij.items() if any(d.limits == "none" for d in x.dofs))
    t.row("joints with no limits (planted fault)", len(no_lim_n),
          [] if no_lim_n == no_lim_i else [{"detail": f"{no_lim_n} vs {no_lim_i}"}])

    ng = {g.name: set(g.occurrences) for g in nat.motion.rigid_groups}
    ig = {g.name: set(g.occurrences) for g in imp.motion.rigid_groups}
    bad = [{"group": g, "detail": "missing from the import" if g not in ig else "members differ"}
           for g in ng if ig.get(g) != ng[g]]
    bad += [{"group": g, "detail": "only in the import"} for g in ig if g not in ng]
    t.row("rigid groups", len(set(ng) | set(ig)), bad)

    nl = sorted(sorted(lk.occurrences) for lk in nat.motion.links)
    il = sorted(sorted(lk.occurrences) for lk in imp.motion.links)
    t.row("links derived at prepare time", len(nl), [] if nl == il else [{"detail": f"{len(nl)} vs {len(il)} links, or members differ"}])

    return {"ok": all(r["ok"] for r in t.rows), "rows": t.rows, "mismatches": t.mismatches,
            "native": str(native_root), "imported": str(imported_root)}


def _pn(c):
    return None if c.part_number is None else c.part_number.model_dump()


def compare_motion(native_root: str | Path, imported_root: str | Path, fusion_poses: list[dict]) -> dict:
    """Placements at given joint values: the native snapshot, the imported snapshot and Fusion.

    fusion_poses: [{"name", "pose": {joint: value}, "placements": {occurrence id: 16 floats in the
    robot frame}}] as the Fusion motion script reports them (converted to the robot frame).
    """
    from jig.snapshot.loader import load

    nat, imp = load(native_root), load(imported_root)
    rows = []
    for fp in fusion_poses:
        pose = fp["pose"]
        # The pose is in the native snapshot's terms; a joint Fusion holds about the reverse axis
        # turns the other way in the import's terms.
        import_pose = {}
        for name, value in pose.items():
            a, b = nat.joints[name].dofs[0].axis, imp.joints[name].dofs[0].axis
            import_pose[name] = value if float(np.dot(a, b)) >= 0 else -value
        npl, ipl = nat.placements(pose), imp.placements(import_pose)
        worst_nf = worst_if = worst_ni = 0.0
        moved = 0
        for oid, m in fp["placements"].items():
            f = np.asarray(m, float).reshape(4, 4)
            n = npl[nat._index[oid]]
            i = ipl[imp._index[oid]]
            worst_nf = max(worst_nf, placement_error_mm(n, f))
            worst_if = max(worst_if, placement_error_mm(i, f))
            worst_ni = max(worst_ni, placement_error_mm(n, i))
            if placement_error_mm(n, nat.placements()[nat._index[oid]]) > PLACEMENT_TOL_MM:
                moved += 1
        rows.append({"pose": fp["name"], "values": pose, "import_values": import_pose, "occurrences": len(fp["placements"]), "moved": moved,
                     "native_vs_fusion_mm": worst_nf, "import_vs_fusion_mm": worst_if, "native_vs_import_mm": worst_ni,
                     "ok": max(worst_nf, worst_if, worst_ni) <= PLACEMENT_TOL_MM})
    return {"ok": all(r["ok"] for r in rows), "rows": rows, "tolerance_mm": PLACEMENT_TOL_MM}


def markdown(rows: list[dict], columns: list[str]) -> str:
    def cell(v):
        if isinstance(v, float):
            return f"{v:.2e}" if v and abs(v) < 0.01 else f"{v:.4g}"
        if isinstance(v, dict):
            return ", ".join(f"{k}={x}" for k, x in v.items())
        return "" if v is None else str(v)

    out = ["| " + " | ".join(columns) + " |", "|" + "---|" * len(columns)]
    out += ["| " + " | ".join(cell(r.get(c)) for c in columns) + " |" for r in rows]
    return "\n".join(out)
