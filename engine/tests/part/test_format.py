"""Part format v0: loading, validation messages a student can act on, expressions."""

import pytest

from jig.core import JigError
from jig.part import expr as ex
from jig.part import load_part

BASE = """
name: Test plate
params:
  - {name: w, value: 40, unit: mm, comment: Width}
  - {name: h, value: 30, unit: mm}
  - {name: t, value: 5, unit: mm}
  - {name: n, value: 3, unit: ''}
  - {name: a, value: 30, unit: deg}
features:
  - sketch: Profile
    plane: XY
    entities:
      - rect: {center: [0, 0], size: [w, h]}
  - extrude: Plate
    sketch: Profile
    distance: t
"""


def err(text):
    with pytest.raises(JigError) as e:
        load_part(text)
    return e.value


def test_loads_minimal_part():
    p = load_part(BASE)
    assert p.name == "Test plate"
    assert [f.kind for f in p.features] == ["sketch", "extrude"]
    assert p.params[0].comment == "Width"


def test_on_is_not_a_boolean():
    p = load_part(BASE + """
  - sketch: Top holes
    on: Plate.top
    entities:
      - point: [0, 0]
""")
    assert p.features[2].on == "Plate.top"


def test_unknown_field_names_feature_and_field():
    e = err(BASE.replace("distance: t", "distance: t\n    depht: 3"))
    assert e.code == "bad_field"
    assert e.data["feature"] == "Plate" and e.data["field"] == "depht"
    assert "not a field" in e.message


def test_missing_field():
    e = err(BASE.replace("    distance: t\n", ""))
    assert e.data["feature"] == "Plate" and e.data["field"] == "distance"
    assert "missing" in e.message


def test_bad_direction_value():
    e = err(BASE.replace("distance: t", "distance: t\n    direction: up"))
    assert e.data["field"] == "direction" and "normal" in e.message


def test_unknown_parameter():
    e = err(BASE.replace("distance: t", "distance: thick"))
    assert e.code == "unknown_param" and e.data["params"] == ["thick"]


def test_units_checked_like_fusion():
    assert err(BASE.replace("distance: t", "distance: t * w")).code == "bad_units"
    assert err(BASE.replace("distance: t", "distance: t + a")).code == "bad_units"
    load_part(BASE.replace("distance: t", "distance: t * n + 2"))


def test_functions_not_allowed():
    e = err(BASE.replace("distance: t", "distance: sqrt(t)"))
    assert e.data["feature"] == "Plate" and "functions" in e.message


def test_reference_to_later_or_wrong_feature():
    e = err(BASE.replace("sketch: Profile\n    distance", "sketch: Nope\n    distance"))
    assert e.code == "unknown_feature" and e.data["ref"] == "Nope"
    e = err(BASE.replace("sketch: Profile\n    distance", "sketch: Plate\n    distance"))
    assert e.code in ("unknown_feature", "wrong_feature_kind")


def test_feature_must_start_with_kind():
    e = err(BASE.replace("  - extrude: Plate\n", "  - extrudee: Plate\n"))
    assert e.code == "bad_feature" and "extrude" in e.message


def test_duplicate_names_and_reserved_params():
    assert err(BASE.replace("sketch: Profile\n    plane", "sketch: Plate\n    plane")
               .replace("sketch: Profile\n    distance", "sketch: Plate\n    distance")).code == "duplicate_feature"
    assert err(BASE.replace("name: h,", "name: mm,")).code == "bad_param_name"


def test_entity_errors_name_the_entity():
    e = err(BASE.replace("rect: {center: [0, 0], size: [w, h]}", "rect: {center: [0, 0]}"))
    assert e.code == "bad_entity" and e.data["entity"] == 1 and "size" in e.message
    e = err(BASE.replace("rect: {center: [0, 0], size: [w, h]}", "circle: {center: [0, 0]}"))
    assert e.code == "bad_entity" and "d or r" in e.message


def test_expressions_print_for_fusion():
    v = ex.Value(-20.0, ex.parse("-w / 2"))
    assert v.text == "-w / 2" and v.abs_text == "w / 2"
    v2 = ex.Value(10.0, ex.parse("a - b"))
    assert (-v2).text == "b - a"
    assert ex.to_text(ex.parse("(a + b) * 2")) == "(a + b) * 2"
    assert ex.to_text(ex.parse("a - (b - c)")) == "a - (b - c)"
    assert ex.evaluate(ex.parse("2 * (3 + w) / 4"), {"w": 1.0}, {"w": "mm"}, "length") == 2.0


def test_param_expressions_and_overrides():
    from jig.part.check import param_env

    p = load_part(BASE.replace("{name: h, value: 30, unit: mm}", "{name: h, value: w - 10, unit: mm}"))
    env, _ = param_env(p)
    assert env["h"] == 30
    env, _ = param_env(p, {"w": 50})
    assert env["h"] == 40
    with pytest.raises(JigError) as e:
        param_env(p, {"nope": 1})
    assert e.value.code == "unknown_param"


def test_print_orientation_is_read_normalised_and_kept():
    from jig.part import build

    p = load_part(BASE.replace("name: Test plate", "name: Test plate\nprint_orientation: {bed_normal: [0, 0, -2], bed_x: [3, 0, 0], reason: flat face down}"))
    assert p.print_orientation.bed_normal == (0.0, 0.0, -1.0) and p.print_orientation.bed_x == (1.0, 0.0, 0.0)
    r = build(p)
    assert r.print_orientation == {"bed_normal": [0.0, 0.0, -1.0], "bed_x": [1.0, 0.0, 0.0], "reason": "flat face down"}
    assert r.summary()["print_orientation"] == r.print_orientation
    assert build(BASE).summary()["print_orientation"] is None


@pytest.mark.parametrize("po, says", [
    ("{bed_normal: [0, 0, 0]}", "zero vector"),
    ("{bed_normal: [0, 0, -1], bed_x: [0, 0, 1]}", "right angles"),
    ("{bed_normal: [0, -1]}", "print_orientation"),
    ("{bed_normal: [0, 0, -1], up: [0, 0, 1]}", "print_orientation"),
])
def test_bad_print_orientation(po, says):
    e = err(BASE.replace("name: Test plate", f"name: Test plate\nprint_orientation: {po}"))
    assert e.code == "bad_part" and says in e.message


def test_jig_build_reports_print_orientation(tmp_path, capsys):
    import json

    from jig.cli import main

    f = tmp_path / "plate.yaml"
    f.write_text(BASE.replace("name: Test plate", "name: Test plate\nprint_orientation: {bed_normal: [0, 0, -1]}"), encoding="utf-8")
    assert main(["build", str(f)]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["print_orientation"] == {"bed_normal": [0.0, 0.0, -1.0], "bed_x": None, "reason": ""}
