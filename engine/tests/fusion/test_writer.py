"""Fusion script writer, tested without Fusion.

The files in recorded/ are the self-check lines printed by real Fusion runs of the scripts this
writer produced (Fusion 2707.1.23, December 2026). Comparing them with a fresh native build checks
that the native side still matches what Fusion built.
"""

import ast
import json
from pathlib import Path

import pytest

from jig.core import JigError
from jig.fusion import (
    compare,
    compare_metrics,
    make_plan,
    parse_output,
    write_params_script,
    write_script,
)
from jig.fusion.writer import RUNTIME
from jig.part import build

PARTS = Path(__file__).parents[2] / "examples" / "parts"
RECORDED = Path(__file__).parent / "recorded"
EXPORTED = ["motor-bracket", "motor-plate", "pulley-blank", "spacer", "fence-wall", "electronics-cup",
            "loft-fallback", "coverage-block"]


@pytest.fixture
def local_config(tmp_path):
    p = tmp_path / "jig-local.json"
    p.write_text(json.dumps({"fusion": {
        "sandbox_hub": "HUB_SECRET_1", "sandbox_project": "PROJECT_SECRET_2", "sandbox_project_id": "ID_3",
        "sandbox_folders": ["parts", "test-robot", "export-checks"],
        "team_hub_read_only": "TEAM_SECRET_4", "team_project_read_only": "TEAM_SECRET_5"}}), encoding="utf-8")
    return p


def test_runtime_is_valid_python_using_only_fusion_and_stdlib():
    tree = ast.parse(RUNTIME.read_text(encoding="utf-8"))
    mods = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            mods |= {a.name.split(".")[0] for a in node.names}
        elif isinstance(node, ast.ImportFrom):
            mods.add(node.module.split(".")[0])
    assert mods <= {"adsk", "json", "os", "time", "math", "traceback"}, mods


def test_runtime_guards_before_creating_a_document():
    text = RUNTIME.read_text(encoding="utf-8")
    run = text[text.index("    def run(self):"):]
    assert run.index("self.guard()") < run.index("documents.add(")
    guard = text[text.index("    def guard(self"):text.index("    # ----- measuring")]
    assert "new_doc_target(self.app, self.plan)" in guard  # guard_runtime.py; tested in test_target.py


def test_script_compiles_and_holds_no_sandbox_names(tmp_path, local_config):
    out = tmp_path / "bracket.py"
    info = write_script(PARTS / "motor-bracket.yaml", out, local_config=local_config)
    text = out.read_text(encoding="utf-8")
    compile(text, str(out), "exec")
    for secret in ("HUB_SECRET_1", "PROJECT_SECRET_2", "ID_3", "TEAM_SECRET_4", "TEAM_SECRET_5"):
        assert secret not in text
    # Read at run time, by absolute path. The path sits in JSON inside a Python string, so on
    # Windows its backslashes are escaped; compare with backslashes removed from both sides.
    assert str(local_config.resolve()).replace("\\", "") in text.replace("\\", "")
    assert info["features"] == 11 and info["fallback_from"] is None
    assert info["document"].startswith("Jig - Motor bracket - ")


def test_plan_keeps_native_order_names_and_parameter_comments(local_config):
    result = build(PARTS / "motor-bracket.yaml")
    plan = make_plan(result, local_config=local_config)
    assert [f["name"] for f in plan["features"]] == [f.name for f in result.features]
    assert all(p["comment"] for p in plan["params"])
    assert {p["name"] for p in plan["params"]} >= {"plate_w", "corner_r", "tab_h"}
    # sizes go to Fusion as parameter expressions, not numbers
    fillet = plan["features"][-1]
    assert "corner_r" in json.dumps(fillet)


def test_plan_name_changes_with_parameters(local_config):
    a = make_plan(build(PARTS / "spacer.yaml"), local_config=local_config)
    b = make_plan(build(PARTS / "spacer.yaml", {"od": 12}), local_config=local_config, overrides={"od": 12})
    assert a["doc_name"] != b["doc_name"]


@pytest.mark.parametrize("folder", ["test-robot", "anything", "parts/sub"])
def test_plan_refuses_folders_outside_parts_and_export_checks(folder, local_config):
    with pytest.raises(JigError) as e:
        make_plan(build(PARTS / "spacer.yaml"), folder=folder, local_config=local_config)
    assert e.value.code == "bad_folder"


