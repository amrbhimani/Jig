"""The kernel's boolean can say that two solids share nothing when they do: after earlier booleans have
damaged a shape that is used again, where faces nearly coincide, and when bodies of one part overlap. No
check may take that for "no overlap" (jig.audit.shared)."""

from __future__ import annotations

import math
import random

import numpy as np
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
    found = {f.relative_to(root).as_posix() for f in root.rglob("*.py") if asks.search(f.read_text(encoding="utf-8"))}
    assert found <= {"audit/geom.py", "audit/shared.py", "snapshot/geometry.py"}


# ---------------------------------------------------------------- what a second try may and may not show


@pytest.fixture()
def no_meshes(monkeypatch):
    """No part has a closed mesh, as 26 parts of a real robot: only the kernel is left to ask."""
    from jig.audit import geom

    monkeypatch.setattr(geom, "solid_triangles", lambda *_: None)


def _nothing(monkeypatch, times=10**9) -> None:
    """The first `times` booleans find nothing and say they are sure, as the kernel does for faces that nearly coincide."""
    from jig.audit import geom

    real, calls = geom.boolean_common, []

    def answer(a, b, **kw):
        calls.append(1)
        return geom.Common(0.0, None, True, "") if len(calls) <= times else real(a, b, **kw)

    monkeypatch.setattr(geom, "boolean_common", answer)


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
        assert (o.status, o.volume_mm3, o.below_mm) == ("touch", 0.0, 0.005)
    assert slivers == 1
    turn = Rot(20, 30, 40)  # the direction that frees them is then no axis, but the normal where they meet
    o = shared.between((turn * Box(size, size, 5)).wrapped, (turn * Pos(0, 0, 5) * Box(size, size, 5)).wrapped)
    assert (o.status, o.below_mm) == ("touch", 0.005)


@pytest.mark.parametrize("depth", [0.004, 0.006, 0.05, 0.09, 0.3])
def test_a_press_no_boolean_finds_is_bounded_not_a_touch(no_meshes, monkeypatch, depth):
    """Without a closed mesh and with a kernel that finds nothing, moving the part says how deep it may be."""
    from jig.audit import shared

    _nothing(monkeypatch)
    for a, b in ((_box(20, 20, 5), _box(20, 20, 5, (0, 0, 5 - depth))), (_box(20, 20, 5, (0, 0, 5 - depth)), _box(20, 20, 5))):
        o = shared.between(a, b)
        if depth <= shared.TOUCH_FLOOR_MM:
            assert (o.status, o.below_mm) == ("touch", 0.005)
        elif depth <= shared.CLEAR_MM:
            assert o.status == "bounded" and depth <= o.below_mm <= depth + 0.004 and not o.measured and not o.overlapping
            assert math.isnan(o.volume_mm3)
        else:
            assert (o.status, o.below_mm) == ("unknown", None)


def test_an_equal_bore_without_meshes_is_not_known(no_meshes):
    from jig.audit import shared

    o = shared.between(_cyl(4, 30, (10, 10, -10)), _cut(_box(20, 20, 10), _cyl(4, 12, (10, 10, -1))))
    assert o.status == "unknown" and math.isnan(o.volume_mm3)  # no single move frees it


@pytest.mark.parametrize("depth", [0.05, 0.5, 3.0])
def test_a_retry_still_finds_a_real_overlap(no_meshes, monkeypatch, depth):
    from jig.audit import shared

    _nothing(monkeypatch, 1)
    o = shared.between(_box(20, 20, 5), _box(20, 20, 5, (0, 0, 5 - depth)))
    assert o.status == "overlap" and o.volume_mm3 == pytest.approx(400 * depth, rel=0.1)


def test_a_sliver_beside_a_real_overlap(no_meshes, monkeypatch):
    """Two feet on a plate, one flush on 100 x 100 mm and one sunk 1 mm on 5 x 5: the retry finds a wide sliver
    and a small block. The block counts, by itself: neither hidden by the sliver nor with its volume."""
    from jig.audit import geom, shared

    plate = _box(200, 200, 10)
    feet = _bodies(_box(100, 100, 5, (0, 0, 10)), _box(5, 5, 6, (150, 150, 9)))
    monkeypatch.setattr(shared, "NUDGE_MM", np.array([3.1e-3, -2.3e-3, -1.7e-3]))  # sinks the wide foot in
    monkeypatch.setattr(shared, "RETRIES", ((0.0, 1.0),))
    raw = geom.boolean_common(plate, geom.translated(feet, shared.NUDGE_MM))
    assert len(geom.solids(raw.shape)) == 2 and raw.volume_mm3 > 40
    _nothing(monkeypatch, 1)
    o = shared.between(plate, feet)
    assert o.status == "overlap" and o.volume_mm3 == pytest.approx(25.0, rel=0.01) and len(geom.solids(o.shape)) == 1


