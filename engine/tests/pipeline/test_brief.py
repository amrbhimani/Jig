"""Brief schema, planner-actionable validation errors, freeze/approval, versions, diff."""

from __future__ import annotations

import copy
import json
import shutil

import pytest

from jig.core import JigError
from jig.pipeline import brief as B
from jig.pipeline.impact import diff_briefs, plan_checks
from pipeline.defects import EXAMPLES


def raw(name="rail-sensor-mount"):
    return json.loads((EXAMPLES / name / "brief.json").read_text(encoding="utf-8"))


def problems(data) -> list[dict]:
    with pytest.raises(JigError) as e:
        B.validate_data(data)
    assert e.value.code == "brief_invalid"
    return e.value.data["problems"]


@pytest.mark.parametrize("name,count", [("rail-sensor-mount", 18), ("transfer-fin", 11)])
def test_examples_validate(name, count):
    b = B.load(EXAMPLES / name / "brief.json")
    assert len(b.requirements) == count
    # every requirement and placement names a source that exists
    ids = {s.id for s in b.sources}
    assert all(r.source in ids for r in b.requirements)


def test_every_kind_has_a_stage():
    b = B.load(EXAMPLES / "rail-sensor-mount" / "brief.json")
    stages = {B.stage_of(r) for r in b.requirements}
    assert stages == {"part", "fit", "physics"}


def test_missing_source_is_refused_with_where_and_fix():
    d = raw()
    del d["requirements"][1]["source"]
    (p,) = problems(d)
    assert p["where"].startswith("requirements[1] (R2, volume_range)")
    assert "source" in p["where"] or "source" in p["problem"]


def test_unknown_source_part_and_motion_are_named():
    d = raw()
    d["requirements"][0]["source"] = "S99"
    d["requirements"][0]["part"] = "no-such-part"
    d["requirements"][10]["motions"] = ["Elevator"]
    probs = problems(d)
    text = json.dumps(probs)
    assert "'S99' is not in sources" in text
    assert "'no-such-part' is not in parts" in text
    assert "'Elevator' is not in motions" in text
    assert all(p.get("fix") for p in probs)


def test_wrong_type_reports_readable_path():
    d = raw()
    d["requirements"][2]["holes"][0]["diameter_mm"] = "big"
    (p,) = problems(d)
    assert p["where"] == "requirements[2] (R3, holes).holes[0] (tab M3 lower y).diameter_mm"


def test_duplicate_ids_and_interface_diameters():
    d = raw()
    d["requirements"][1]["id"] = "R1"
    del d["interfaces"][0]["points"][0]["hole_diameter_mm"]["sensor-plate"]
    text = json.dumps(problems(d))
    assert "'R1' is used twice" in text
    assert "no hole diameter for ['sensor-plate']" in text


def test_load_without_material_data_or_inputs_is_refused():
    d = raw("transfer-fin")
    d["requirements"].append({"id": "R11", "kind": "load_calc", "part": "fin", "calc": "beam", "source": "S1",
                              "inputs": {"support": "cantilever"}, "safety_factor": 2})
    text = json.dumps(problems(d))
    assert "load_N" in text  # the brief gives no load, so the pipeline never invents one


def test_mass_needs_density():
    d = raw()
    for p in d["parts"]:
        p.pop("density_g_cm3", None)
    # with no density in the brief, the material sheet's density is used (Bambu PETG Basic, 1.25)
    b = B.Brief.model_validate(d)
    assert b.part("sensor-bracket").density()[0] == 1.25
    assert "Bambu PETG Basic" in b.part("sensor-bracket").density()[1]
    # a sheet that gives only a range has no single density, so the brief must give one
    for p in d["parts"]:
        p["material"] = "overture_tpu"
    text = json.dumps(problems(d))
    assert "density_g_cm3" in text and "range" in text


def test_not_json(tmp_path):
    p = tmp_path / "brief.json"
    p.write_text("{nope", encoding="utf-8")
    with pytest.raises(JigError) as e:
        B.load(p)
    assert e.value.code == "brief_invalid"


def _copy(tmp_path, name="transfer-fin"):
    shutil.copytree(EXAMPLES / name, tmp_path / name)
    return tmp_path / name / "brief.json"


