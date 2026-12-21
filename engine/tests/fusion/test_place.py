"""Placing exported parts in a robot copy (spec 6.6), tested without Fusion.

The plan is checked against the Jig test robot (built in Fusion Y-up, so --source-up +y), the
runtime's guard runs against fake Fusion objects, and `compare` and `verify_import` read
synthetic reports made from the expectation.
"""

import ast
import json
from pathlib import Path

import numpy as np
import pytest

from jig.core import JigError
from jig.fusion import place
from jig.fusion.place import (
    compare,
    make_place_plan,
    mat_diff,
    parse_output,
    verify_import,
    write_copy_script,
    write_place_script,
)

BRIEFS = Path(__file__).parents[2] / "examples" / "briefs"
FIN = BRIEFS / "transfer-fin" / "brief.json"
RAIL = BRIEFS / "rail-sensor-mount" / "brief.json"
COPY = "jig-test-robot - Jig copy"


@pytest.fixture(scope="module")
def snapshot_dir(tmp_path_factory) -> Path:
    from jig.testrobot.write import make_snapshot

    out = tmp_path_factory.getbasetemp() / "robots" / "clean-r2"  # the revision built in Fusion
    if not (out / "ground-truth.json").is_file():
        make_snapshot(out, faults=set(), revision=2)
    return out / "snapshot"


@pytest.fixture(scope="module")
def local_config(tmp_path_factory):
    p = tmp_path_factory.mktemp("cfg") / "jig-local.json"
    p.write_text(json.dumps({"fusion": {
        "sandbox_hub": "HUB_1", "sandbox_project": "PROJECT_2", "sandbox_project_id": "ID_3",
        "sandbox_folders": ["parts", "test-robot", "export-checks"],
        "team_hub_read_only": "TEAM_4", "team_project_read_only": "TEAM_5"}}), encoding="utf-8")
    return p


@pytest.fixture(scope="module")
def fin(snapshot_dir, local_config):
    return make_place_plan(FIN, snapshot_dir, copy_name=COPY, source_up="+y", local_config=local_config)


@pytest.fixture(scope="module")
def rail(snapshot_dir, local_config):
    return make_place_plan(RAIL, snapshot_dir, copy_name=COPY, source_up="+y", local_config=local_config, audit=False)


# ---------------------------------------------------------------- the plan

def test_fin_placement_in_fusion_frame(fin):
    plan, expect = fin
    (p,) = plan["parts"]
    assert p["id"] == "fin" and p["attach_to"] == "Transfer:1+Whip Hub:1"
    assert p["document"].startswith("Jig - Transfer fin - ")
    assert p["occurrence"] == p["document"] + ":1"
    assert p["joint_name"] == "Jig: Transfer fin to Whip Hub:1"
    # robot (18, -60, 77.5) z-up -> Fusion Y-up (x, z, -y) = (18, 77.5, 60); rotation: robot z -> Fusion y
    want = [1, 0, 0, 18, 0, 0, 1, 77.5, 0, -1, 0, 60, 0, 0, 0, 1]
    assert np.allclose(p["placement_fusion_mm"], want)
    S = np.asarray(expect["source_to_robot"]).reshape(4, 4)
    assert np.allclose(S @ np.asarray(want).reshape(4, 4), np.asarray(p["placement_robot_mm"]).reshape(4, 4))


def test_fin_motion_test_turns_with_shaft_a(fin):
    plan, _ = fin
    (m,) = plan["motion_tests"]
    assert m["joint"] == "Transfer A" and m["kind"] == "rotate"
    assert m["value_saved"] == 0.0 and m["delta"] == 90.0
    # +90 deg about +x through (0, -60, 70): the fin root offset (0, 0, 7.5) turns to (0, -7.5, 0)
    E = np.asarray(m["expected_robot_mm"]).reshape(4, 4)
    assert np.allclose(E[:3, 3], [18, -67.5, 70])
    assert np.allclose(E[:3, :3] @ [0, 0, 1], [0, -1, 0])
    assert np.allclose(m["expected_fusion_mm"][3::4][:3], [18, 70, 67.5])