def test_plan_default_folder_and_config_paths(local_config):
    plan = make_plan(build(PARTS / "spacer.yaml"), local_config=local_config)
    assert plan["folder"] == "export-checks" and plan["target_mode"] == "sandbox"
    assert plan["local_config"] == str(local_config.resolve())


def test_unsupported_feature_writes_fallback_step(tmp_path, local_config):
    out = tmp_path / "loft.py"
    info = write_script(PARTS / "loft-fallback.yaml", out, local_config=local_config)
    assert info["fallback_from"] == "Neck"
    assert Path(info["fallback_step"]).is_file()
    assert Path(info["fallback_step"]).read_text(encoding="utf-8")[:13] == "ISO-10303-21;"


def test_params_script_rejects_unknown_parameter(tmp_path, local_config):
    with pytest.raises(JigError) as e:
        write_params_script(PARTS / "motor-bracket.yaml", tmp_path / "p.py", {"nope": "3"}, doc_name="x",
                            local_config=local_config)
    assert e.value.code == "unknown_param"
    ok = write_params_script(PARTS / "motor-bracket.yaml", tmp_path / "p.py", {"corner_r": "3"},
                             doc_name="x", local_config=local_config)
    compile((tmp_path / "p.py").read_text(encoding="utf-8"), "p.py", "exec")
    assert ok["set"] == {"corner_r": "3"}


def test_parse_output_reads_plain_and_escaped_json():
    assert parse_output('noise\nJIG_SELF_CHECK {"ok":true,"n":1}\n') == {"ok": True, "n": 1}
    assert parse_output('"JIG_SELF_CHECK {\\"ok\\":true}\\n"') == {"ok": True}
    with pytest.raises(JigError):
        parse_output("nothing here")


def test_compare_metrics_tolerances():
    native = {"volume_mm3": 1000.0, "bbox_mm": [0, 0, 0, 10, 10, 10], "faces": 6}
    assert compare_metrics(native, {**native, "volume_mm3": 1000.09})["ok"]
    assert not compare_metrics(native, {**native, "volume_mm3": 1000.11})["ok"]
    assert compare_metrics(native, {**native, "bbox_mm": [0, 0, 0, 10, 10, 10.0009]})["ok"]
    assert not compare_metrics(native, {**native, "bbox_mm": [0, 0, 0, 10, 10, 10.002]})["ok"]
    assert not compare_metrics(native, {**native, "faces": 7})["ok"]


def test_compare_names_the_first_diverging_feature():
    result = build(PARTS / "motor-bracket.yaml")
    report = parse_output((RECORDED / "motor-bracket.txt").read_text(encoding="utf-8"))
    rows = report["features"]
    i = [r["name"] for r in rows].index("Slots")
    rows[i] = {**rows[i], "faces": rows[i]["faces"] + 1}
    assert compare(result, report)["first_divergence"] == "Slots"


@pytest.mark.slow
@pytest.mark.parametrize("name", EXPORTED)
def test_native_build_matches_recorded_fusion_run(name):
    report = parse_output((RECORDED / f"{name}.txt").read_text(encoding="utf-8"))
    assert report["ok"] and report["saved"] and report["unhealthy"] == []
    assert all(r["fully_constrained"] for r in report["features"] if r["kind"] == "sketch")
    c = compare(build(PARTS / f"{name}.yaml"), report)
    assert c["ok"], c["first_divergence"]
    assert c["final"]["volume_rel_diff"] < 1e-9


def test_live_parameter_check_matches_native_rebuild():
    live = parse_output((RECORDED / "motor-bracket.live-params.txt").read_text(encoding="utf-8"), tag="JIG_LIVE_PARAMS")
    assert live["unhealthy_after_change"] == []
    native = build(PARTS / "motor-bracket.yaml", {k: float(v) for k, v in live["set"].items()})
    c = compare_metrics(native.features[-1].metrics, live["changed"])
    assert c["ok"] and c["volume_rel_diff"] < 1e-9
    base = build(PARTS / "motor-bracket.yaml").features[-1].metrics
    assert compare_metrics(base, live["restored"])["ok"]
