"""Compact summary of a snapshot for `jig snapshot info` (no geometry kernel needed)."""

from __future__ import annotations

from pathlib import Path

from jig.snapshot import store


def info(root: str | Path) -> dict:
    root = Path(root)
    manifest = store.read_manifest(root)
    structure = store.read_structure(root)
    motion = store.read_motion(root)
    notes = store.read_notes(root)
    comps = {c.id: c for c in structure.components}
    occ = structure.occurrences
    with_geom = [o for o in occ if comps[o.component].geometry is not None]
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
        "format_version": manifest.format_version,
        "imported_at": manifest.imported_at,
        "documents": [{"name": d.name, "version": d.version, "saved_at": d.saved_at, "root": d.is_root} for d in manifest.documents],
        "counts": {
            "components": len(structure.components),
            "components_with_geometry": sum(1 for c in structure.components if c.geometry is not None),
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
