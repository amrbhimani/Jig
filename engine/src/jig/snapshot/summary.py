"""Compact summary of a snapshot for `jig snapshot info` (no geometry kernel needed)."""

from __future__ import annotations

from pathlib import Path

from jig.snapshot import store


def needs_geometry(comp) -> bool:
    """A component that should have a mesh: it has bodies, or names a geometry file."""
    g = comp.geometry
    return bool(comp.bodies) or (g is not None and (g.step is not None or bool(g.stl)))


def missing_geometry_fix(root: Path) -> str:
    """What to do about parts with no geometry: re-run the export that writes them, then prepare."""
    from jig.fusion.importer import is_fusion_import

    if is_fusion_import(root):
        return (f"the Fusion import has not written these parts' files to {root / store.PARTS_DIR}: run the import "
                f"script in Fusion again until it reports every part exported, then `jig snapshot prepare {root}`; "
                "`manifest.json` issues name each part")
    return (f"put each component's STEP (or STL) file where structure.json says, under {root / store.PARTS_DIR}, then "
            f"`jig snapshot prepare {root}`; `manifest.json` issues name each part")


def _differs(root: Path) -> dict:
    """The parts the team marked as different from the real robot, with their reasons."""
    marks = store.read_team(root).differs
    return {"differs": [{"occurrence": d.occurrence, "reason": d.reason} for d in marks]} if marks else {}


def info(root: str | Path) -> dict:
    root = Path(root)
    manifest = store.read_manifest(root)
    structure = store.read_structure(root)
    motion = store.read_motion(root)
    notes = store.read_notes(root)
    comps = {c.id: c for c in structure.components}
    occ = structure.occurrences
    with_geom = [o for o in occ if comps[o.component].geometry is not None]
    meshed = [c.id for c in structure.components if c.geometry is not None and c.geometry.mesh is not None]
    no_mesh = [c.id for c in structure.components if needs_geometry(c) and c.id not in set(meshed)]
    bodies = [b for c in structure.components for b in c.bodies]
    joints = []
    no_limits = []
    for j in motion.joints:
        entry: dict = {"name": j.name, "type": j.type}
        for d in j.dofs:
            if d.kind == "rotate":
                entry[f"{d.name}_deg"] = [d.value_deg, d.min_deg, d.max_deg]
            else:
                entry[f"{d.name}_mm"] = [d.value_mm, d.min_mm, d.max_mm]
        if j.suppressed:
            entry["suppressed"] = True
        if j.type != "rigid":
            entry["moves"] = len(j.moves)
        joints.append(entry)
        if j.type != "rigid" and not j.suppressed and j.no_limits:
            no_limits.append(j.name)
    no_material = sorted({c.id for c in structure.components for b in c.bodies if not b.material})
    default_material = sorted(
        {c.id for c in structure.components for b in c.bodies if manifest.default_material and b.material == manifest.default_material}
    )
    no_source = sorted(c.id for c in structure.components if c.bodies and c.source is None)
    part_numbers = sorted({c.part_number.sku for c in structure.components if c.part_number})
    return {
        "robot": manifest.robot_name,
        "stage": manifest.stage,
        **_stage_fix(root, manifest.stage, no_mesh),
        "format_version": manifest.format_version,
        "imported_at": manifest.imported_at,
        "documents": [{"name": d.name, "version": d.version, "saved_at": d.saved_at, "root": d.is_root} for d in manifest.documents],
        "counts": {
            "components": len(structure.components),
            "components_with_geometry": sum(1 for c in structure.components if c.geometry is not None),
            "components_meshed": len(meshed),
            "occurrences": len(occ),
            "occurrences_with_geometry": len(with_geom),
            "hidden_occurrences": sum(1 for o in occ if o.hidden),
            "linked_components": sum(1 for c in structure.components if c.linked),
            "bodies": len(bodies),
            "joints": len(motion.joints),
            "rigid_groups": len(motion.rigid_groups),
            "links": len(motion.links),
            "part_numbers": len(part_numbers),
            "notes": len(notes.notes),
            "claims": sum(len(n.claims) for n in notes.notes),
        },
        "joints": joints,
        **_field(root),
        **_differs(root),
        "unknowns": {
            "joints_without_limits": no_limits,
            "components_without_material": no_material,
            "components_at_default_material": default_material,
            "default_material": manifest.default_material,
            "components_without_source_numbers": no_source,
            "import_issues": [i.model_dump(exclude_none=True) for i in manifest.issues],
        },
        "sizes_bytes": store.folder_sizes(root),
    }


def _stage_fix(root: Path, stage: str, no_mesh: list[str]) -> dict:
    """What info adds after the stage: why a snapshot cannot be loaded yet, or which parts lack geometry."""
    if stage == "raw":
        return {"fix": f"run `jig snapshot prepare {root}`"}
    if stage == "incomplete":
        return {"stage_reason": f"no part has geometry ({len(no_mesh)} components with bodies have none)",
                "fix": missing_geometry_fix(root)}
    if no_mesh:
        return {"without_geometry": len(no_mesh), "fix": missing_geometry_fix(root)}
    return {}


def _field(root: Path) -> dict:
    """The field components (not the robot): what the audit leaves out of size, mass and rules."""
    from jig.snapshot.field import listing

    f = listing(root)
    if not f["field"] and not f["not_field"]:
        return {"field": [], "field_note": "no field components: every part counts as robot (mark tiles with `jig snapshot field DIR --add NAME`)"}
    return f