def test_freeze_hash_versions_and_refusal(tmp_path):
    bp = _copy(tmp_path)
    with pytest.raises(JigError) as e:
        B.require_frozen(bp)
    assert e.value.code == "brief_not_approved"
    r1 = B.freeze(bp, approved_by="user", approved_on="2026-12-15")
    assert r1["version"] == 1 and r1["changed"]
    assert B.freeze(bp, approved_by="user", approved_on="2026-12-16")["changed"] is False
    # whitespace and key order do not change the hash
    data = json.loads(bp.read_text(encoding="utf-8"))
    bp.write_text(json.dumps(data, indent=4, sort_keys=True), encoding="utf-8")
    B.require_frozen(bp)
    # a content change without approval is refused, with what changed
    data["requirements"][0]["size_mm"] = [6, 3, 40]
    bp.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(JigError) as e:
        B.require_frozen(bp)
    assert e.value.code == "brief_changed_without_approval"
    assert e.value.data["changes"]["requirements"]["changed"] == ["R1"]
    r2 = B.freeze(bp, approved_by="user", approved_on="2026-12-17", note="fin longer")
    assert r2["version"] == 2
    lock = B.read_lock(bp)
    assert [v["version"] for v in lock["versions"]] == [1, 2]
    assert (bp.parent / "versions" / "brief-v1.json").is_file()
    assert (bp.parent / "versions" / "brief-v2.json").is_file()
    _, _, last = B.require_frozen(bp)
    assert last["note"] == "fin longer"


def test_diff_reaches_only_affected_checks():
    old = raw("transfer-fin")
    new = copy.deepcopy(old)
    next(p for p in new["parts"] if p["id"] == "fin")["params"]["fin_len"] = 44.5
    d = diff_briefs(old, new)
    assert d["changes"]["parts"] == {"fin": ["params"]}
    assert d["rebuild_parts"] == ["fin"]
    fin_checks = {c.id for c in plan_checks(B.validate_data(new)) if "fin" in c.geometry_of}
    assert set(d["rerun"]) == fin_checks
    assert {"R6", "R7", "R8", "R9", "style:drive-hub"} <= set(d["reuse"])


def test_diff_requirement_only_change():
    old = raw("transfer-fin")
    new = copy.deepcopy(old)
    next(r for r in new["requirements"] if r["id"] == "R8")["torque_Nm"] = 2.5
    d = diff_briefs(old, new)
    assert d["rerun"] == ["R8"] and d["stages"] == ["physics"] and d["rebuild_parts"] == []


def test_diff_material_change_reaches_material_mass_style_and_physics():
    old = raw("transfer-fin")
    new = copy.deepcopy(old)
    next(p for p in new["parts"] if p["id"] == "drive-hub")["material"] = "bambu_pla_basic"
    d = diff_briefs(old, new)
    assert "R8" in d["rerun"] and "R6" not in d["rerun"]  # bbox does not depend on material


@pytest.mark.parametrize("want, ok", [("bambu_petg_basic", True), ("Bambu PETG Basic", True), ("PETG", False),
                                      ("bambu_petg_hf", False), ("ABS", False)])
def test_material_requirement_names_the_parts_engine_material(want, ok):
    """The rail-sensor-mount example said PETG where the part (and so its file) names
    bambu_petg_basic: a family there would pass a part file in any PETG."""
    d = raw("rail-sensor-mount")
    next(r for r in d["requirements"] if r["kind"] == "material")["material"] = want
    if ok:
        B.validate_data(d)
        return
    found = [p for p in problems(d) if "(R5, material)" in p["where"]]
    assert found
    if want == "PETG":
        assert "family" in found[0]["problem"] and "'bambu_petg_basic'" in found[0]["fix"]


def test_material_requirement_may_name_a_family_for_a_part_named_by_family():
    d = raw("rail-sensor-mount")
    part = next(p for p in d["parts"] if p["id"] == "sensor-plate")  # no load on it: any material name will do
    part["material"] = "PETG"
    part["density_g_cm3"] = 1.27
    d["requirements"].append({"id": "R30", "kind": "material", "part": "sensor-plate", "material": "PETG", "source": "S1"})
    B.validate_data(d)
