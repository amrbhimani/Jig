"""The test robot built in Fusion and imported back (spec 6.1), checked offline.

tests/fusion/recorded/testrobot-import/ holds what the real Fusion runs wrote: the import scan of
the robot built from this definition, and the placements Fusion reported with joints moved. Here
the scan is joined with the native STEP files (Fusion's own exports matched them to 1e-13 relative
volume) and run through `prepare`, `verify` and the round-trip comparison, so the conversion and
comparison logic run without Fusion. The `fusion` test repeats the comparison on a fresh import.

The recording (scan-rev2.json, motion-rev2.json; 2026-12-17) was made from revision 2 of the test
robot as built in the sandbox, so these tests build that revision (`fusion_built_dir`). Fusion's
document ids in it are replaced by urn:recorded:<document>#component-NN. scan-v2.json and
scan-v3.json are the older revision 1 recordings the importer's version-change tests use.
"""

from __future__ import annotations

import ast
import json
import os
import shutil
from pathlib import Path

import numpy as np
import pytest

from jig.testrobot.fusion import MOTION_POSES, motion_plan, read_motion, script_text, write_scripts
from jig.testrobot.roundtrip import compare, compare_motion, markdown

RECORDED = Path(__file__).parents[1] / "fusion" / "recorded" / "testrobot-import"
SECRETS = ["HUB_SECRET_1", "PROJECT_SECRET_2", "ID_3", "TEAM_SECRET_4", "TEAM_SECRET_5"]


@pytest.fixture
def local_config(tmp_path):
    p = tmp_path / "jig-local.json"
    p.write_text(json.dumps({"fusion": {
        "sandbox_hub": "HUB_SECRET_1", "sandbox_project": "PROJECT_SECRET_2", "sandbox_project_id": "ID_3",
        "sandbox_folders": ["parts", "test-robot", "export-checks"],
        "team_hub_read_only": "TEAM_SECRET_4", "team_project_read_only": "TEAM_SECRET_5"}}), encoding="utf-8")
    return p


@pytest.fixture(scope="session")
def imported_dir(tmp_path_factory, fusion_built_dir) -> Path:
    """The recorded scan with the native STEP files, prepared."""
    from jig.snapshot import store
    from jig.snapshot.prepare import prepare

    native = fusion_built_dir / "snapshot"
    root = tmp_path_factory.getbasetemp() / "fusion-import"
    if (root / store.MANIFEST).is_file():
        return root
    (root / "fusion").mkdir(parents=True)
    (root / "parts").mkdir()
    shutil.copy(RECORDED / "scan-rev2.json", root / "fusion" / "scan.json")
    scan = json.loads((root / "fusion" / "scan.json").read_text(encoding="utf-8"))
    nstruct = store.read_structure(native)
    ncomp = {c.id: c for c in nstruct.components}
    nocc = {o.id: o.component for o in nstruct.occurrences}
    comp_id = {c["key"]: c["id"] for c in scan["components"]}
    for o in scan["occurrences"]:
        c = ncomp[nocc[o["id"]]]
        if c.geometry is not None and c.geometry.step:
            shutil.copy(native / c.geometry.step, root / "parts" / f"{comp_id[o['component']]}.step")
    prepare(root)
    return root


def test_prepare_and_verify_the_recorded_import(imported_dir):
    from jig.snapshot import store
    from jig.snapshot.verify import verify

    m = store.read_manifest(imported_dir)
    assert m.stage == "ready" and m.source_up_axis == "+y"
    assert [i.code for i in m.issues] == ["joint_no_limits"]
    r = verify(imported_dir, source="both")
    assert r["ok"] and r["checked"] == 70 and r["mismatch_count"] == 0  # 35 parts with geometry (revision 2), two checks each


def test_roundtrip_matches_the_native_snapshot(fusion_built_dir, imported_dir):
    r = compare(fusion_built_dir / "snapshot", imported_dir)
    bad = [x for x in r["rows"] if not x["ok"]]
    assert r["ok"], (bad, r["mismatches"][:5])
    rows = {x["what"]: x for x in r["rows"]}
    assert rows["placements (saved pose)"]["compared"] == 100 and rows["placements (saved pose)"]["worst"] < 1e-9
    assert rows["joints present"]["compared"] == 22
    assert rows["joint axes, origins, values and limits"]["worst"] < 1e-9
    assert rows["joints with no limits (planted fault)"]["compared"] == 1
    assert "| placements (saved pose) | 100 | 0 |" in markdown(r["rows"], ["what", "compared", "mismatched"])