def test_fin_interference_set_and_audit(fin):
    plan, expect = fin
    occ = plan["parts"][0]["occurrence"]
    assert plan["interference"]["new"] == [occ]
    assert "Transfer:1+Whip Hub:1" in plan["interference"]["neighbours"]
    assert expect["audit"]["clashes"] == []
    assert [c["parts"] for c in expect["audit"]["contacts"]] == [sorted([occ, "Transfer:1+Whip Hub:1"])]


def test_rail_parts_on_fixed_channels(rail):
    plan, expect = rail
    assert [p["id"] for p in plan["parts"]] == ["sensor-bracket", "sensor-plate", "rail-cover-strip"]
    assert plan["motion_tests"] == []
    assert len(expect["motion_notes"]) == 3 and all("fixed to the robot frame" in n["note"] for n in expect["motion_notes"])
    assert expect["audit"] is None
    pl = {p["id"]: p["placement_fusion_mm"] for p in plan["parts"]}
    assert np.allclose(pl["sensor-plate"][3::4][:3], [128, 100, 0])
    assert np.allclose(pl["rail-cover-strip"][3::4][:3], [-144, 72, 0])


def test_documents_and_parts_options(snapshot_dir, local_config):
    plan, _ = make_place_plan(RAIL, snapshot_dir, copy_name=COPY, source_up="+y", local_config=local_config,
                              parts=["sensor-plate"], documents={"sensor-plate": "Plate doc"}, audit=False, mode="check")
    assert plan["mode"] == "check"
    assert [(p["document"], p["occurrence"]) for p in plan["parts"]] == [("Plate doc", "Plate doc:1")]


@pytest.mark.parametrize("kw, code", [
    ({"copy_name": "jig-test-robot"}, "not_a_copy"),
    ({"copy_name": None}, "no_robot_copy"),
    ({"copy_name": COPY, "parts_folder": "test-robot"}, "bad_folder"),
    ({"copy_name": COPY, "parts": ["drive-hub"]}, "not_placed"),
    ({"copy_name": COPY, "parts": ["nope"]}, "unknown_part"),
    ({"copy_name": COPY, "mode": "save"}, "bad_option"),
    ({"copy_name": COPY, "source_up": "up"}, "bad_option"),
])
def test_plan_refusals(snapshot_dir, local_config, kw, code):
    kw = {"source_up": "+y", **kw}
    with pytest.raises(JigError) as e:
        make_place_plan(FIN, snapshot_dir, local_config=local_config, audit=False, **kw)
    assert e.value.code == code


def test_native_snapshot_needs_source_up(snapshot_dir, local_config):
    with pytest.raises(JigError) as e:
        make_place_plan(FIN, snapshot_dir, copy_name=COPY, local_config=local_config, audit=False)
    assert e.value.code == "no_source_frame"


def test_script_and_expectation_files(tmp_path, snapshot_dir, local_config):
    out = tmp_path / "place.py"
    r = write_place_script(FIN, snapshot_dir, out, copy_name=COPY, source_up="+y", local_config=local_config, audit=False)
    assert r["ok"] and r["motion_tests"] == [{"part": "fin", "joint": "Transfer A", "delta": 90.0}]
    text = out.read_text(encoding="utf-8")
    ast.parse(text)
    assert "Placer(PLAN).run()" in text and "HUB_1" not in text  # names are read in Fusion, never written
    assert json.loads((tmp_path / "place.expect.json").read_text(encoding="utf-8"))["copy_name"] == COPY
    assert "def version_after_save(" in Path(r["script"]).read_text(encoding="utf-8")


def test_copy_script(tmp_path, local_config):
    out = tmp_path / "copy.py"
    r = write_copy_script(out, source_name="jig-test-robot", copy_name=COPY, local_config=local_config)
    assert r["ok"] and r["folder"] == "test-robot" and "copy_robot(PLAN)" in out.read_text(encoding="utf-8")
    ast.parse(out.read_text(encoding="utf-8"))
    for kw, code in [({"source_name": "x", "copy_name": "x copy"}, "not_a_copy"),
                     ({"source_name": "a Jig copy", "copy_name": "b Jig copy"}, "not_a_copy")]:
        with pytest.raises(JigError) as e:
            write_copy_script(out, local_config=local_config, **kw)
        assert e.value.code == code


# ---------------------------------------------------------------- reading results

