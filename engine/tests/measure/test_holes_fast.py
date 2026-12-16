"""measure.holes reads holes from the surfaces: the same answers as the meshing version it replaced
(kept in holes_reference.py as the oracle), much faster; pipeline.style uses the same code."""

from __future__ import annotations

import time
from pathlib import Path

import pytest

from jig import measure
from measure import holes_reference as ref

ROOT = Path(__file__).parents[2] / "examples"
PART_FILES = sorted(ROOT.glob("parts/*.yaml")) + sorted(ROOT.glob("briefs/*/parts/*.yaml"))


def _same(a: dict, b: dict, tol: float = 1e-6) -> None:
    assert a["count"] == b["count"]
    for x, y in zip(a["holes"], b["holes"]):
        assert x["id"] == y["id"] and x["through"] == y["through"]
        for k in ("position_mm", "center_mm", "axis"):
            assert x[k] == pytest.approx(y[k], abs=tol), (x["id"], k)
        for k in ("diameter_mm", "depth_mm"):
            assert x[k] == pytest.approx(y[k], abs=tol), (x["id"], k)
        for e1, e2 in zip(x["ends_mm"], y["ends_mm"]):
            assert e1 == pytest.approx(e2, abs=tol)
        assert set(x) == set(y)
        if "counterbore" in x:
            for k, v in x["counterbore"].items():
                assert y["counterbore"][k] == pytest.approx(v, abs=tol)
        if "countersink" in x:
            for k, v in x["countersink"].items():
                assert y["countersink"][k] == pytest.approx(v, abs=tol)


@pytest.mark.parametrize("path", PART_FILES, ids=[p.stem for p in PART_FILES])
def test_same_answers_as_the_meshing_version(path):
    shape = measure.load_shape(path)
    _same(ref.holes(shape), measure.holes(shape))


@pytest.fixture(scope="module")
def drilled_plate():
    """A 210 x 120 mm plate with 350 holes: plain, counterbored and countersunk."""
    from build123d import (
        Box,
        BuildPart,
        CounterBoreHole,
        CounterSinkHole,
        GridLocations,
        Hole,
        Locations,
    )

    with BuildPart() as bp:
        Box(210, 120, 6)
        with Locations((0, 0, 3)), GridLocations(8, 8, 25, 14):
            Hole(1.6)
        with Locations((0, 0, 3)), GridLocations(200, 110, 2, 2):
            CounterBoreHole(1.7, 3.2, 3)
    shape = bp.part
    with BuildPart() as bp2:
        Box(30, 20, 6)
        with Locations((0, 0, 3)):
            CounterSinkHole(1.7, 3.5)
    return shape, bp2.part


@pytest.mark.slow  # the meshing oracle takes ~10 s on 350 holes
def test_many_holes_same_answers_and_fast(drilled_plate):
    plate, sunk = drilled_plate
    _same(ref.holes(sunk), measure.holes(sunk))
    t = time.perf_counter()
    new = measure.holes(plate)
    t_new = time.perf_counter() - t
    assert new["count"] == 354 and sum("counterbore" in h for h in new["holes"]) == 4
    t = time.perf_counter()
    old = ref.holes(plate)
    t_old = time.perf_counter() - t
    _same(old, new)
    assert t_new < 2.0 and t_new < t_old / 5, (t_new, t_old)
    # without the entry and through tests it is a read of the surfaces only
    t = time.perf_counter()
    quick = measure.holes(plate, ends=False)
    assert time.perf_counter() - t < 0.5
    assert [h["diameter_mm"] for h in quick["holes"]] == pytest.approx([h["diameter_mm"] for h in new["holes"]])


def test_style_uses_the_same_holes(drilled_plate):
    from jig.pipeline import style

    plate, _ = drilled_plate
    rows = style.round_holes(plate)
    full = measure.holes(plate, ends=False)["holes"]
    assert [(r["center_mm"], r["diameter_mm"]) for r in rows] == [(h["center_mm"], h["diameter_mm"]) for h in full]
