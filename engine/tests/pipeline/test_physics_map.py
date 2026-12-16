"""Stage 3 mapping: measured geometry into jig.physics; loads only as the brief gives them."""

from __future__ import annotations

import json

import build123d as bd
import pytest

from jig.pipeline import physics_map as pm
from jig.pipeline.brief import validate_data
from pipeline.defects import EXAMPLES


def _hub(length=15.0, af=8.0, relief_to=None):
    hub = bd.Cylinder(12, length, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN))
    hub -= bd.extrude(bd.RegularPolygon(af / 2 / 0.8660254, 6), amount=length)
    if relief_to is not None:
        hub -= bd.Pos(0, 0, relief_to) * bd.Cylinder(5.0, length, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN))
    return hub


def test_hex_engagement_is_measured():
    assert abs(pm.hex_engagement(_hub(), (0, 0, 7.5), (0, 0, 1), 8.0)["engagement_mm"] - 15.0) < 0.01
    assert abs(pm.hex_engagement(_hub(relief_to=4.0), (0, 0, 7.5), (0, 0, 1), 8.0)["engagement_mm"] - 4.0) < 0.01


def test_root_section_of_a_rectangular_fin():
    fin = bd.Box(6, 3, 36, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN))
    sec = pm.root_section(fin, (0, 0, 0.5), (0, 0, 1), (0, 1, 0))
    assert abs(sec["area_mm2"] - 18.0) < 1e-6
    assert abs(sec["I_mm4"] - 6 * 3**3 / 12) < 1e-6  # bending about x, load along y
    assert abs(sec["c_mm"] - 1.5) < 1e-6


def _brief(**edit):
    raw = json.loads((EXAMPLES / "transfer-fin" / "brief.json").read_text(encoding="utf-8"))
    r8 = next(r for r in raw["requirements"] if r["id"] == "R8")
    r8.update(edit)
    return validate_data(raw)


@pytest.mark.parametrize("relief,status", [(None, "pass"), (4.0, "fail")])
def test_hex_bore_margin_and_direction(relief, status):
    b = _brief()
    r = b.requirement("R8")
    out = pm.run_load(r, b.part("drive-hub"), b, _hub(relief_to=relief))
    assert out["status"] == status
    assert out["calc"] == "hex_bore_printed"
    # bed normal -z, hex axis z: the flats bear on layers stacked along the axis -> "along"
    assert out["result"]["inputs"]["direction"] == "along"
    assert out["result"]["inputs"]["torque_Nm"] == 2.0  # exactly the brief's load
    assert any("engagement" in a or "measured" in a for a in out["assumptions"])
    if status == "fail":
        assert out["to_reviewer"] and "1.09" in out["message"]


def test_borderline_goes_to_reviewer():
    # SF within 20% above the required one is borderline
    b = _brief(torque_Nm=3.7)
    out = pm.run_load(b.requirement("R8"), b.part("drive-hub"), b, _hub())
    assert out["status"] == "borderline" and out["to_reviewer"]


def test_loads_are_never_filled_in():
    raw = json.loads((EXAMPLES / "transfer-fin" / "brief.json").read_text(encoding="utf-8"))
    raw["requirements"].append({"id": "R11", "kind": "load_calc", "part": "fin", "calc": "beam", "source": "S1",
                                "inputs": {"support": "cantilever", "load_type": "point_end", "length_mm": 36}, "safety_factor": 2})
    from jig.core import JigError

    with pytest.raises(JigError) as e:
        validate_data(raw)
    assert "load_N" in json.dumps(e.value.data["problems"])