def _report(plan, expect, *, shift=0.0, fusion_pairs=None):
    parts = [{"id": p["id"], "occurrence": p["occurrence"], "linked": True,
              "placement_fusion_mm": [x + (shift if i == 3 else 0.0) for i, x in enumerate(p["placement_fusion_mm"])]}
             for p in plan["parts"]]
    motion = [{"part": m["part"], "joint": m["joint"], "part_moved_mm": 15.0, "part_turned_deg": 90.0,
               "relative_to_mount_diff_mm": 0.0, "vs_snapshot_diff_mm": 0.0, "vs_snapshot_diff_deg": 0.0,
               "restored_diff_mm": 0.0, "ok": True} for m in plan["motion_tests"]]
    pairs = fusion_pairs if fusion_pairs is not None else [
        {"parts": c["parts"], "volume_mm3": 0.0, "coincident": True} for c in expect["audit"]["contacts"]]
    return {"ok": True, "placements": parts, "motion": motion, "saved": True, "version": 5, "version_before_save": 4,
            "interference": {"bodies": 3, "results": len(pairs), "pairs": pairs, "time_s": 1.0}}


def test_compare_passes_and_catches(fin):
    plan, expect = fin
    good = compare(expect, _report(plan, expect))
    assert good["ok"] and good["interference"]["ok"] and good["saved_version"] == 5
    assert {r["check"] for r in good["rows"]} == {"placement", "follows Transfer A +90", "interference vs jig.audit"}
    assert not compare(expect, _report(plan, expect, shift=0.002))["ok"]
    occ = plan["parts"][0]["occurrence"]
    clash = [{"parts": sorted([occ, "Transfer:1+2106-4008-1200 8mm REX Shaft (120mm):1"]), "volume_mm3": 12.0, "coincident": False}]
    bad = compare(expect, _report(plan, expect, fusion_pairs=clash))
    assert not bad["ok"] and bad["interference"]["fusion_clashes"] and not bad["interference"]["jig_clashes"]
    quiet = compare(expect, _report(plan, expect, fusion_pairs=[]))  # Fusion misses a contact: reported, not failed
    assert quiet["ok"] and quiet["interference"]["jig_touching_not_in_fusion"]


def test_parse_output_reads_rollback_text():
    rep = {"ok": True, "placements": []}
    text = "noise\nJIG_PLACE " + json.dumps(rep) + "\nError: JIG_ROLLBACK: done. JIG_PLACE " + json.dumps(rep) + "'"
    assert parse_output(text) == rep
    with pytest.raises(JigError):
        parse_output("nothing here")


def test_verify_import_on_an_overlay(fin, snapshot_dir):
    from jig.part import build
    from jig.snapshot.loader import load
    from jig.snapshot.overlay import NewPart, Overlay

    _plan, expect = fin
    p = expect["parts"][0]
    shape = build(FIN.parent / "parts" / "fin.yaml", {"fin_len": 36.5}).shape()
    snap = load(snapshot_dir)
    # a stand-in for the re-import: the part under its Fusion document name, where the brief put it
    ov = Overlay(snap, [NewPart("fin", p["document"], shape, p["placement_robot_mm"], attach_to=p["attach_to"])])
    r = verify_import(expect, ov)
    assert r["ok"], r
    moved = list(p["placement_robot_mm"])
    moved[3] += 0.01
    ov2 = Overlay(snap, [NewPart("fin", p["document"], shape, moved, attach_to=p["attach_to"])])
    assert not verify_import(expect, ov2)["ok"]


def test_mat_diff():
    a = np.eye(4)
    b = np.eye(4)
    b[0, 3] = 0.5
    c = np.eye(4)
    c[:3, :3] = [[1, 0, 0], [0, 0, -1], [0, 1, 0]]
    assert mat_diff(a, b) == (0.5, 0.0)
    assert abs(mat_diff(a, c)[1] - 90.0) < 1e-9
    t = 1e-4 * np.pi / 180
    d = np.eye(4)
    d[:3, :3] = [[1, 0, 0], [0, np.cos(t), -np.sin(t)], [0, np.sin(t), np.cos(t)]]
    assert abs(mat_diff(a, d)[1] - 1e-4) < 1e-7


# ---------------------------------------------------------------- the runtime (guards: test_target.py)

