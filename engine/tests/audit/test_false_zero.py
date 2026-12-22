"""The kernel's boolean can say that two solids share nothing when they do: after earlier booleans have
damaged a shape that is used again, where faces nearly coincide, and when bodies of one part overlap. No
check may take that for "no overlap" (jig.audit.shared)."""

from __future__ import annotations

import math
import random

import pytest


def _box(x, y, z, at=(0, 0, 0)):
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
    from OCP.gp import gp_Pnt

    return BRepPrimAPI_MakeBox(gp_Pnt(*map(float, at)), float(x), float(y), float(z)).Shape()


def _cyl(r, h, at=(0, 0, 0)):
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder
    from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt

    return BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(*map(float, at)), gp_Dir(0, 0, 1)), float(r), float(h)).Shape()


def _cut(a, b):
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut

    return BRepAlgoAPI_Cut(a, b).Shape()


def _tube(outer, inner, h, at=(0, 0, 0)):
    return _cut(_cyl(outer, h, at), _cyl(inner, h + 2, (at[0], at[1], at[2] - 1)))


def _bodies(*shapes):
    from OCP.BRep import BRep_Builder
    from OCP.TopoDS import TopoDS_Compound

    c, b = TopoDS_Compound(), BRep_Builder()
    b.MakeCompound(c)
    for s in shapes:
        b.Add(c, s)
    return c


def _plate():
    p = _box(120, 48, 3)
    for k in range(6):
        p = _cut(p, _cyl(4, 5, (12 + 18 * k, 24, -1)))
    return p


def _copy(s):
    from OCP.BRepBuilderAPI import BRepBuilderAPI_Copy

    return BRepBuilderAPI_Copy(s, True, False).Shape()


def _tolerance(s):
    from OCP.ShapeAnalysis import ShapeAnalysis_ShapeTolerance

    return ShapeAnalysis_ShapeTolerance().Tolerance(s, 1)


def _placed(seed, n):
    """n boxes on the plate's faces and hole edges, with the noise real placements have (up to 1e-5 mm)."""
    rnd = random.Random(seed)
    e = lambda: rnd.uniform(-1e-5, 1e-5)
    return [_box(18, 24, 3, (rnd.choice([0, 18, 36, 54, 72]) + e(), rnd.choice([0, 12, 24]) + e(), e())) for _ in range(n)]


def test_a_shape_used_150_times_is_unchanged_and_so_are_its_volumes():
    from jig.audit import geom, shared

    plate, boxes = _plate(), _placed(3, 150)
    before = _tolerance(plate)
    fresh = [shared.between(_copy(plate), _copy(b)).volume_mm3 for b in boxes]
    assert min(fresh) > 100
    order = list(range(len(boxes)))
    random.Random(1).shuffle(order)
    for k in order:
        assert shared.between(plate, boxes[k]).volume_mm3 == pytest.approx(fresh[k], rel=1e-3), k
        geom.common(plate, boxes[k])
    assert _tolerance(plate) == before


def test_solids_the_kernel_gets_wrong_are_never_plain_contacts():
    from jig.audit import geom, shared

    plate, body = _plate(), _box(10, 40, 6, (8, 2, -2))
    one = shared.between(plate, body)
    two = shared.between(plate, _bodies(body, geom.translated(body, (0, 0, 0.5))))  # its two bodies overlap
    assert one.overlapping and two.overlapping and two.volume_mm3 == pytest.approx(one.volume_mm3, rel=1e-6)
    twice = shared.between(plate, _bodies(body, _copy(body)))  # the same body twice counts once
    assert twice.volume_mm3 == pytest.approx(one.volume_mm3, rel=1e-6)
    sliver = shared.between(_tube(12.7, 6.35, 70, (0, 0.003, -5)), _tube(25.4, 12.7, 60))  # 0.003 mm deep
    assert sliver.overlapping or (sliver.status == "touch" and sliver.below_mm == shared.TOUCH_BOUND_MM)


