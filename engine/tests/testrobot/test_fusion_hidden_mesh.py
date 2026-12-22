"""Hidden parts as meshes: Fusion's STEP export leaves hidden geometry out, so the read-only import
writes each hidden part's bodies as STL (Fusion 2707 exports a single body whether shown or not).
These tests use the synthetic test robot only: its deck plate and turret cover are hidden."""

from __future__ import annotations

import ast
import json
import shutil
from pathlib import Path

import numpy as np
import pytest

from jig.core import JigError
from jig.fusion.importer import import_plan, script_text, write_import_script
from jig.snapshot import geometry as geo

RECORDED = Path(__file__).parents[1] / "fusion" / "recorded" / "testrobot-import"
HIDDEN = ("deck-plate", "turret-cover")


def write_stl(path: Path, v: np.ndarray, t: np.ndarray) -> None:
    tri = np.asarray(v, np.float32)[np.asarray(t, np.int64)]
    rec = np.zeros(len(tri), dtype=np.dtype([("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")]))
    rec["v"] = tri
    path.write_bytes(b"\0" * 80 + np.uint32(len(tri)).tobytes() + rec.tobytes())


def box_mesh(dx, dy, dz):
    v = np.array([[x, y, z] for x in (0, dx) for y in (0, dy) for z in (0, dz)], float)
    # outward-facing triangles of the 8 corners (index = 4x + 2y + z)
    t = [(0, 1, 3), (0, 3, 2), (4, 6, 7), (4, 7, 5), (0, 4, 5), (0, 5, 1), (2, 3, 7), (2, 7, 6), (0, 2, 6), (0, 6, 4), (1, 5, 7), (1, 7, 3)]
    return v, np.array(t)


def test_stl_becomes_a_closed_solid(tmp_path):
    v, t = box_mesh(10, 20, 30)
    write_stl(tmp_path / "box.stl", v, t)
    s = geo.read_shape(tmp_path / "box.stl")
    m = geo.measure(s, [1.0])
    assert m["volume_mm3"] == pytest.approx(6000)
    assert np.allclose(m["bbox_max_mm"], (10, 20, 30)) and m["body_count"] == 1


def test_open_stl_is_refused(tmp_path):
    v, t = box_mesh(10, 10, 10)
    write_stl(tmp_path / "open.stl", v, t[:-2])
    with pytest.raises(JigError) as e:
        geo.read_stl_solid(tmp_path / "open.stl")
    assert e.value.code == "stl_not_closed"


def test_read_pass_writes_hidden_parts_as_meshes_by_default(tmp_path):
    plan = import_plan(tmp_path, "Robot")
    assert plan["mode"] == "read" and plan["hidden_parts"] == "mesh" and plan["mesh_deviation_mm"] == 0.02
    text = script_text(plan)
    ast.parse(text)
    assert "createSTLExportOptions(b, tmp)" in text and "MillimeterDistanceUnits" in text
    r = write_import_script(tmp_path / "s.py", tmp_path / "out", "Robot")
    assert r["read_only"] and r["hidden_parts"] == "mesh"
    with pytest.raises(JigError):
        import_plan(tmp_path, "Robot", hidden_parts="exact")


def test_hidden_pass_is_marked_sandbox_only(tmp_path):
    cfg = tmp_path / "jig-local.json"  # the hidden pass needs a config; none is in the repository
    cfg.write_text(json.dumps({"fusion": {"sandbox_hub": "HUB_1", "sandbox_project": "PROJECT_2",
                                          "sandbox_folders": ["test-robot"]}}), encoding="utf-8")
    r = write_import_script(tmp_path / "s.py", tmp_path / "out", "Robot", hidden_pass=True, local_config=cfg)
    assert not r["read_only"] and "never a team's own document" in r["run"]


@pytest.fixture(scope="module")
def mesh_import(tmp_path_factory, fusion_built_dir) -> Path:
    """The recorded scan with native STEP files, the two hidden parts as STL meshes instead."""
    from jig.snapshot import store
    from jig.snapshot.prepare import prepare

    native = fusion_built_dir / "snapshot"
    root = tmp_path_factory.mktemp("mesh-import")
    (root / "fusion").mkdir()
    (root / "parts").mkdir()
    shutil.copy(RECORDED / "scan-rev2.json", root / "fusion" / "scan.json")
    (root / "fusion" / "plan.json").write_text(json.dumps({"mesh_deviation_mm": 0.005}), encoding="utf-8")
    scan = json.loads((root / "fusion" / "scan.json").read_text(encoding="utf-8"))
    nstruct = store.read_structure(native)
    ncomp = {c.id: c for c in nstruct.components}
    nocc = {o.id: o.component for o in nstruct.occurrences}
    comp_id = {c["key"]: c["id"] for c in scan["components"]}
    for o in scan["occurrences"]:
        cid = comp_id[o["component"]]
        c = ncomp[nocc[o["id"]]]
        if c.geometry is None or not c.geometry.step:
            continue
        if cid in HIDDEN:
            v, t = geo.mesh(geo.read_step(native / c.geometry.step), 0.005, 5)
            write_stl(root / "parts" / f"{cid}.b0.stl", v, t)
        else:
            shutil.copy(native / c.geometry.step, root / "parts" / f"{cid}.step")
    prepare(root)
    return root


