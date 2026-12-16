"""Placing exported parts in a robot copy (spec 6.6), tested without Fusion.

The plan is checked against the Jig test robot (built in Fusion Y-up, so --source-up +y), the
runtime's guard runs against fake Fusion objects, and `compare` and `verify_import` read
synthetic reports made from the expectation.
"""

import ast
import json
import sys
import types
from pathlib import Path
from types import SimpleNamespace as NS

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

    out = tmp_path_factory.getbasetemp() / "robots" / "clean"
    if not (out / "ground-truth.json").is_file():
        make_snapshot(out, faults=set())
    return out / "snapshot"


@pytest.fixture(scope="module")
def local_config(tmp_path_factory):
    p = tmp_path_factory.mktemp("cfg") / "jig-local.json"
    p.write_text(json.dumps({"fusion": {
        "sandbox_hub": "HUB_1", "sandbox_project": "PROJECT_2", "sandbox_project_id": "ID_3",
        "sandbox_folders": ["parts", "test-robot", "export-checks"],
        "team_hub_read_only": "TEAM_4", "team_project_read_only": "TEAM_5"}}))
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
    ({"copy_name": COPY, "copy_mark": " "}, "not_a_copy"),
    ({"copy_name": COPY, "copy_folder": "parts"}, "bad_folder"),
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
    text = out.read_text()
    ast.parse(text)
    assert "Placer(PLAN).run()" in text and "HUB_1" not in text  # names are read in Fusion, never written
    assert json.loads((tmp_path / "place.expect.json").read_text())["copy_name"] == COPY


def test_copy_script(tmp_path, local_config):
    out = tmp_path / "copy.py"
    r = write_copy_script(out, source_name="jig-test-robot", copy_name=COPY, local_config=local_config)
    assert r["ok"] and "copy_robot(PLAN)" in out.read_text()
    ast.parse(out.read_text())
    for kw, code in [({"source_name": "x", "copy_name": "x copy"}, "not_a_copy"),
                     ({"source_name": "a Jig copy", "copy_name": "b Jig copy"}, "not_a_copy"),
                     ({"source_name": "x", "copy_name": COPY, "folder": "export-checks"}, "bad_folder")]:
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
    return {"ok": True, "placements": parts, "motion": motion, "version": 5,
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


# ---------------------------------------------------------------- the runtime's guard, on fake Fusion objects

def _runtime(monkeypatch):
    adsk = types.ModuleType("adsk")
    adsk.core = types.ModuleType("adsk.core")
    adsk.fusion = types.ModuleType("adsk.fusion")
    adsk.fusion.Design = NS(cast=lambda x: x)
    monkeypatch.setitem(sys.modules, "adsk", adsk)
    monkeypatch.setitem(sys.modules, "adsk.core", adsk.core)
    monkeypatch.setitem(sys.modules, "adsk.fusion", adsk.fusion)
    g = {"__name__": "place_runtime"}
    exec(compile(place.RUNTIME.read_text(), str(place.RUNTIME), "exec"), g)  # noqa: S102 - runs the Fusion runtime against fakes
    return g, adsk


class _Coll:
    def __init__(self, items):
        self.items = list(items)
        self.count = len(self.items)

    def item(self, i):
        return self.items[i]

    def itemByName(self, n):
        return next((x for x in self.items if x.name == n), None)


def _fusion(hub="HUB_1", doc_name=COPY, folder="test-robot", modified=False, self_link=False):
    parts = NS(name="parts")
    proj = NS(name="PROJECT_2", id="ID_3", rootFolder=NS(dataFolders=_Coll([parts])))
    df = NS(name=doc_name, id="F1", parentProject=proj, parentFolder=NS(name=folder))
    refs = _Coll([NS(dataFile=NS(id="F1" if self_link else "F2"))])
    design = NS(rootComponent=NS())
    doc = NS(dataFile=df, isModified=modified, documentReferences=refs, products=NS(itemByProductType=lambda t: design))
    return NS(data=NS(activeHub=NS(name=hub, dataProjects=_Coll([proj]))), activeDocument=doc)


@pytest.mark.parametrize("kw, text", [
    ({}, None),
    ({"hub": "TEAM_4"}, "not the sandbox hub"),
    ({"doc_name": "jig-test-robot"}, "not the robot copy"),
    ({"folder": "parts"}, "not the robot copy"),
    ({"modified": True}, "unsaved changes"),
    ({"self_link": True}, "links to itself"),
])
def test_runtime_guard(monkeypatch, local_config, kw, text):
    g, adsk = _runtime(monkeypatch)
    app = _fusion(**kw)
    adsk.core.Application = NS(get=lambda: app)
    plan = {"copy_name": COPY, "copy_mark": "Jig copy", "copy_folder": "test-robot", "mode": "place",
            "local_config": str(local_config)}
    placer = g["Placer"](plan)
    if text is None:
        assert placer.guard().id == "ID_3"
    else:
        with pytest.raises(Exception, match=text):
            placer.guard()


def test_runtime_refuses_a_name_without_the_mark(monkeypatch, local_config):
    g, adsk = _runtime(monkeypatch)
    app = _fusion(doc_name="jig-test-robot")
    adsk.core.Application = NS(get=lambda: app)
    plan = {"copy_name": "jig-test-robot", "copy_mark": "Jig copy", "copy_folder": "test-robot", "mode": "place",
            "local_config": str(local_config)}
    with pytest.raises(Exception, match="not a named robot copy"):
        g["Placer"](plan).guard()


def test_runtime_checks_before_any_write():
    src = place.RUNTIME.read_text()
    run = src[src.index("    def run(self):"):src.index("def copy_robot")]
    assert run.index("self.guard()") < run.index("self.place()") < run.index("self.doc.save(")
    assert run.index("JIG_PLACE_FAILED") < run.index("self.doc.save(")
    cp = src[src.index("def copy_robot"):]
    assert cp.index("sandbox_hub") < cp.index(".copy(folder)")


def test_runtime_helpers(monkeypatch):
    g, _ = _runtime(monkeypatch)
    assert g["strip_path"]("Chassis v3:1+Channel v12:2") == "Chassis:1+Channel:2"
    a = [0.0, -1, 0, 5, 1, 0, 0, -2, 0, 0, 1, 7, 0, 0, 0, 1]
    ident = g["mul"](g["inv_rigid"](a), a)
    assert np.allclose(ident, np.eye(4).reshape(16))
    assert g["mat_diff"](a, a) == (0.0, 0.0)