def test_near_coincident_plates_overlap():
    """Two copies of a plate, one sunk into the other and off by almost nothing: faces, holes and edges
    all nearly coincide, the case in which the boolean most often finds nothing."""
    from jig.audit import geom, shared

    rnd, plate = random.Random(7), _plate()
    area = 120 * 48 - 6 * math.pi * 16
    e = lambda: rnd.choice([0, 1e-7, 1e-6, 1e-5, 1e-4, 1e-3]) * rnd.choice([-1, 1])
    for _ in range(40):
        sunk = rnd.choice([0.5, 1, 2])
        o = shared.between(plate, geom.translated(plate, (e(), e(), 3 - sunk + e())))
        assert o.overlapping and o.volume_mm3 == pytest.approx(area * sunk, rel=0.01)


def test_true_contacts_stay_contacts():
    from jig.audit import geom, shared

    plate = _plate()
    for a, b in [(plate, geom.translated(plate, (0, 0, 3))),  # stacked
                 (plate, _cyl(4, 9, (12, 24, -3))),  # a shaft in a bore of its size
                 (_tube(10, 5, 8), _cyl(5, 20, (0, 0, -6))),
                 (_box(10, 10, 10), _box(10, 10, 10, (10, 10, 0)))]:  # edge on edge
        o = shared.between(a, b)
        assert o.status == "touch" and o.volume_mm3 == 0.0 and o.below_mm == shared.TOUCH_BOUND_MM
    assert shared.between(plate, geom.translated(plate, (0, 0, 50))).status == "apart"


# ---------------------------------------------------------------- every caller, with a boolean that is wrong

ANSWERS = {"zero": (0.0, True), "nan": (float("nan"), False), "warned": (0.0, False)}


@pytest.fixture(params=sorted(ANSWERS))
def wrong_boolean(request, monkeypatch):
    """The kernel's boolean answers "nothing shared", "failed", or "nothing, with a warning" to everything."""
    _patch(monkeypatch, request.param)


def _patch(monkeypatch, answer):
    from jig.audit import geom

    volume, proven = ANSWERS[answer]
    monkeypatch.setattr(geom, "_common_of", lambda a, b, fuzzy: geom.Common(volume, None, proven, "" if proven else "patched"))


def _shape(s):
    from build123d import Shape

    return Shape.cast(s)


def test_the_shared_rule(wrong_boolean):
    from jig.audit import shared

    o = shared.between(_plate(), _box(10, 40, 6, (8, 2, -2)))
    assert o.overlapping and o.approximate and o.volume_mm3 == pytest.approx(3 * (10 * 40 - math.pi * 16), rel=0.01)  # the hole at x = 12 lies wholly in it
    assert o.depth().depth_mm == pytest.approx(3, abs=1.01) and len(o.points())
    assert shared.between(_plate(), _box(5, 5, 5, (50, 5, 3))).status == "touch"


def test_no_closed_mesh_means_unknown(wrong_boolean, monkeypatch):
    from jig.audit import geom, shared
    from jig.core import JigError
    from jig.measure import min_distance
    from jig.pipeline.partcheck import overlap_volume

    monkeypatch.setattr(geom, "solid_triangles", lambda *a: None)
    a, b = _shape(_plate()), _shape(_box(10, 40, 6, (8, 2, -2)))
    o = shared.between(a, b)
    assert o.status == "unknown" and math.isnan(o.volume_mm3) and "closed mesh" in o.why
    with pytest.raises(JigError) as e:
        overlap_volume(a, b)
    assert e.value.code == "boolean_failed" and e.value.data["fix"]
    assert min_distance(a, b)["overlap"]["overlap_volume_mm3"] is None