def test_mesh_parts_are_prepared_flagged_and_verified(mesh_import):
    from jig.snapshot import store
    from jig.snapshot.verify import verify

    m = store.read_manifest(mesh_import)
    mesh_issues = [i for i in m.issues if i.code == "geometry_mesh_only"]
    assert sorted(i.component for i in mesh_issues) == sorted(HIDDEN)
    assert all("0.005 mm" in i.message for i in mesh_issues)
    assert not [i for i in m.issues if i.code in ("geometry_not_exported", "geometry_missing", "geometry_unreadable")]
    s = {c.id: c for c in store.read_structure(mesh_import).components}
    for cid in HIDDEN:
        g = s[cid].geometry
        assert g.mesh_only and g.step is None and g.stl == [f"parts/{cid}.b0.stl"] and g.brep and g.mesh
    assert not s["flywheel"].geometry.mesh_only
    r = verify(mesh_import, source="both")
    assert r["ok"] and r["checked"] == 70, r["mismatches"]
    assert sorted(a["component"] for a in r["approximate"]) == sorted(HIDDEN)


def test_mesh_part_with_wrong_size_fails_verify(mesh_import, tmp_path):
    from jig.snapshot import store
    from jig.snapshot.verify import verify

    copy = tmp_path / "bad"
    shutil.copytree(mesh_import, copy)
    v, t = box_mesh(10, 10, 10)
    write_stl(copy / "parts" / "deck-plate.b0.stl", v, t)
    r = verify(copy, source="step")
    assert not r["ok"]
    bad = [x for x in r["mismatches"] if x["component"] == "deck-plate"]
    assert bad and {c["what"] for c in bad[0]["checks"]} >= {"volume_mm3", "bbox_min_mm"}
    assert store.read_manifest(copy).stage == "ready"


def test_roundtrip_still_matches_with_mesh_parts(fusion_built_dir, mesh_import):
    from jig.testrobot.roundtrip import compare

    r = compare(fusion_built_dir / "snapshot", mesh_import)
    assert r["ok"], [x for x in r["rows"] if not x["ok"]]


def test_inside_out_stl_still_gives_positive_volume(tmp_path):
    v, t = box_mesh(10, 20, 30)
    write_stl(tmp_path / "inside-out.stl", v, t[:, ::-1])
    assert geo.measure(geo.read_stl_solid(tmp_path / "inside-out.stl"), [1.0])["volume_mm3"] == pytest.approx(6000)


def test_ascii_stl(tmp_path):
    v, t = box_mesh(2, 3, 4)
    lines = ["solid box"]
    for tri in v[t]:
        lines += ["facet normal 0 0 0", "outer loop", *[f"vertex {x} {y} {z}" for x, y, z in tri], "endloop", "endfacet"]
    (tmp_path / "a.stl").write_text("\n".join(lines + ["endsolid box"]), encoding="utf-8")
    assert geo.measure(geo.read_stl_solid(tmp_path / "a.stl"), [1.0])["volume_mm3"] == pytest.approx(24)


def test_mesh_density_setting_is_in_degrees():
    """Fusion 2707 reads STLExportOptions.normalDeviation in degrees: radians(10) gave a 943,470-triangle
    screw where 10 gives 35,794."""
    text = script_text(import_plan("/x", "Robot"))
    assert "o.normalDeviation = 10.0" in text and "normalDeviation = math.radians" not in text


def test_verify_measures_again_adaptively_before_a_mismatch(mesh_import, monkeypatch):
    """OCC's default volume integration can be 0.5 % off on freeform faces (seen on real threads);
    verify re-measures with adaptive integration before calling a volume or centre of mass wrong."""
    from jig.snapshot import verify as ver

    real = geo.measure
    calls = []

    def default_is_off(shape, densities=None, eps=None):
        m = real(shape, densities, eps)
        calls.append(eps)
        if eps is None:
            m["volume_mm3"] *= 1.005
        return m

    monkeypatch.setattr(geo, "measure", default_is_off)
    r = ver.verify(mesh_import, source="step")
    assert r["ok"], r["mismatches"]
    assert ver.ADAPTIVE_EPS in calls
    # a part that is really wrong still fails after the second measurement
    monkeypatch.setattr(geo, "measure", lambda s, d=None, eps=None: {**real(s, d, eps), "volume_mm3": 1.0})
    assert not ver.verify(mesh_import, source="step")["ok"]