def test_roundtrip_finds_a_difference(fusion_built_dir, imported_dir, tmp_path):
    from jig.snapshot import store

    copy = tmp_path / "changed"
    shutil.copytree(imported_dir, copy)
    s = store.read_structure(copy)
    o = next(o for o in s.occurrences if o.id == "Lift:1+Lift Carriage:1")
    o.placement[11] += 0.01
    o.hidden = True
    store.write_json(copy / store.STRUCTURE, s)
    mo = store.read_motion(copy)
    j = next(j for j in mo.joints if j.name == "Lift")
    j.dofs[0].max_mm = 299.0
    store.write_json(copy / store.MOTION, mo)
    r = compare(fusion_built_dir / "snapshot", copy)
    assert not r["ok"]
    whats = {m["what"] for m in r["mismatches"]}
    assert {"placements (saved pose)", "hidden flags", "joint axes, origins, values and limits"} <= whats


def test_motion_matches_fusion(fusion_built_dir, imported_dir):
    poses = read_motion(RECORDED / "motion-rev2.json")
    assert [p["name"] for p in poses] == [p["name"] for p in MOTION_POSES]
    r = compare_motion(fusion_built_dir / "snapshot", imported_dir, poses)
    assert r["ok"], r["rows"]
    rows = {x["pose"]: x for x in r["rows"]}
    assert rows["lift up"]["moved"] == 1 and rows["everything at once"]["moved"] == 14
    # Fusion holds the left wheels about -x, so the import's values are the native ones negated
    assert rows["wheels and transfer"]["import_values"]["Drive FL"] == -45.0


# ---------------------------------------------------------------- the Fusion builder scripts


def test_builder_scripts(fusion_built_dir, tmp_path, local_config):
    r = write_scripts(fusion_built_dir / "robot-definition.json", tmp_path / "scripts", local_config=local_config)
    names = [Path(s["script"]).name for s in r["scripts"]]
    assert names == ["01-linked-document-turret.py", "02-root-document-geometry.py", "03-root-document-links-joints-groups.py"]
    assert [s["joints"] for s in r["scripts"]] == [2, 0, 20]
    for s in r["scripts"]:
        text = Path(s["script"]).read_text(encoding="utf-8")
        ast.parse(text)
        for secret in SECRETS:
            assert secret not in text
        # joints are aimed by reading back the direction Fusion moves them
        assert "def aimed(" in text and "rotationAxisVector" in text


def test_motion_script(fusion_built_dir, tmp_path, local_config):
    plan = motion_plan(fusion_built_dir / "robot-definition.json", "jig-test-robot", tmp_path / "m.json", local_config=local_config)
    assert plan["stage"] == "motion" and set(plan["axes"]) == {n for p in MOTION_POSES for n in p["pose"]}
    assert np.allclose(plan["axes"]["Lift"], (0, 1, 0))  # robot +z is Fusion +y in a Y-up document
    text = script_text(plan)
    ast.parse(text)
    assert "raise Exception('JIG_ROLLBACK" in text


@pytest.mark.fusion
def test_fresh_import_matches(fusion_built_dir):
    """Run after a real import: JIG_FUSION_IMPORT is the prepared import folder of the sandbox
    robot, JIG_FUSION_MOTION (optional) the motion script's output."""
    imported = os.environ.get("JIG_FUSION_IMPORT")
    if not imported:
        pytest.skip("set JIG_FUSION_IMPORT to a prepared import of the sandbox test robot")
    r = compare(fusion_built_dir / "snapshot", imported)
    assert r["ok"], r["mismatches"][:10]
    motion = os.environ.get("JIG_FUSION_MOTION")
    if motion:
        assert compare_motion(fusion_built_dir / "snapshot", imported, read_motion(motion))["ok"]
