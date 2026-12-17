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
) -> dict:
    """Write cache/<id><exact_suffix>, meshes/*.npy and derived motion data; mark the snapshot ready.

    shapes: optional {component id: shape} already in memory (skips reading the STEP files).
    """
    root = Path(root)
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
    for comp in structure.components:
        g = comp.geometry
        if g is None or (g.step is None and not g.stl):
            if comp.bodies:
                issues.append(ImportIssue(code="geometry_missing", message="component has bodies but no geometry file", component=comp.id))
            continue
        shape = shapes.get(comp.id)
        from_stl = shape is None and g.step is None
        if shape is None:
            files = [g.step] if g.step is not None else list(g.stl)
            missing = [f for f in files if not (root / f).is_file()]
            if missing:
                issues.append(ImportIssue(code="geometry_missing", message=f"{', '.join(missing)} not found", component=comp.id))
                continue
            try:
                shape = geo.read_step(root / g.step) if g.step is not None else geo.read_stl_solids([root / f for f in g.stl])
            except JigError as err:
                issues.append(ImportIssue(code="geometry_unreadable", message=err.message, component=comp.id))
                continue
        shape = geo.unwrap(shape)
        n_solids = len(geo.solids(shape))
        if n_solids > len(comp.bodies) > 0:
            own = geo.own_solids(shape, comp.bodies)
            if own is not None:
                issues.append(ImportIssue(code="child_geometry_removed", component=comp.id, message=(
                    f"the geometry file held {n_solids} solids; kept the {len(comp.bodies)} that are this component's own "
                    "bodies (the others are its sub-components', imported with them)")))
                shape, n_solids = own, len(comp.bodies)
                # the import's warning that the file holds the children's solids too is dealt with
                issues = [i for i in issues if not (i.code == "bodies_and_children" and i.component == comp.id)]
        if n_solids != len(comp.bodies):
            issues.append(
                ImportIssue(
                    code="body_count_mismatch",
                    message=f"geometry has {n_solids} solids, component lists {len(comp.bodies)} bodies",
                    component=comp.id,
                )
            )
        rel = f"{store.CACHE_DIR}/{comp.id}{exact_suffix}"
        geo.write_brep(shape, root / rel)
        g.brep = rel
        if from_stl:  # polyhedral solids: the mesh and the exact box come from the triangles
            v, t = geo.stl_mesh([root / f for f in g.stl])
        else:
            v, t = geo.mesh(shape, mesh_tolerance_mm, mesh_angular_tolerance_deg)
        if len(v):
            lo, hi = v.min(axis=0).astype(float), v.max(axis=0).astype(float)
        else:
            lo = hi = np.zeros(3)
            issues.append(ImportIssue(code="mesh_empty", message="coarse mesh has no triangles", component=comp.id))
        if from_stl and len(v):
            box_lo, box_hi = v.min(axis=0).astype(float), v.max(axis=0).astype(float)
        else:
            box_lo, box_hi = geo.bbox(shape)  # exact box, so the loader's boxes contain every point
        g.box_min_mm = tuple(float(x) - BOX_MARGIN_MM for x in box_lo)
        g.box_max_mm = tuple(float(x) + BOX_MARGIN_MM for x in box_hi)
        g.mesh = MeshRef(
            vertex_start=v_off,
            vertex_count=len(v),
            triangle_start=t_off,
            triangle_count=len(t),
            bbox_min_mm=tuple(float(x) for x in lo),
            bbox_max_mm=tuple(float(x) for x in hi),
        )
        all_v.append(v)
        all_t.append(t)
        v_off += len(v)
        t_off += len(t)
    verts = np.concatenate(all_v) if all_v else np.zeros((0, 3), np.float32)
    tris = np.concatenate(all_t) if all_t else np.zeros((0, 3), np.uint32)
    np.save(root / store.MESH_VERTICES, verts.astype(np.float32), allow_pickle=False)
    np.save(root / store.MESH_TRIANGLES, tris.astype(np.uint32), allow_pickle=False)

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
    manifest.stage = "ready"
    manifest.format_version = FORMAT_VERSION
    manifest.mesh_tolerance_mm = mesh_tolerance_mm
    manifest.mesh_angular_tolerance_deg = mesh_angular_tolerance_deg
    store.write_json(root / store.STRUCTURE, structure)
    store.write_json(root / store.MOTION, motion)
    store.write_json(root / store.MANIFEST, manifest)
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
        **({"converted_from_fusion": converted} if converted else {}),
    }


_PREPARE_CODES = {"child_geometry_removed", "geometry_missing", "geometry_unreadable", "body_count_mismatch", "mesh_empty", "closed_loop", "joint_moves_nothing"}