def test_measure_and_the_part_and_fit_stages(wrong_boolean):
    from types import SimpleNamespace

    from jig.measure import min_distance
    from jig.pipeline import fit, partcheck, present

    plate, block = _shape(_plate()), _shape(_box(10, 40, 6, (8, 2, -2)))
    over = min_distance(plate, block)["overlap"]
    assert over["overlap_volume_mm3"] > 900 and not over["touching_only"] and over["approximate"]
    r = SimpleNamespace(id="R1", kind="keep_out", box=SimpleNamespace(min_mm=(8, 2, -2), max_mm=(18, 42, 4)), min_mm=0.0, motions=[], part="p")
    assert partcheck.check_keep_out_part(r, SimpleNamespace(name="Plate", id="p"), plate, None)["status"] == "fail"
    ov = SimpleNamespace(shape=lambda o, pose=None: plate if o == "plate" else block, near_box=lambda *a: ["plate"],
                         occurrences={"plate": SimpleNamespace(name="Plate", tags=[])})
    brief = SimpleNamespace(part=lambda p: SimpleNamespace(name="Plate"))
    ctx = SimpleNamespace(ov=ov, brief=brief, occ=lambda p: "plate")
    assert fit.check_keep_out_robot(r, ctx)["status"] == "fail"
    (hit,) = fit._obstructions(ctx, block)  # a screwdriver's path
    assert hit["overlap_volume_mm3"] > 900 and hit["points"][:, 2].max() <= 3 + 1e-6
    centre, _ = present._overlap_centre(ov, ["plate", "block"], {})
    assert centre == pytest.approx([13, 22, 1.5], abs=0.1)


def test_the_audit(wrong_boolean, contacts_dir):
    """The pair stage with its depths, and a part's own bodies."""
    from jig import audit
    from jig.audit.checks import combined, modelling
    from jig.audit.context import Ctx, Options
    from jig.snapshot.loader import load

    snap = load(contacts_dir / "snapshot")
    r = audit.run(snap, checks=["interference"], workers=1)
    (f,) = [f for f in r.findings if set(f["parts"]) == {"Plate:1", "Sunk:1"}]
    assert f["severity"] == "blocker" and f["approximate"] and "Approximate" in f["summary"]
    assert f["numbers"]["overlap_volume_mm3"] == pytest.approx(200.0, rel=1e-6) and f["numbers"]["overlap_depth_mm"] == pytest.approx(2.0, abs=2e-3)
    ctx = Ctx(snap, Options(workers=1))
    pair = object.__new__(combined.Pair2)
    pair.ctx, pair.a, pair.b, pair.booleans, pair.failed_booleans, pair.pose = ctx, "Plate:1", "Sunk:1", 0, 0, lambda x, y: {}
    assert pair.vol(0, 0) == pytest.approx(200.0, rel=1e-6)
    two = _bodies(_box(10, 10, 10), _box(10, 10, 10, (0, 0, 6)))
    ctx.local_shape = lambda cid: two
    ctx.snap = type("S", (), {"components": {"c": type("C", (), {"bodies": [1, 2]})()}})()
    ((i, j, v, same),) = modelling.bodies_task(ctx, "c")
    assert (i, j, same) == (0, 1, False) and v == pytest.approx(400.0)


def test_a_sweep_that_the_boolean_calls_clear(bench_dir, monkeypatch):
    """Motion: with a boolean that finds nothing anywhere, the same clashes are found, between the same
    joint values, by the meshes."""
    from jig import audit
    from jig.audit import geom
    from jig.snapshot.loader import load

    _patch(monkeypatch, "zero")
    r = audit.run(load(bench_dir / "snapshot"), checks=["motion"], workers=1)
    monkeypatch.undo()
    want = audit.run(load(bench_dir / "snapshot"), checks=["motion"], workers=1)
    assert geom.common(_box(2, 2, 2), _box(2, 2, 2))[0] == pytest.approx(8)  # the real one again
    assert want.findings and [f["parts"] for f in r.findings] == [f["parts"] for f in want.findings]
    for f, w in zip(r.findings, want.findings):
        for k in w["numbers"]:
            if k.startswith(("clash_from", "clash_to")):
                assert f["numbers"][k] == pytest.approx(w["numbers"][k], abs=0.2), k
        assert f["numbers"]["overlap_depth_mm"] == pytest.approx(w["numbers"]["overlap_depth_mm"], abs=0.1)