def test_a_part_inside_another_is_not_clear_of_it(no_meshes, monkeypatch):
    """A small block inside a big one, against its wall: moved inward, their surfaces are apart."""
    from jig.audit import shared

    _nothing(monkeypatch)
    assert shared.between(_box(2, 2, 2, (0, 9, 9)), _box(20, 20, 20)).status == "unknown"


def _turned(deg_cos, deg_sin, at):
    return [[deg_cos, deg_sin, 0.0, at[0]], [-deg_sin, deg_cos, 0.0, at[1]], [0.0, 0.0, 1.0, at[2]], [0.0, 0.0, 0.0, 1.0]]


PLACED = [  # (tapped block, screw): two of the twelve copies on the dense test robot
    (_turned(0.987953683, 0.154749866, (647.673568824, -774.739177146, 103.0)), _turned(-0.99978862, 0.02056004, (647.673568824, -774.739177146, 113.0))),
    (_turned(-0.4814364, 0.876481028, (608.888799205, -704.769600575, 103.0)), _turned(0.789976935, -0.613136561, (608.888799205, -704.769600575, 113.0))),
]


def test_a_threaded_screw_the_kernel_loses_at_some_places():
    """The dense test robot's screw in its tapped block: 7.3 mm3 of thread, and nothing by the plain boolean where
    two of its copies stand."""
    from jig.audit import geom, shared
    from jig.testrobot.recipes import build
    from jig.testrobot.scale import _dense_parts

    parts = _dense_parts()
    block, screw = (build(next(p for p in parts.values() if p.id == i).bodies[0].solid) for i in ("dense-tapped-block", "dense-screw-m4x9-threaded"))
    zeros = 0
    for Pb, Ps in PLACED:
        a, b = (geom.place(geom.unwrap(s), np.array(P)) for s, P in ((block, Pb), (screw, Ps)))
        zeros += geom.boolean_common(a, b).volume_mm3 == 0
        assert shared.between(a, b).volume_mm3 == pytest.approx(7.33, abs=0.02)
    assert zeros


# ---------------------------------------------------------------- in an audit: a car on a rail, sliding to a stop


