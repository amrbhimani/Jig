"""Fixes found importing a real team robot (no data from it here): a component's STEP holding its
children's solids too, STEP translation splitting faces, and the Fusion-side runtime's choices."""

from __future__ import annotations

import numpy as np
import pytest
from build123d import Box, Location

from jig.fusion.importer import import_plan, script_text
from jig.snapshot import geometry as geo
from jig.snapshot.models import Body, Component, SourceCheck
from jig.snapshot.verify import _compare


def test_own_solids_drops_the_childrens():
    own = Box(10, 10, 10).wrapped
    child = Box(4, 4, 40).moved(Location((30, 0, 0))).wrapped
    shape = geo.make_compound([child, own])
    body = Body(name="b", volume_mm3=1000.0, com_mm=(0.0, 0.0, 0.0))
    picked = geo.own_solids(shape, [body])
    assert picked is not None
    m = geo.measure(picked, [1.0])
    assert m["body_count"] == 1 and m["volume_mm3"] == pytest.approx(1000)
    # no clear match: left alone (None), and the caller keeps the whole file
    assert geo.own_solids(shape, [Body(name="b", volume_mm3=123.0, com_mm=(0.0, 0.0, 0.0))]) is None
    assert geo.own_solids(shape, [Body(name="b", volume_mm3=1000.0)]) is None


def _comp(faces):
    return Component(id="p", name="p", bodies=[Body(name="b")], source=SourceCheck(
        volume_mm3=1000.0, bbox_min_mm=(0, 0, 0), bbox_max_mm=(10, 10, 10), face_count=faces, com_mm=(5, 5, 5), area_mm2=600.0))


def _m(faces, vol=1000.0):
    return {"body_count": 1, "volume_mm3": vol, "bbox_min_mm": (0, 0, 0), "bbox_max_mm": (10, 10, 10),
            "face_count": faces, "com_mm": (5, 5, 5)}


def test_more_faces_is_not_a_mismatch_fewer_is():
    assert _compare(_comp(6), _m(8), 1e-4, 0.01, 0.01) == []
    assert [x["what"] for x in _compare(_comp(6), _m(5), 1e-4, 0.01, 0.01)] == ["face_count"]
    assert [x["what"] for x in _compare(_comp(6), _m(8, vol=1010.0), 1e-4, 0.01, 0.01)] == ["volume_mm3"]


def test_runtime_reads_accurate_numbers_and_falls_back_on_empty_step():
    text = script_text(import_plan("/x", "Robot"))
    assert "getPhysicalProperties(adsk.fusion.CalculationAccuracy.VeryHighCalculationAccuracy)" in text
    assert "def step_has_solid(path)" in text and "if step_has_solid(tmp):" in text


def test_step_has_solid(tmp_path):
    import ast

    from jig.fusion.importer import RUNTIME

    tree = ast.parse(RUNTIME.read_text(encoding="utf-8"))
    fn = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "step_has_solid")
    ns: dict = {}
    eval(compile(ast.Module(body=[fn], type_ignores=[]), "rt", "exec"), ns)
    full = tmp_path / "full.step"
    geo.write_step(Box(1, 1, 1).wrapped, full)
    empty = tmp_path / "empty.step"
    empty.write_text("ISO-10303-21;\nHEADER;\nENDSEC;\nDATA;\nENDSEC;\nEND-ISO-10303-21;\n", encoding="utf-8")
    assert ns["step_has_solid"](str(full)) and not ns["step_has_solid"](str(empty))
    assert np.isfinite(geo.measure(geo.read_step(full), [1.0])["volume_mm3"])