def test_runtime_checks_before_any_write():
    src = place.RUNTIME.read_text(encoding="utf-8")
    run = src[src.index("    def run(self):"):src.index("def _copy_folder")]
    assert run.index("self.guard()") < run.index("self.place()") < run.index("self.doc.save(")
    assert run.index("JIG_PLACE_FAILED") < run.index("self.doc.save(")
    cf = src[src.index("def _copy_folder"):src.index("def open_copy")]
    assert cf.index("target_project(") < cf.index("robot_copy(")
    cp = src[src.index("def copy_robot"):]
    assert cp.index("_copy_folder(") < cp.index(".copy(folder)")
    oc = src[src.index("def open_copy"):src.index("def copy_robot")]
    assert oc.index("_copy_folder(") < oc.index("no_modified_open(") < oc.index("open_doc(")


def test_runtime_helpers(monkeypatch):
    from fusion import fakefusion as ff

    g = ff.load_runtime(monkeypatch, place.RUNTIME, ff.app())
    assert g["strip_path"]("Chassis v3:1+Channel v12:2") == "Chassis:1+Channel:2"
    a = [0.0, -1, 0, 5, 1, 0, 0, -2, 0, 0, 1, 7, 0, 0, 0, 1]
    ident = g["mul"](g["inv_rigid"](a), a)
    assert np.allclose(ident, np.eye(4).reshape(16))
    assert g["mat_diff"](a, a) == (0.0, 0.0)


@pytest.fixture(scope="module")
def faulty_snapshot(tmp_path_factory) -> Path:
    """Revision 2 with every fault: the robot the sandbox copy is made from."""
    from jig.testrobot.write import make_snapshot

    out = tmp_path_factory.getbasetemp() / "robots" / "faulty-r2"
    if not (out / "ground-truth.json").is_file():
        make_snapshot(out, revision=2)
    return out / "snapshot"


@pytest.mark.parametrize("brief", [FIN, RAIL])
def test_revision_2_expectations_on_the_sandbox_robot(brief, faulty_snapshot, snapshot_dir, local_config):
    """The expectation the real placement is scored against, on the robot the sandbox holds (revision
    2, faulty: hidden deck, shaft B off its bearings): the same placements and motion as on the clean
    robot, and the audit finds no clash with the new parts, hidden parts included."""
    plan, expect = make_place_plan(brief, faulty_snapshot, copy_name=COPY, source_up="+y", local_config=local_config)
    clean, _ = make_place_plan(brief, snapshot_dir, copy_name=COPY, source_up="+y", local_config=local_config, audit=False)
    for p, c in zip(plan["parts"], clean["parts"], strict=True):
        assert p["attach_to"] == c["attach_to"]
        assert np.allclose(p["placement_fusion_mm"], c["placement_fusion_mm"], atol=1e-9)
    assert [m["joint"] for m in plan["motion_tests"]] == (["Transfer A"] if brief == FIN else [])
    assert expect["audit"]["clashes"] == []
    new = {p["occurrence"] for p in plan["parts"]}
    mounts = {p["attach_to"] for p in plan["parts"]}
    for c in expect["audit"]["contacts"]:  # new parts touch only their mounts and one another
        assert set(c["parts"]) & new and set(c["parts"]) <= new | mounts, c


# ---------------------------------------------------------------- one name per exported document


def _export_fin(tmp_path, local_config, doc_name=None, fin_len=36.5, stem="fin"):
    """`jig fusion-script` for the transfer fin as the brief builds it; returns its result."""
    from jig.fusion.writer import write_script

    return write_script(FIN.parent / "parts" / "fin.yaml", tmp_path / f"{stem}.py", overrides={"fin_len": fin_len},
                        local_config=local_config, doc_name=doc_name)


def _fin_doc(snapshot_dir, local_config, **kw):
    plan, _ = make_place_plan(FIN, snapshot_dir, copy_name=COPY, source_up="+y", local_config=local_config,
                              parts=["fin"], audit=False, mode="check", **kw)
    (p,) = plan["parts"]
    return p["document"], p["document_from"]


def test_fake_fusion_saves_beside_a_same_named_document(monkeypatch):
    """The export saves under 'name (2)' when its folder already holds 'name': the self-check's
    'document' is the name that counts, not the plan's."""
    from fusion import fakefusion as ff
    from jig.fusion.writer import RUNTIME

    proj = ff.project(tree={"parts": ["My fin", "My fin (2)", "Other"]})
    g = ff.load_runtime(monkeypatch, RUNTIME, ff.app(projects=[proj]))
    folder = proj.rootFolder.dataFolders.itemByName("parts")
    assert g["free_doc_name"](folder, "My fin") == "My fin (3)"
    assert g["free_doc_name"](folder, "New") == "New"