def _on_a_rail(tmp_path, sunk: float, teeth: int = 0, wide: float = 30.0, stop: float = 120.0):
    from jig.snapshot import transforms as tf
    from jig.snapshot.loader import load
    from jig.snapshot.models import Joint, SlideDof, SourceDocument
    from jig.testrobot.definition import BodyDef, MaterialDef, OccurrenceDef, PartDef, RobotDef
    from jig.testrobot.recipes import box, union
    from jig.testrobot.write import write_robot

    solids = {"rail": union(box((0, 0, 0), (200, 60, 5)), box((stop, 0, 0), (stop + 10, 60, 40))), "car": box((55 - wide, 5, 5.0 - sunk), (55, 25, 12))}
    if teeth:  # on top of the car, near nothing: many faces, which make its booleans slow
        solids["car"] = union(solids["car"], *(box((55 - wide + 0.1 + 0.4 * (k // 8), 6 + 2 * (k % 8), 12), (55 - wide + 0.3 + 0.4 * (k // 8), 7 + 2 * (k % 8), 14)) for k in range(teeth)))
    write_robot(RobotDef(
        name="rail", documents=[SourceDocument(key="root", name="rail", version=1, saved_at="2026-12-16T09:00:00Z", is_root=True)],
        default_material="Steel", materials=[MaterialDef(name="Steel", density_g_per_cm3=7.85)],
        parts=[PartDef(id=k, name=k.title(), bodies=[BodyDef(name="Body1", material="Steel", solid=s)]) for k, s in solids.items()],
        occurrences=[OccurrenceDef(id=k.title() + ":1", name=k.title(), part=k, placement=tf.to_flat(np.eye(4)), grounded=k == "rail") for k in solids],
        joints=[Joint(name="Slide", type="slider", occurrence_one="Car:1", occurrence_two="Rail:1", dofs=[
            SlideDof(axis=(1, 0, 0), value_mm=0.0, min_mm=0.0, max_mm=stop - 55 + 7.5, limits="both")])]), tmp_path / "snapshot", imported_at="2026-12-16T00:00:00Z")
    return load(tmp_path / "snapshot")


@pytest.mark.parametrize("sunk", [0.0, 0.05])
def test_the_clash_further_along_is_named(tmp_path, monkeypatch, no_meshes, sunk):
    """The kernel is not sure of the 30 x 20 mm face the car stands on. Flush, it is a touch; pressed 0.05 mm in, an
    unknown with its bound. Either way no finding in the saved pose, and the 7.5 mm it runs into the stop is one."""
    from dataclasses import replace

    from jig import audit
    from jig.audit import geom

    real = geom.boolean_common

    def unsure(a, b, **kw):
        c = real(a, b, **kw)
        return replace(c, proven=False, volume_mm3=0.0, shape=None, why="planted: the kernel is not sure") if c.volume_mm3 <= 600 * sunk * 1.2 + 1e-3 else c

    monkeypatch.setattr(geom, "boolean_common", unsure)
    r = audit.run(_on_a_rail(tmp_path, sunk), checks=["interference", "motion"], workers=1)
    assert [f["check"] for f in r.findings] == ["motion"]
    n = r.findings[0]["numbers"]
    assert n["clash_from_mm"] == pytest.approx(65.0, abs=0.05) and n["clash_to_mm"] == 72.5  # the planted fault hides the first 36 mm3
    assert n["overlap_depth_mm"] == pytest.approx(7.5 if not sunk else 11.95, abs=0.02)  # sunk in, moving back does not free it
    said = [u for u in r.unknowns if u["kind"] == "overlap_not_measured"]
    if not sunk:
        assert not said and r.checked["interference"]["contacts"][0]["overlap_below_mm"] == 0.005
    else:
        assert len(said) == 1 and "Whether they also overlap could not be measured; if they do, it is by at most 0.05" in said[0]["summary"]
        assert 0.05 <= said[0]["numbers"]["overlap_at_most_mm"] <= 0.054


@pytest.mark.parametrize("late", [False, True])  # does the kernel run out of time for the pair?
@pytest.mark.parametrize("wide, sunk", [(5.0, 0.0), pytest.param(5.0, 0.0005, marks=pytest.mark.slow), (5.0, 0.05), (30.0, 0.05), (30.0, 0.5)])
def test_a_part_with_many_faces_is_asked_like_any_other(tmp_path, monkeypatch, wide, sunk, late):
    """Its booleans are slow, but the answer is that of the same car without the teeth: an overlap of 0.05 mm is no touch
    for want of asking the kernel, and one under the touch floor hides no clash. When the kernel does run out of time, what
    is not known is said, with its bound, and the clash in motion is still found where it starts."""
    from jig import audit
    from jig.audit import parallel, shared
    from jig.audit.context import Ctx, Options

    asked = []
    if late:
        monkeypatch.setattr(parallel, "can_fork", lambda ctx: True)

    def run_capped(ctx, fn, tasks, cap, **kw):
        import importlib

        mod, name = fn.rsplit(".", 1)
        asked.extend((name, cap) for _ in tasks)
        if late and name == "overlap_task":
            return [parallel.TimedOut(cap) for _ in tasks]
        return [getattr(importlib.import_module(mod), name)(ctx, t) for t in tasks]

    snaps = [_on_a_rail(tmp_path / str(n), sunk, n, wide, stop=58.0) for n in (0, 66)]
    monkeypatch.setattr(parallel, "run_capped", run_capped)
    assert [shared.heavy(Ctx(s, Options()), "Car:1", "Rail:1") for s in snaps] == [False, True]
    checks = ["interference", "motion"] if sunk == 0.0005 else ["interference"]  # how deep a clash in motion is takes 100 booleans
    few, many = ([audit.run(s, checks=checks, workers=1) for s in snaps] if not late else (None, audit.run(snaps[1], checks=checks, workers=1)))
    motion = [f["numbers"] for f in many.findings if f["check"] == "motion"]
    if not late:
        def told(r):  # the teeth hit the stop as well: only the volumes in motion differ
            return [(f["check"], f["severity"], f["parts"], [round(v, 2) for k, v in f["numbers"].items() if f["check"] != "motion" or "mm3" not in k]) for f in r.findings]

        assert told(many) == told(few) and [(u["kind"], u["summary"]) for u in many.unknowns] == [(u["kind"], u["summary"]) for u in few.unknowns]
        assert bool([f for f in many.findings if f["check"] == "interference"]) == (sunk >= 0.05)
        return
    assert ("mesh_overlap_task", 20.0) in asked and ("overlap_task", 5.0) in asked
    saved = [f["numbers"]["overlap_volume_mm3"] for f in many.findings if f["check"] == "interference"]
    unknown = [u["numbers"].get("overlap_at_most_mm") for u in many.unknowns if u["kind"] == "overlap_not_measured"]
    if sunk == 0.5:  # certain by the meshes
        assert saved == [pytest.approx(wide * 20 * sunk, rel=0.02)] and not unknown
    elif sunk == 0.05:  # nothing deeper is possible, but it is not known: neither a touch nor a clash
        assert not saved and unknown == [pytest.approx(0.05, abs=0.004)]
    else:
        assert not saved and not unknown
        assert not sunk or motion[0]["clash_from_mm"] == pytest.approx(3.0, abs=0.01) and motion[0]["overlap_depth_mm"] == pytest.approx(7.5, abs=0.01)
