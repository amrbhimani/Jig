"""Fixes for what the agent rehearsal found in the pipeline: material families, keep-out
distances, the borderline wording, token accounting, and load_calc sizes measured on the
built part (a counterbore that shortens a hex bore must not pass unseen)."""

from __future__ import annotations

import json
import shutil
from types import SimpleNamespace

import build123d as bd
import pytest

from jig.core import JigError
from jig.pipeline import partcheck as pc
from jig.pipeline import physics_map as pm
from jig.pipeline.brief import validate_data
from pipeline.defects import EXAMPLES


def _raw(example="transfer-fin"):
    return json.loads((EXAMPLES / example / "brief.json").read_text(encoding="utf-8"))


def _hub(length=72.0, af=8.0, counterbore_to=None):
    hub = bd.Cylinder(12, length, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN))
    hub -= bd.extrude(bd.RegularPolygon(af / 2 / 0.8660254, 6), amount=length)
    if counterbore_to is not None:
        hub -= bd.Pos(0, 0, counterbore_to) * bd.Cylinder(6.0, length, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN))
    return hub


@pytest.mark.parametrize("want, got, ok", [
    ("PETG", "PETG", True), ("PETG", "bambu_petg_basic", True), ("PETG", "Polymaker PolyLite PETG", True),
    ("petg", "Bambu PETG HF", True), ("PETG", "PLA", False), ("PETG", "PETG-CF", False), ("TPU", "TPU 95A", True),
    ("bambu_petg_basic", "Bambu PETG Basic", True), ("bambu_petg_basic", "PETG", False), ("bambu_petg_basic", "bambu_petg_hf", False),
])
def test_material_requirement_compares_families(want, got, ok):
    r = SimpleNamespace(id="R1", kind="material", material=want)
    part = SimpleNamespace(id="p", name="Part")
    ctx = SimpleNamespace(build_result=SimpleNamespace(part=SimpleNamespace(material=got)))
    res = pc.check_material(r, part, None, ctx)
    assert (res["status"] == "pass") is ok, res
    if not ok:
        assert want in res["message"] and got in res["message"]


def test_keep_out_reports_its_distance_and_minimum():
    box = bd.Box(10, 10, 10, align=(bd.Align.MIN, bd.Align.MIN, bd.Align.MIN))
    part = SimpleNamespace(id="p", name="Part")

    def req(min_mm):
        return SimpleNamespace(id="R1", kind="keep_out", box=SimpleNamespace(min_mm=(12.5, 0, 0), max_mm=(20, 10, 10)), min_mm=min_mm)

    res = pc.check_keep_out_part(req(0.0), part, box, None)
    assert res["status"] == "pass" and res["measured"]["distance_mm"] == pytest.approx(2.5)
    res = pc.check_keep_out_part(req(3.0), part, box, None)
    assert res["status"] == "fail" and "2.50 mm" in res["message"] and "3 mm" in res["message"]


def test_brief_validate_knows_keep_out(tmp_path, capsys):
    from jig.cli import main

    raw = _raw()
    raw["requirements"].append({"id": "R99", "kind": "keep_out", "part": "fin", "frame": "part", "min_mm": 1,
                                "box": {"min_mm": [50, 50, 50], "max_mm": [60, 60, 60]}, "source": "S1"})
    p = tmp_path / "brief.json"
    p.write_text(json.dumps(raw), encoding="utf-8")
    assert main(["brief", "validate", str(p)]) == 0
    assert json.loads(capsys.readouterr().out)["unknown_kinds"] == []


def test_borderline_says_why():
    m = {"safety_factor": 69.0, "required_safety_factor": 1.5}
    words = pm._against("borderline", m, {"warnings": ["Sustained load: PETG creeps"]})
    assert "within" not in words and "above the required 1.5" in words and "creeps" in words
    assert "within 20% above" in pm._against("borderline", {"safety_factor": 1.6, "required_safety_factor": 1.5}, {})
    assert "below" in pm._against("fail", {"safety_factor": 1.2, "required_safety_factor": 1.5}, {})


def test_tokens_used_is_checked(tmp_path):
    from jig.pipeline.brief import freeze
    from jig.pipeline.runner import run

    root = tmp_path / "case"
    shutil.copytree(EXAMPLES / "transfer-fin", root)
    freeze(root / "brief.json", approved_by="user", approved_on="2026-12-15")
    for bad in ({"tokens_used": -5}, {"token_budget": 0}):
        with pytest.raises(JigError) as e:
            run(root / "brief.json", root / "parts", run_dir=root / "run", stages=("part",), **bad)
        assert e.value.code == "bad_tokens" and e.value.data["fix"]
    s1 = run(root / "brief.json", root / "parts", run_dir=root / "run", stages=("part",), tokens_used=100)
    s2 = run(root / "brief.json", root / "parts", run_dir=root / "run", stages=("part",), tokens_used=50)
    assert (s1["tokens_used"], s2["tokens_used"], s2["tokens_added"]) == (100, 150, 50)


def _calc_brief(**req):
    raw = _raw()
    raw["requirements"] = [r for r in raw["requirements"] if r["id"] != "R8"]
    raw["requirements"].append({"id": "R8", "kind": "load_calc", "part": "drive-hub", "calc": "hex_bore_printed",
                                "safety_factor": 2, "source": "S1", **req})
    return validate_data(raw)


def test_load_calc_with_typed_sizes_is_not_a_pass():
    """The rehearsal's miss: a counterbore cut a hex bore's grip from 72 to 22 mm while the
    brief's load_calc still said 72, and it passed. Typed sizes now make it unknown."""
    b = _calc_brief(inputs={"across_flats_mm": 8, "engagement_mm": 72, "torque_Nm": 1.0})
    out = pm.run_load(b.requirement("R8"), b.part("drive-hub"), b, _hub(counterbore_to=22))
    assert out["status"] == "unknown" and out["calc_status"] == "pass"
    assert out["unmeasured_sizes"] == {"across_flats_mm": 8, "engagement_mm": 72} and "measure" in out["fix"]


def test_load_calc_measures_engagement_on_the_part():
    m = {"engagement_mm": {"what": "hex_engagement", "point_mm": [0, 0, 5], "axis": [0, 0, 1], "across_flats_mm": 8}}
    b = _calc_brief(inputs={"torque_Nm": 1.0, "across_flats_mm": 8}, measure=m)
    full = pm.run_load(b.requirement("R8"), b.part("drive-hub"), b, _hub())
    cut = pm.run_load(b.requirement("R8"), b.part("drive-hub"), b, _hub(counterbore_to=22))
    assert full["measured"]["engagement_mm"] == pytest.approx(72, abs=0.05)
    assert cut["measured"]["engagement_mm"] == pytest.approx(22, abs=0.05)
    assert cut["margin"]["safety_factor"] < full["margin"]["safety_factor"]
    assert full["status"] == "pass" and "unmeasured_sizes" not in full  # across_flats_mm is confirmed by the measurement


def test_load_calc_measure_validation():
    with pytest.raises(JigError) as e:
        _calc_brief(inputs={"torque_Nm": 1.0, "engagement_mm": 5, "across_flats_mm": 8},
                    measure={"engagement_mm": {"what": "hex_engagement", "point_mm": [0, 0, 5], "axis": [0, 0, 1], "across_flats_mm": 8}})
    assert "both typed" in json.dumps(e.value.data["problems"])
    with pytest.raises(JigError):
        _calc_brief(inputs={"torque_Nm": 1.0, "across_flats_mm": 8}, measure={"engagement_mm": {"what": "hex_engagement", "point_mm": [0, 0, 5]}})