@pytest.fixture(scope="module")
def contacts_dir(tmp_path_factory):
    from test_contact import make_contacts

    from jig.testrobot.write import write_robot

    out = tmp_path_factory.mktemp("contacts")
    write_robot(make_contacts(), out / "snapshot", imported_at="2026-12-16T00:00:00Z")
    return out


def test_no_check_asks_the_kernel_for_a_shared_volume_by_itself():
    """Every shared volume goes through jig.audit.shared: a boolean's zero is no proof (this file's first tests)."""
    import re
    from pathlib import Path

    import jig

    root = Path(jig.__file__).parent
    asks = re.compile(r"geom\.(common|common_local|_common_of)\(|BRepAlgoAPI_Common|BOPAlgo_COMMON")
    found = {str(f.relative_to(root)) for f in root.rglob("*.py") if asks.search(f.read_text(encoding="utf-8"))}
    assert found <= {"audit/geom.py", "audit/shared.py", "snapshot/geometry.py"}


# ---------------------------------------------------------------- what a second try may and may not show


@pytest.fixture()
def no_meshes(monkeypatch):
    """No part has a closed mesh, as 26 parts of a real robot: only the kernel is left to ask."""
    from jig.audit import geom

    monkeypatch.setattr(geom, "solid_triangles", lambda *_: None)


@pytest.mark.parametrize("size", [5, 40, 200])
def test_a_nudge_does_not_turn_a_contact_into_an_overlap(no_meshes, size):
    """Moved by 4 micrometres, a plate lying on another shares a sliver with it: some 90 mm3 for the largest here."""
    from build123d import Box, Pos, Rot

    from jig.audit import geom, shared

    lower, upper = _box(size, size, 5), _box(size, size, 5, (0, 0, 5))
    slivers = 0
    for a, b in ((lower, upper), (upper, lower)):  # the nudge lifts one off, and sinks the other in
        slivers += geom.boolean_common(a, geom.translated(b, shared.NUDGE_MM)).volume_mm3 > 1e-3
        o = shared.between(a, b)
        assert (o.status, o.volume_mm3, o.below_mm) == ("touch", 0.0, shared.CLEAR_MM)
    assert slivers == 1
    turn = Rot(20, 30, 40)
    o = shared.between((turn * Box(size, size, 5)).wrapped, (turn * Pos(0, 0, 5) * Box(size, size, 5)).wrapped)
    assert o.status in ("touch", "unknown")  # moved along the axes it may not come clear: still never an overlap


def test_an_equal_bore_without_meshes_is_not_known(no_meshes):
    from jig.audit import shared

    o = shared.between(_cyl(4, 30, (10, 10, -10)), _cut(_box(20, 20, 10), _cyl(4, 12, (10, 10, -1))))
    assert o.status == "unknown" and math.isnan(o.volume_mm3)  # no small move frees it


@pytest.mark.parametrize("depth", [0.05, 0.5, 3.0])
def test_a_retry_still_finds_a_real_overlap(no_meshes, monkeypatch, depth):
    """The first boolean finds nothing, as the kernel does for faces that nearly coincide."""
    from jig.audit import geom, shared

    real, calls = geom.boolean_common, []

    def first_zero(a, b, **kw):
        calls.append(1)
        return geom.Common(0.0, None, True, "") if len(calls) == 1 else real(a, b, **kw)

    monkeypatch.setattr(geom, "boolean_common", first_zero)
    o = shared.between(_box(20, 20, 5), _box(20, 20, 5, (0, 0, 5 - depth)))
    assert o.status == "overlap" and o.volume_mm3 == pytest.approx(400 * depth, rel=0.1)


def test_a_part_inside_another_is_not_clear_of_it(no_meshes, monkeypatch):
    """A small block inside a big one, against its wall: moved 0.1 mm inward their surfaces are apart."""
    from jig.audit import geom, shared

    monkeypatch.setattr(geom, "boolean_common", lambda a, b, **kw: geom.Common(0.0, None, True, ""))
    assert shared.between(_box(2, 2, 2, (0, 9, 9)), _box(20, 20, 20)).status == "unknown"
