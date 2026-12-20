"""The export runtime's extrude extents and per-profile check, against small fakes of the Fusion
feature API. The fault they pin down: a symmetric through-all cut from a mid plane (finger rotor A's
hex bore on YZ) came out one sided in Fusion and removed exactly half, because the retired
setAllExtent(SymmetricExtentDirection) makes one side only. The runtime now asks for two
through-all sides, checks the extent Fusion made, and checks every profile's area and centroid
against the plan before the feature."""

from __future__ import annotations

from types import SimpleNamespace as NS

import pytest

from fusion import fakefusion as ff
from jig.fusion import writer


class Input:
    def __init__(self, prof, op):
        self.prof, self.op, self.calls = prof, op, []

    def setAllExtent(self, d):  # the retired call: Fusion makes it one sided whatever d is
        self.calls.append(("all", d))
        self.made = ("ta", None)

    def setTwoSidesExtent(self, a, b):
        self.calls.append(("two", a, b))
        self.made = (a, b)

    def setOneSideExtent(self, a, d):
        self.calls.append(("one", a, d))
        self.made = (a, None)

    def setSymmetricExtent(self, v, full):
        self.calls.append(("sym", v, full))
        self.made = ("sym", None)


class Extrudes:
    def __init__(self):
        self.inputs = []

    def createInput(self, prof, op):
        self.inputs.append(Input(prof, op))
        return self.inputs[-1]

    def add(self, inp):
        one, two = inp.made
        return NS(name=None, extentOne=one, extentTwo=two, bodies=ff.Coll([NS(name=None)]))


class Coll(list):
    def add(self, x):
        self.append(x)


def _point(x, y, z):
    return NS(x=x, y=y, z=z)


def _profile(area_mm2, centroid_mm):
    c = _point(*(v / 10.0 for v in centroid_mm))
    return NS(areaProperties=lambda _acc: NS(area=area_mm2 / 100.0, centroid=c))


HEX = {"area_mm2": 57.5237, "centroid_mm": [0.0, 0.0, 7.5]}  # finger rotor A's bore region


@pytest.fixture
def runner(monkeypatch):
    g = ff.load_runtime(monkeypatch, writer.RUNTIME, ff.app())
    fus = g["adsk"].fusion
    fus.ExtentDirections = NS(PositiveExtentDirection="+", NegativeExtentDirection="-", SymmetricExtentDirection="sym")
    fus.FeatureOperations = NS(NewBodyFeatureOperation="new", JoinFeatureOperation="join", CutFeatureOperation="cut",
                               IntersectFeatureOperation="intersect")
    fus.ThroughAllExtentDefinition = NS(create=lambda: "ta")
    fus.SymmetricExtentDefinition = NS(cast=lambda e: e if e == "sym" else None)
    fus.CalculationAccuracy = NS(VeryHighCalculationAccuracy=3)
    g["adsk"].core.ObjectCollection = NS(create=Coll)
    g["adsk"].core.ValueInput = NS(createByString=lambda t: t)
    r = g["Runner"].__new__(g["Runner"])
    r.extrudes = Extrudes()
    r.design = NS(rootComponent=NS(features=NS(extrudeFeatures=r.extrudes)))
    r.features, r.bodies = {}, {"Hub": NS(name="Hub")}
    r.sketch_normal = lambda _name: [1.0, 0.0, 0.0]
    r.body = lambda name: r.bodies[name]

    def sketch(*profiles):
        sk = NS(profiles=ff.Coll(profiles), sketchToModelSpace=lambda p: _point(0.0, p.y, -p.x))
        r.sketches = {"Hex bore profile": NS(sk=sk)}

    r.sketch = sketch
    return r


def _cut(**kw):
    return {"name": "Hex bore", "kind": "cut", "sketch": "Hex bore profile", "regions": [HEX], "op": "cut", "body": "Hub",
            "through_all": True, "direction": "symmetric", "dir_vec": [1.0, 0.0, 0.0], **kw}


