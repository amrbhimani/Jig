"""A part document (one part's bodies in the root component, no occurrences) re-imports as one
part placed once at the origin. Before this, the importer reported the root bodies and imported
nothing, so the export suite's re-import of every single-part document came back empty."""

from __future__ import annotations

import json
from pathlib import Path

from build123d import Box, export_step

from jig.snapshot import store
from jig.snapshot.prepare import prepare

IDENTITY = [1.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 1.0]


def _scan(name: str) -> dict:
    """What import_runtime.scan writes for a part document holding a 40 x 20 x 10 mm block."""
    body = {"name": "Body1", "material": "PETG", "density_g_per_cm3": 1.27, "mass_g": 10.16, "volume_mm3": 8000.0,
            "area_mm2": 2800.0, "com_mm": [0.0, 0.0, 5.0], "faces": 6, "hidden": False}
    src = {"volume_mm3": 8000.0, "bbox_min_mm": [-20.0, -10.0, 0.0], "bbox_max_mm": [20.0, 10.0, 10.0], "face_count": 6,
           "com_mm": [0.0, 0.0, 5.0], "mass_g": 10.16, "area_mm2": 2800.0}
    comp = {"key": "urn:recorded:root#root", "name": name, "part_number_text": None, "description": None,
            "document": "root", "linked": False, "bodies": [body], "source": src, "fingerprint": "0123456789abcdef",
            "children": 0, "mesh_bodies": 0, "root": True, "id": "block"}
    occ = {"id": name, "name": name, "fusion_name": name, "component": comp["key"], "parent": None,
           "placement_fusion_mm": IDENTITY, "light_bulb_on": True, "visible": True, "grounded": True,
           "referenced": False, "suppressed": False, "root": True}
    return {"format": "jig-fusion-scan", "format_version": 1, "scanned_at": "2026-12-20T00:00:00Z",
            "fusion_version": "2707.1.23", "document": {"name": name, "version": 1, "modified": False},
            "root_component": name, "up_vector": [0.0, 0.0, 1.0], "default_material_preference": "Steel",
            "root_material": "Steel",
            "documents": [{"key": "root", "name": name, "version": 1, "latest_version": 1, "saved_at": "2026-12-20T00:00:00Z",
                           "fusion_id": "urn:recorded:root", "is_root": True}],
            "components": [comp], "occurrences": [occ], "joints": [], "rigid_groups": [],
            "issues": [{"code": "part_document", "message": "a part document: its 1 solid bodies in the root component "
                        "are imported as one part placed at the origin"}]}


def test_a_part_document_prepares_as_one_part(tmp_path: Path):
    root = tmp_path / "imp"
    (root / "fusion").mkdir(parents=True)
    (root / "parts").mkdir()
    (root / "fusion" / "scan.json").write_text(json.dumps(_scan("Block")), encoding="utf-8")
    export_step(Box(40, 20, 10).translate((0, 0, 5)), str(root / "parts" / "block.step"))
    prepare(root)
    s = store.read_structure(root)
    assert [c.id for c in s.components if c.geometry is not None] == ["block"]
    (occ,) = s.occurrences
    assert occ.component == "block" and occ.parent is None
    m = store.read_manifest(root)
    assert m.stage == "ready"
    assert [i.code for i in m.issues] == ["part_document"]


def test_the_runtime_imports_root_bodies_only_for_a_part_document():
    from jig.fusion.importer import RUNTIME

    text = Path(RUNTIME).read_text(encoding="utf-8")
    assert "if root_solids and root.occurrences.count == 0:" in text
    assert "'code': 'root_bodies'" in text  # an assembly's stray root bodies are still only reported
