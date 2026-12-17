"""load_calc sizes measured on the built part from its features (brief.Measure feature_size),
and typed fin sizes found on the part (physics_map.match_typed_sizes)."""

from __future__ import annotations

import json

import pytest

from jig.core import JigError
from jig.part import build
from jig.pipeline import physics_map as pm
from jig.pipeline.brief import validate_data
from pipeline.defects import EXAMPLES

# a hub along X with one fin standing on it: fin root on the hub's top face (y 15),
# fin 10 wide in X, 6 thick in Z, reaching y 46.3 (free length 31.3 above the hub)
ROTOR = """\
jig_part: 0
name: Rotor
material: TPU
params:
  - {name: hub_side, value: 15, unit: mm}
  - {name: reach, value: 46.3, unit: mm}
  - {name: thick, value: 6, unit: mm}
features:
  - sketch: Hub profile
    plane: YZ
    entities:
      - rect: {center: [hub_side / 2, 0], size: [hub_side, hub_side]}
  - extrude: Hub
    sketch: Hub profile
    distance: 40
    direction: symmetric
  - sketch: Fin profile
    plane: XY
    entities:
      - rect: {corner: [-5, 0], size: [10, reach]}
  - extrude: Fin
    sketch: Fin profile
    distance: thick
"""


@pytest.fixture(scope="module")
def rotor(tmp_path_factory):
    path = tmp_path_factory.mktemp("rotor") / "rotor.yaml"
    path.write_text(ROTOR, encoding="utf-8")
    return build(path)


def _req(**req):
    raw = json.loads((EXAMPLES / "transfer-fin" / "brief.json").read_text(encoding="utf-8"))
    raw["requirements"] = [r for r in raw["requirements"] if r["id"] != "R11"]
    base = {"id": "R11", "kind": "load_calc", "part": "fin", "calc": "fin_bending", "safety_factor": 2, "source": "S3"}
    raw["requirements"].append({**base, **req})
    b = validate_data(raw)
    return b, b.requirement("R11"), b.part("fin")


def _run(rotor, **req):
    b, r, part = _req(**req)
    part = part.model_copy(update={"material": "bambu_tpu_95a"})
    return pm.run_load(r, part, b, rotor.shape(), build=rotor)


def test_feature_size_is_the_free_part(rotor):
    assert pm.feature_size(rotor, "Fin", (0, 1, 0)) == pytest.approx(46.3 - 15, abs=1e-3)  # hub face to tip
    assert pm.feature_size(rotor, "Fin", (0, 1, 0), free=False) == pytest.approx(46.3, abs=1e-3)
    assert pm.feature_size(rotor, "Fin", (0, 0, 1)) == pytest.approx(6, abs=1e-3)
    assert pm.feature_size(rotor, "Fin", (1, 0, 0)) == pytest.approx(10, abs=1e-3)
    assert pm.feature_size(rotor, "Hub", (1, 0, 0)) == pytest.approx(40, abs=1e-3)


def test_fin_measured_by_feature_name(rotor):
    m = {"length_mm": {"what": "feature_size", "feature": "Fin", "direction": [0, 1, 0]},
         "thickness_mm": {"what": "feature_size", "feature": "Fin", "direction": [0, 0, 1]},
         "width_mm": {"what": "feature_size", "feature": "Fin", "direction": [1, 0, 0]}}
    out = _run(rotor, inputs={"deflection_mm": 2}, measure=m)
    assert out["status"] in ("pass", "borderline") and "unmeasured_sizes" not in out
    assert out["measured"] == pytest.approx({"length_mm": 31.3, "thickness_mm": 6.0, "width_mm": 10.0}, abs=1e-3)


