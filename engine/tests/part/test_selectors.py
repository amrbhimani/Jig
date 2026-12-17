"""Geometry rules: count mismatches and empty matches are errors that say what was found."""

from pathlib import Path

import pytest

from jig.core import JigError
from jig.part import build, load_part

BRACKET = (Path(__file__).parents[2] / "examples" / "parts" / "motor-bracket.yaml").read_text(encoding="utf-8")


def build_err(text):
    with pytest.raises(JigError) as e:
        build(load_part(text))
    return e.value


def test_count_mismatch_is_an_error():
    e = build_err(BRACKET.replace("    count: 4\n    radius: corner_r", "    count: 6\n    radius: corner_r"))
    assert e.code == "selector_count"
    assert e.data["matched"] == 4 and e.data["expected"] == 6 and e.data["feature"] == "Corner fillets"


def test_no_match_is_an_error():
    e = build_err(BRACKET.replace("edges(parallel=Z, within=Plate.sides)", "edges(circle, r=9)"))
    assert e.code == "selector_no_match" and e.data["matched"] == 0


def test_of_vs_within():
    # 'of' also takes the tab edges that touch the merged end faces; 'within' only the plate corners
    e = build_err(BRACKET.replace("within=Plate.sides", "of=Plate.sides"))
    assert e.code == "selector_count" and e.data["matched"] > 4


def test_rule_with_expression_and_extremes():
    text = BRACKET.replace("edges(parallel=Z, within=Plate.sides)\n    count: 4",
                           "edges(circle, d=hole_d, max=Z)\n    count: 15").replace("radius: corner_r", "radius: 0.5")
    r = build(load_part(text))
    assert r.features[-1].fusion["edges"][0]["type"] == "circle"
    assert len(r.features[-1].fusion["edges"]) == 15


def test_unknown_group_lists_choices():
    e = build_err(BRACKET.replace("within=Plate.sides", "within=Plate.sidez"))
    assert e.code == "bad_selector" and "sides" in e.message


def test_sketch_must_close():
    e = build_err(BRACKET.replace("      - rect: {center: [0, 0], size: [plate_w, plate_h]}",
                                  "      - line: {from: [0, 0], to: [10, 0]}"))
    assert e.code == "sketch_not_closed"


def test_outlines_may_not_cross():
    e = build_err(BRACKET.replace("      - rect: {center: [0, 0], size: [plate_w, plate_h]}",
                                  "      - rect: {center: [0, 0], size: [plate_w, plate_h]}\n"
                                  "      - circle: {center: [plate_w / 2, 0], d: 10}"))
    assert e.code == "outlines_touch"


STRIP = """\
jig_part: 0
name: Hole strip
material: PETG
params:
  - {name: n, value: 3, unit: "", comment: Holes along X}
features:
  - sketch: Strip profile
    plane: XY
    entities:
      - rect: {center: [0, 0], size: [60, 12]}
  - extrude: Strip
    sketch: Strip profile
    distance: 4
  - sketch: Hole point
    on: Strip.top
    entities:
      - point: [-24, 0]
  - hole: Hole
    sketch: Hole point
    d: 4.4
    through_all: true
  - pattern: Holes
    features: [Hole]
    direction: X
    count: n
    spacing: 8
  - chamfer: Hole chamfers
    edges: edges(circle)
    count: 6
    distance: 0.4
"""


def test_a_later_build_whose_rule_matches_a_different_number_is_an_error():
    """Spec 6.7: every rule carries its count (fillet, chamfer, shell: `count:`; a sketch's `on:`:
    exactly one face), so a later build of the same part whose rule matches a different number
    than the last one stops with the rule and both numbers, unless `count:` was changed too."""
    from jig.part import Cache

    cache = Cache()
    assert build(load_part(STRIP), cache=cache).features[-1].name == "Hole chamfers"
    with pytest.raises(JigError) as e:
        build(load_part(STRIP), {"n": 4}, cache=cache)  # one more hole: 8 circle edges, not 6
    d = e.value.data
    assert e.value.code == "selector_count" and d["rule"] == "edges(circle)" and (d["matched"], d["expected"]) == (8, 6)
    assert "matches 8" in str(e.value) and "count: 6" in str(e.value)
    assert build(load_part(STRIP.replace("count: 6", "count: 8")), {"n": 4}, cache=cache).features[-1].name == "Hole chamfers"