def test_symmetric_through_all_is_two_through_all_sides(runner):
    runner.sketch(_profile(57.5237, [-7.5, 0.0, 0.0]))  # sketch space on YZ: x = -Z
    _, extra = runner.do_extrude(_cut())
    calls = runner.extrudes.inputs[0].calls
    assert calls == [("two", "ta", "ta")]
    assert extra["extent"] == "two_sides"
    (chk,) = extra["profile_checks"]
    assert chk["centroid_diff_mm"] < 1e-9 and chk["area_rel_diff"] < 1e-9


def test_one_sided_through_all_keeps_its_direction(runner):
    runner.sketch(_profile(57.5237, [-7.5, 0.0, 0.0]))
    _, extra = runner.do_extrude(_cut(direction="one", dir_vec=[-1.0, 0.0, 0.0]))
    assert runner.extrudes.inputs[0].calls == [("one", "ta", "-")] and extra["extent"] == "one_side"


def test_symmetric_distance_is_accepted(runner):
    runner.sketch(_profile(57.5237, [-7.5, 0.0, 0.0]))
    _, extra = runner.do_extrude(_cut(through_all=False, distance={"e": "hub_len"}))
    assert runner.extrudes.inputs[0].calls[0][0] == "sym" and extra["extent"] == "symmetric"


def test_a_one_sided_result_for_a_symmetric_plan_stops_the_script(runner):
    """What Fusion did with the retired call: the check now stops the script after the feature,
    before anything is saved (the runner closes the new document unsaved)."""
    runner.sketch(_profile(57.5237, [-7.5, 0.0, 0.0]))
    runner.extrudes.createInput = lambda prof, op: NS(
        setTwoSidesExtent=lambda a, b: None, made=("ta", None), calls=[])
    with pytest.raises(Exception, match=r"'Hex bore': Fusion made a one_side extent, the plan is symmetric"):
        runner.do_extrude(_cut())


@pytest.mark.parametrize("area, centroid", [
    (28.76185, [-7.5, 0.0, 0.0]),   # half the hexagon
    (57.5237, [-7.5, 4.7054, 0.0]),  # the whole hexagon, centred on a hub face
    (57.5237, [-15.0, 0.0, 0.0]),    # mirrored along the sketch's x
])
def test_a_profile_off_the_plan_stops_before_the_feature(runner, area, centroid):
    runner.sketch(_profile(area, centroid))
    with pytest.raises(Exception, match="no profile matches region .* stopped before the feature"):
        runner.do_extrude(_cut())
    assert runner.extrudes.inputs == []  # nothing was made


def test_the_suite_case_plans_an_off_centre_symmetric_through_all_cut():
    """fusion-cases/yz-polygons-off-centre: the hexagon region is off the origin in both sketch
    directions and is cut symmetric through all, so a one-sided cut shows as half the bore."""
    from jig.fusion import suite
    from jig.part import build

    path = dict(suite.suite_parts(["fusion-cases"]))["fusion-cases/yz-polygons-off-centre"]
    r = build(path)
    plan = writer.make_plan(r, folder="parts", target=_Target())
    cut = next(f for f in plan["features"] if f["name"] == "Hex bore")
    assert cut["through_all"] and cut["direction"] == "symmetric"
    (region,) = cut["regions"]
    assert abs(region["area_mm2"] - 57.5237) < 1e-3
    assert [round(v, 6) for v in region["centroid_mm"]] == [0.0, 1.5, 8.0]
    vols = {f.name: f.metrics["volume_mm3"] for f in r.features}
    assert abs((vols["Bar"] - vols["Hex bore"]) - 57.5237 * 60) < 0.1  # the whole bore, both sides
    assert "setAllExtent(D.SymmetricExtentDirection)" not in writer.script_text(plan)


class _Target:
    mode = "sandbox"

    def folder(self, f):
        return f

    def plan_fields(self):
        return {}
