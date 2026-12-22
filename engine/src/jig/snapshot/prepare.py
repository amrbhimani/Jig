"""Turn a raw snapshot (JSON + STEP per unique part) into a ready one: BREP cache, coarse
meshes, links and the occurrences each joint moves. Run once after an import."""

from __future__ import annotations

from pathlib import Path

import numpy as np

from jig.core import JigError
from jig.snapshot import geometry as geo
from jig.snapshot import store
from jig.snapshot.kinematics import KinematicGraph
from jig.snapshot.models import BOX_MARGIN_MM, FORMAT_VERSION, ImportIssue, Link, MeshRef
from jig.snapshot.summary import missing_geometry_fix, needs_geometry

DEFAULT_EXACT_SUFFIX = ".brep"  # see docs/decisions/004-snapshot-geometry.md
DEFAULT_MESH_TOLERANCE_MM = 0.5
DEFAULT_MESH_ANGULAR_TOLERANCE_DEG = 30.0


def prepare(
    root: Path,
    shapes: dict | None = None,
    *,
    exact_suffix: str = DEFAULT_EXACT_SUFFIX,
    mesh_tolerance_mm: float = DEFAULT_MESH_TOLERANCE_MM,
    mesh_angular_tolerance_deg: float = DEFAULT_MESH_ANGULAR_TOLERANCE_DEG,
    workers: int | None = None,
) -> dict:
    """Write cache/<id><exact_suffix>, meshes/*.npy and derived motion data; mark the snapshot ready.

    shapes: optional {component id: shape} already in memory (skips reading the STEP files).
    workers: processes reading the parts' files (default: prepare_workers, by cores and memory).
    """
    root = Path(root)
    from jig.snapshot.loader import release

    release(root)  # snapshots of this folder loaded in this process let go of its mapped mesh files
    from jig.fusion.importer import convert, is_fusion_import

    converted = None
    if is_fusion_import(root):
        converted = convert(root)  # a Fusion import: (re)write the raw JSON from fusion/scan.json first
    manifest = store.read_manifest(root)
    structure = store.read_structure(root)
    motion = store.read_motion(root)
    shapes = shapes or {}
    (root / store.CACHE_DIR).mkdir(exist_ok=True)
    (root / store.MESH_DIR).mkdir(exist_ok=True)
    issues = [i for i in manifest.issues if i.code not in _PREPARE_CODES]
    all_v: list[np.ndarray] = []
    all_t: list[np.ndarray] = []
    v_off = 0
    t_off = 0
    jobs = []
    for comp in structure.components:
        g = comp.geometry
        if g is not None:  # a re-prepare: what an earlier one wrote is valid only if this one writes it again
            g.mesh = g.brep = g.box_min_mm = g.box_max_mm = None
        if g is None or (g.step is None and not g.stl):
            if comp.bodies:
                issues.append(ImportIssue(code="geometry_missing", message="component has bodies but no geometry file", component=comp.id))
            continue
        jobs.append(comp)
    opts = (str(root), exact_suffix, mesh_tolerance_mm, mesh_angular_tolerance_deg)
    to_read = [c for c in jobs if c.id not in shapes]
    n_workers = prepare_workers(len(to_read)) if workers is None else max(1, min(int(workers), len(to_read) or 1))
    pool = None
    results = {}
    if n_workers > 1:
        import multiprocessing

        # Fresh processes, each replaced after a few parts: the kernel does not give memory back.
        # (multiprocessing.Pool, not ProcessPoolExecutor: the latter hangs on Python 3.12 when it
        # replaces a worker.)
        pool = multiprocessing.get_context("spawn").Pool(n_workers, maxtasksperchild=PARTS_PER_WORKER)
        results = {c.id: pool.apply_async(_part, (_job(c), None, *opts)) for c in to_read}
        pool.close()
    try:
        for comp in jobs:
            g = comp.geometry
            r = results[comp.id].get() if comp.id in results else _part(_job(comp), shapes.get(comp.id), *opts)
            issues += r["issues"]
            if r["drop_bodies_and_children"]:  # the import's warning that the file holds the children's solids too is dealt with
                issues = [i for i in issues if not (i.code == "bodies_and_children" and i.component == comp.id)]
            if r["skip"]:
                continue
            v, t = r["v"], r["t"]
            g.brep = r["brep"]
            g.faces_not_meshed = r["faces_not_meshed"]
            g.box_min_mm = tuple(float(x) - BOX_MARGIN_MM for x in r["box_lo"])
            g.box_max_mm = tuple(float(x) + BOX_MARGIN_MM for x in r["box_hi"])
            g.mesh = MeshRef(
                vertex_start=v_off,
                vertex_count=len(v),
                triangle_start=t_off,
                triangle_count=len(t),
                bbox_min_mm=tuple(float(x) for x in r["lo"]),
                bbox_max_mm=tuple(float(x) for x in r["hi"]),
            )
            all_v.append(v)
            all_t.append(t)
            v_off += len(v)
            t_off += len(t)
    finally:
        if pool is not None:
            pool.terminate()
            pool.join()
    verts = np.concatenate(all_v) if all_v else np.zeros((0, 3), np.float32)
    tris = np.concatenate(all_t) if all_t else np.zeros((0, 3), np.uint32)
    store.save_npy(root / store.MESH_VERTICES, verts.astype(np.float32))
    store.save_npy(root / store.MESH_TRIANGLES, tris.astype(np.uint32))

    graph = KinematicGraph(structure.occurrences, motion.joints, motion.rigid_groups)
    links = []
    jointed = {graph.link_index(s) for j in graph.joints.values() for s in (j.occurrence_one, j.occurrence_two)}
    for k, members in enumerate(graph.link_members):
        if len(members) > 1 or k in jointed:
            links.append(Link(id=f"link-{len(links)}", occurrences=members, grounded=graph.link_grounded[k]))
    motion.links = links
    for j in motion.joints:
        if j.suppressed or j.type == "rigid":
            j.moves = []
            continue
        try:
            j.moves = graph.moved_by(j.name)
        except JigError as err:
            j.moves = []
            issues.append(ImportIssue(code=err.code, message=err.message, joint=j.name))
        if not j.moves:
            issues.append(ImportIssue(code="joint_moves_nothing", message="no occurrence moves with this joint", joint=j.name))

    manifest.issues = issues
    with_bodies = [c.id for c in structure.components if needs_geometry(c)]
    no_mesh = [c.id for c in structure.components if needs_geometry(c) and (c.geometry is None or c.geometry.mesh is None)]
    complete = not with_bodies or len(no_mesh) < len(with_bodies)
    manifest.stage = "ready" if complete else "incomplete"
    manifest.format_version = FORMAT_VERSION
    manifest.mesh_tolerance_mm = mesh_tolerance_mm
    manifest.mesh_angular_tolerance_deg = mesh_angular_tolerance_deg
    store.write_json(root / store.STRUCTURE, structure)
    store.write_json(root / store.MOTION, motion)
    store.write_json(root / store.MANIFEST, manifest)
    if not complete:
        raise JigError("no_geometry", f"no part has geometry: none of the {len(with_bodies)} components with bodies or files has a "
                       "readable geometry file, so the snapshot is marked incomplete, not ready",
                       path=str(root), stage="incomplete", components_without_geometry=len(no_mesh),
                       fix=missing_geometry_fix(root))
    from jig.snapshot.field import mark_proposals

    field = mark_proposals(root)  # a Fusion import has no field: propose tiles by rule, say so
    from jig.render import lod  # lighter meshes for whole-robot pictures (needs the files above)

    pictures = lod.write(root)
    return {
        "components": len(structure.components),
        "meshes": sum(1 for c in structure.components if c.geometry and c.geometry.mesh),
        "vertices": len(verts),
        "triangles": len(tris),
        "links": len(links),
        "issues": len(issues),
        "picture_meshes": pictures,
        **({"components_without_geometry": len(no_mesh), "without_geometry": no_mesh[:10],
            "fix": missing_geometry_fix(root)} if no_mesh else {}),
        **({"converted_from_fusion": converted} if converted else {}),
        **({"field": field} if field is not None else {}),
    }