def test_typed_fin_sizes_found_on_the_part(rotor):
    """The rehearsal's finger rotor: the fin's sizes typed into the brief are each the free size
    of one feature along its own axis, so they are measured, not sent to the reviewer."""
    out = _run(rotor, inputs={"length_mm": 31.3, "thickness_mm": 6, "width_mm": 10, "deflection_mm": 2})
    assert out["status"] in ("pass", "borderline") and "unmeasured_sizes" not in out
    assert {k: (v["feature"], v["along"]) for k, v in out["matched_sizes"].items()} == {
        "length_mm": ("Fin", "y"), "thickness_mm": ("Fin", "z"), "width_mm": ("Fin", "x")}
    assert "typed sizes found on the built part" in out["assumptions"][0]


def test_typed_fin_size_the_part_does_not_have_is_unknown(rotor):
    """A fin length measured to the hub's centre (46.3 - 7.5), not its face: no feature is that long."""
    out = _run(rotor, inputs={"length_mm": 38.8, "thickness_mm": 6, "width_mm": 10, "deflection_mm": 2})
    assert out["status"] == "unknown" and out["calc_status"] in ("pass", "borderline")
    assert set(out["unmeasured_sizes"]) == {"length_mm", "thickness_mm", "width_mm"}
    assert "Fin 31.30 along y" in out["message"] and "feature_size" in out["fix"]


def test_a_same_valued_size_does_not_confirm_a_bore_grip(rotor):
    """The rehearsal's first miss: a bore's grip typed as the hub length. A hub 40 long proves
    nothing about how much of the bore grips the shaft, so it stays unknown."""
    b, r, part = _req(calc="hex_bore_printed", inputs={"across_flats_mm": 8, "engagement_mm": 40, "torque_Nm": 0.1})
    out = pm.run_load(r, part, b, rotor.shape(), build=rotor)
    assert out["status"] == "unknown" and "engagement_mm" in out["unmeasured_sizes"]
    assert "only load_calc.measure can measure it" in out["message"]


def test_feature_size_names_a_missing_feature(rotor):
    out = _run(rotor, inputs={"thickness_mm": 6, "width_mm": 10, "deflection_mm": 2},
               measure={"length_mm": {"what": "feature_size", "feature": "Finger", "direction": [0, 1, 0]}})
    assert out["status"] == "unknown" and "'Finger'" in out["message"] and "Fin" in out["message"]


def test_feature_size_without_a_rebuild_is_unknown(rotor):
    b, r, part = _req(inputs={"thickness_mm": 6, "width_mm": 10, "deflection_mm": 2},
                      measure={"length_mm": {"what": "feature_size", "feature": "Fin", "direction": [0, 1, 0]}})
    out = pm.run_load(r, part, b, rotor.shape(), build=None)
    assert out["status"] == "unknown" and "could not be rebuilt" in out["message"]


def test_feature_size_validation():
    with pytest.raises(JigError) as e:
        _req(inputs={"deflection_mm": 2, "thickness_mm": 6, "width_mm": 10},
             measure={"length_mm": {"what": "feature_size", "feature": "Fin"}})
    assert "direction" in json.dumps(e.value.data)
    with pytest.raises(JigError):
        _req(inputs={"deflection_mm": 2, "thickness_mm": 6, "width_mm": 10},
             measure={"length_mm": {"what": "hole_depth"}})  # point_mm needed


def test_nested_measure_paths_are_checked():
    """section.height_mm measures into the beam's section; an unknown top-level name is refused."""
    _, r, _ = _req(calc="beam", inputs={"support": "cantilever", "load_type": "point", "load_N": 4, "section": {"shape": "rectangle"}},
                   measure={"length_mm": {"what": "feature_size", "feature": "Fin", "direction": [0, 0, 1]},
                            "section.height_mm": {"what": "feature_size", "feature": "Fin", "direction": [0, 1, 0]}})
    assert set(r.measure) == {"length_mm", "section.height_mm"}
    with pytest.raises(JigError) as e:
        _req(calc="beam", inputs={"support": "cantilever", "load_type": "point", "load_N": 4, "section": {"shape": "rectangle"}, "length_mm": 3},
             measure={"sektion.height_mm": {"what": "feature_size", "feature": "Fin", "direction": [0, 1, 0]}})
    assert "sektion" in json.dumps(e.value.data["problems"])