def test_placement_reads_the_name_the_export_used(tmp_path, snapshot_dir, local_config):
    """The export was written with --doc-name; placement used to assume the default name."""
    from jig.fusion.writer import make_plan

    res = _export_fin(tmp_path, local_config, doc_name="My fin")
    rec = json.loads(Path(res["record"]).read_text(encoding="utf-8"))
    assert rec["document"] == "My fin" and rec["saved_document"] is None and res["record"].endswith("fin.export.json")
    doc, src = _fin_doc(snapshot_dir, local_config, exports=tmp_path)
    assert doc == "My fin" and "export record" in src and "not yet compared" in src
    # no record: the engine's default name, said so
    doc, src = _fin_doc(snapshot_dir, local_config, exports=tmp_path / "none")
    assert doc.startswith("Jig - Transfer fin - ") and "default name" in src
    from jig.part import build

    assert doc == make_plan(build(FIN.parent / "parts" / "fin.yaml", {"fin_len": 36.5}), overrides={"fin_len": 36.5},
                            local_config=local_config)["doc_name"]


def test_compare_records_the_saved_name_and_placement_uses_it(tmp_path, snapshot_dir, local_config, capsys):
    from jig.cli import main

    _export_fin(tmp_path, local_config, doc_name="My fin")
    report = {"ok": True, "part": "Transfer fin", "document": "My fin (2)", "features": []}
    (tmp_path / "fin.txt").write_text("JIG_SELF_CHECK " + json.dumps(report), encoding="utf-8")
    main(["fusion-compare", str(FIN.parent / "parts" / "fin.yaml"), str(tmp_path / "fin.txt"), "--set", "fin_len=36.5"])
    out = json.loads(capsys.readouterr().out)
    assert out["document"] == "My fin (2)" and out["planned_document"] == "My fin" and out["record"].endswith("fin.export.json")
    doc, src = _fin_doc(snapshot_dir, local_config, exports=tmp_path)
    assert doc == "My fin (2)" and "not yet compared" not in src
    # an explicit --doc still wins
    doc, src = _fin_doc(snapshot_dir, local_config, exports=tmp_path, documents={"fin": "Given"})
    assert (doc, src) == ("Given", "given (--doc)")


def test_record_of_another_build_is_not_used(tmp_path, snapshot_dir, local_config):
    _export_fin(tmp_path, local_config, doc_name="Longer fin", fin_len=44.5)
    doc, src = _fin_doc(snapshot_dir, local_config, exports=tmp_path)
    assert doc != "Longer fin" and "default name" in src


def test_two_names_for_one_export_are_refused(tmp_path, snapshot_dir, local_config):
    _export_fin(tmp_path, local_config, doc_name="Fin A", stem="fin-a")
    _export_fin(tmp_path, local_config, doc_name="Fin B", stem="fin-b")
    with pytest.raises(JigError) as e:
        _fin_doc(snapshot_dir, local_config, exports=tmp_path)
    assert e.value.code == "two_documents" and "--doc" in e.value.data["fix"]
    assert _fin_doc(snapshot_dir, local_config, exports=tmp_path, documents={"fin": "Fin B"})[0] == "Fin B"


def test_compare_refuses_another_parts_record(tmp_path, local_config):
    from jig.fusion.writer import record_saved_name

    _export_fin(tmp_path, local_config, doc_name="My fin")
    with pytest.raises(JigError) as e:
        record_saved_name(tmp_path / "fin.txt", {"part": "Drive hub", "document": "Hub"})
    assert e.value.code == "record_mismatch"
    assert record_saved_name(tmp_path / "other.txt", {"part": "Transfer fin", "document": "X"}) is None


def test_place_script_reads_records_beside_it(tmp_path, snapshot_dir, local_config):
    _export_fin(tmp_path, local_config, doc_name="My fin")
    r = write_place_script(FIN, snapshot_dir, tmp_path / "place.py", copy_name=COPY, source_up="+y",
                           local_config=local_config, parts=["fin"], audit=False)
    assert r["parts"][0]["document"] == "My fin" and "export record" in r["parts"][0]["document_from"]