PART_WORKER_GB = 1.0  # one process preparing one part at a time (measured: under 0.8 GB on a 365-part robot)
PREPARE_MEMORY_GB = 3.0  # for all of them at once, so a whole prepare stays under 4 GB
MIN_PARTS_FOR_WORKERS = 8  # fewer: starting processes costs more than it saves
PARTS_PER_WORKER = 12  # then the process is replaced, giving its memory back


def prepare_workers(n_parts: int) -> int:
    """Processes for reading and meshing parts: one per core but one, at most 4, and as many as
    fit in PREPARE_MEMORY_GB (fewer on a machine with under 8 GB)."""
    import os

    if n_parts < MIN_PARTS_FOR_WORKERS:
        return 1
    try:
        mem_gb = os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 2**30
    except (ValueError, OSError, AttributeError):
        mem_gb = 8.0
    budget = min(PREPARE_MEMORY_GB, mem_gb / 2 - 1.0)
    return max(1, min((os.cpu_count() or 2) - 1, 4, int(budget // PART_WORKER_GB), n_parts))


def _job(comp) -> dict:
    g = comp.geometry
    return {"id": comp.id, "bodies": list(comp.bodies), "step": g.step, "stl": list(g.stl or [])}


def _part(job: dict, shape, root: str, exact_suffix: str, tol: float, ang: float) -> dict:
    """One component: read its file (unless its shape is given), keep its own solids, write the
    exact cache file, mesh it and box it. Runs in a worker process; returns plain data."""
    root = Path(root)
    cid, bodies = job["id"], job["bodies"]
    out = {"issues": [], "drop_bodies_and_children": False, "skip": True}
    from_stl = shape is None and job["step"] is None
    if shape is None:
        files = [job["step"]] if job["step"] is not None else job["stl"]
        missing = [f for f in files if not (root / f).is_file()]
        if missing:
            out["issues"].append(ImportIssue(code="geometry_missing", message=f"{', '.join(missing)} not found", component=cid))
            return out
        try:
            shape = geo.read_step(root / job["step"]) if job["step"] is not None else geo.read_stl_solids([root / f for f in files])
        except JigError as err:
            out["issues"].append(ImportIssue(code="geometry_unreadable", message=err.message, component=cid))
            return out
    shape = geo.unwrap(shape)
    n_solids = len(geo.solids(shape))
    if n_solids > len(bodies) > 0:
        own = geo.own_solids(shape, bodies)
        if own is not None:
            out["issues"].append(ImportIssue(code="child_geometry_removed", component=cid, message=(
                f"the geometry file held {n_solids} solids; kept the {len(bodies)} that are this component's own "
                "bodies (the others are its sub-components', imported with them)")))
            shape, n_solids = own, len(bodies)
            out["drop_bodies_and_children"] = True
    if n_solids != len(bodies):
        out["issues"].append(ImportIssue(code="body_count_mismatch", component=cid,
                                         message=f"geometry has {n_solids} solids, component lists {len(bodies)} bodies"))
    rel = f"{store.CACHE_DIR}/{cid}{exact_suffix}"
    geo.write_brep(shape, root / rel)
    if from_stl:  # polyhedral solids: the mesh and the exact box come from the triangles
        v, t = geo.stl_mesh([root / f for f in job["stl"]])
        left_out = None
    else:
        v, t, left_out = geo.mesh_counted(shape, tol, ang)
    if len(v):
        lo, hi = v.min(axis=0).astype(float), v.max(axis=0).astype(float)
    else:
        lo = hi = np.zeros(3)
        out["issues"].append(ImportIssue(code="mesh_empty", message="coarse mesh has no triangles", component=cid))
    if from_stl and len(v):
        box_lo, box_hi = lo, hi
    else:
        box_lo, box_hi = geo.bbox(shape)  # exact box, so the loader's boxes contain every point
    out.update(skip=False, brep=rel, v=v, t=t, lo=lo, hi=hi, box_lo=box_lo, box_hi=box_hi, faces_not_meshed=left_out)
    return out


_PREPARE_CODES = {"child_geometry_removed", "geometry_missing", "geometry_unreadable", "body_count_mismatch", "mesh_empty", "closed_loop", "joint_moves_nothing"}