def test_verify_checks_a_failing_box_on_a_fine_mesh(mesh_import, monkeypatch):
    """OCC's exact box can be loose on trimmed freeform faces (6.5 mm on a real part); verify checks a
    failing box on a fine mesh, and a part that really is larger still fails."""
    from jig.snapshot.verify import verify

    real = geo.bbox
    monkeypatch.setattr(geo, "bbox", lambda s: (real(s)[0], tuple(x + 5.0 for x in real(s)[1])))
    r = verify(mesh_import, source="step")
    # mesh-only parts are flat triangles, whose exact box is tight: no second look for them
    assert sorted(x["component"] for x in r["mismatches"]) == sorted(HIDDEN), r["mismatches"]
    monkeypatch.setattr(geo, "mesh_bbox", lambda s, d=0.002: (real(s)[0], tuple(x + 5.0 for x in real(s)[1])))
    assert len(verify(mesh_import, source="step")["mismatches"]) > len(HIDDEN)


def test_mesh_bbox_and_validity():
    from build123d import Box, Cylinder

    lo, hi = geo.mesh_bbox(Cylinder(10, 20).wrapped, 0.002)
    assert np.allclose(lo, (-10, -10, -10), atol=0.003) and np.allclose(hi, (10, 10, 10), atol=0.003)
    assert geo.is_valid(Box(1, 1, 1).wrapped)


MESH_AUDIT_BOUND_S = 300.0  # 100 to 170 s measured with 4 workers (native: 55 s); over 1,000 s before the mesh path


@pytest.mark.slow
def test_audit_with_mesh_only_parts_is_quick_and_marked_approximate(mesh_import, fusion_built_dir):
    """The faulty robot with its two hidden parts as meshes (a Fusion import): the whole audit, motion
    and combined poses included, finishes within a bound (a mesh-only part takes the mesh path in
    every sweep, not an exact search against each of its triangles), finds the geometry faults with
    the native robot's numbers, leaves nothing unmeasured, and marks as approximate the dimensions
    measured on a mesh-only part and no others."""
    import os
    import time

    from jig import audit
    from jig.snapshot.loader import load

    t = time.perf_counter()
    rep = audit.run(mesh_import)
    took = time.perf_counter() - t
    print(f"\nmesh-only audit: {took:.1f} s, by check {rep.checked['run']['time_by_check_s']}")
    assert took < MESH_AUDIT_BOUND_S * (2 if os.environ.get("CI") else 1)
    truth = json.loads((fusion_built_dir / "ground-truth.json").read_text(encoding="utf-8"))
    sc = audit.score(rep, truth)
    # the team notes are not in this import; everything else is found with the native numbers
    assert [m["fault"] for m in sc["missed"]] == ["stale_note"], sc["missed"]
    assert sc["found_with_numbers"] == sc["found"] == len(truth["faults"]) - 1, sc["matches"]
    # the planted shaft really overlaps its two bearings (native parts, exactly as in the native robot), so it is not swept in them
    (shaft, *bearings) = next(f["occurrences"][:3] for f in truth["faults"] if f["id"] == "shaft_off_bearing")
    clashing = [u for u in rep.unknowns if u["kind"] == "clashing_pairs_not_swept"]
    assert [(u["joints"], sorted(map(sorted, u["pairs"]))) for u in clashing] == [(["Transfer B"], sorted(sorted((shaft, b)) for b in bearings))]
    assert {u["kind"] for u in rep.unknowns if u not in clashing} <= {"import_issue", "joint_no_limits", "pose_not_modelled", "starting_pose_not_named",
                                                "parts_not_in_library"}, rep.unknowns
    hidden = {o.id for o in load(mesh_import).structure.occurrences if o.component in HIDDEN}
    marked = [f for f in rep.findings if f.get("approximate")]
    assert {f["check"] for f in marked} >= {"motion", "modelling"}  # the hidden deck: hit by the lift, 2 mm under a motor
    for f in marked:
        assert hidden & set(f["parts"]) and "known only as a mesh" in f["summary"]
    for f in rep.findings:
        if hidden & set(f["parts"]) and not f.get("approximate"):
            assert "material" in f["summary"], f["summary"]
