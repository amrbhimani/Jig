"""The placement runtime's interference report, against results shaped like real ones.

Fusion's InterferenceResult has entityOne, entityTwo, interferenceBody and isCreateBody only
(recorded/interference-results.json, dir() of a real result). The runtime read r.isCoincident,
which does not exist, so the first real clash crashed the placement (plugin Run B). Touching
faces come back as an interference body of volume 0, a clash as a body with volume."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace as NS

from fusion import fakefusion as ff
from jig.fusion import place

REC = json.loads((Path(__file__).parent / "recorded" / "interference-results.json").read_text(encoding="utf-8"))
ATTRS = {a for a in REC["result_attributes"] if not a.startswith("_")}


class Result:
    """Only the attributes a real InterferenceResult has: anything else raises AttributeError."""

    __slots__ = ("entityOne", "entityTwo", "interferenceBody", "isCreateBody", "isValid", "objectType")

    def __init__(self, one, two, rec):
        self.entityOne, self.entityTwo = one, two
        ib = rec["interference_body"]
        self.interferenceBody = NS(volume=ib["volume_mm3"] / 1000.0, faces=NS(count=ib["faces"]), isSolid=ib["isSolid"])
        self.isCreateBody = rec["isCreateBody"]
        self.isValid, self.objectType = True, "adsk::fusion::InterferenceResult"


def _body(token):
    return NS(isSolid=True, entityToken=token, objectType=REC["entity_type"])


def test_the_fake_has_exactly_the_recorded_attributes():
    assert set(Result.__slots__) <= ATTRS and "isCoincident" not in ATTRS


def test_touching_and_clashing_results_are_reported(monkeypatch):
    g = ff.load_runtime(monkeypatch, place.RUNTIME, ff.app())
    g["adsk"].core.ObjectCollection = NS(create=lambda: Coll())
    occ = {name: NS(bRepBodies=[_body(name)], component=name) for name in ("New:1", "Hub:1", "Whip:1")}
    results = [Result(_body("New:1"), _body("Hub:1"), REC["results"][0]),   # faces touching: volume 0
               Result(_body("New:1"), _body("Whip:1"), REC["results"][1])]  # a clash: 756 mm3
    p = g["Placer"].__new__(g["Placer"])
    p.plan = {"interference": {"new": ["New:1"], "neighbours": ["Hub:1", "Whip:1"]}}
    p.occurrences_by_id = lambda: occ
    p.design = NS(createInterferenceInput=lambda ents: NS(areCoincidentFacesIncluded=False),
                  analyzeInterference=lambda ii: NS(count=len(results), item=lambda k: results[k]))
    out = p.check_interference()
    assert out["results"] == 2
    touch, clash = out["pairs"]
    assert touch == {"parts": ["Hub:1", "New:1"], "volume_mm3": 0.0, "coincident": True}
    assert clash["parts"] == ["New:1", "Whip:1"] and abs(clash["volume_mm3"] - 756.0) < 1e-6 and clash["coincident"] is False


class Coll(list):
    @property
    def count(self):
        return len(self)

    def add(self, x):
        self.append(x)


def _box(x0, y0, z0, x1, y1, z1):
    return NS(minPoint=NS(x=x0, y=y0, z=z0), maxPoint=NS(x=x1, y=y1, z=z1))


def test_two_occurrences_of_one_component_are_told_apart_by_position(monkeypatch):
    """Fusion returned native bodies for the two whips of one component (Run B, and the P3 proof:
    'unknown:Body1' twice). The whip whose body in place holds the interference volume is the one."""
    g = ff.load_runtime(monkeypatch, place.RUNTIME, ff.app())
    g["adsk"].core.ObjectCollection = NS(create=lambda: Coll())
    whip = object()  # one component, two occurrences
    occ = {
        "Rotor:1": NS(bRepBodies=[NS(isSolid=True, entityToken="rotor", boundingBox=_box(-4, -1, 0, 4, 1, 2))], component="rotor"),
        "Whip:1": NS(bRepBodies=[NS(isSolid=True, entityToken="w1", boundingBox=_box(-4, -1, 0, -2, 1, 2))], component=whip),
        "Whip:2": NS(bRepBodies=[NS(isSolid=True, entityToken="w2", boundingBox=_box(2, -1, 0, 4, 1, 2))], component=whip),
    }
    native = NS(entityToken="native-whip", parentComponent=whip, name="Body1")
    rotor = NS(entityToken="rotor")
    rec = REC["results"][1]

    def res(box):
        r = Result(rotor, native, rec)
        r.interferenceBody = NS(volume=0.25, boundingBox=box)
        return r

    results = [res(_box(-3.5, -0.5, 0.5, -2.5, 0.5, 1.5)), res(_box(2.5, -0.5, 0.5, 3.5, 0.5, 1.5))]
    p = g["Placer"].__new__(g["Placer"])
    p.plan = {"interference": {"new": ["Rotor:1"], "neighbours": ["Whip:1", "Whip:2"]}}
    p.occurrences_by_id = lambda: occ
    p.design = NS(createInterferenceInput=lambda ents: NS(areCoincidentFacesIncluded=False),
                  analyzeInterference=lambda ii: NS(count=len(results), item=lambda k: results[k]))
    out = p.check_interference()
    assert [r["parts"] for r in out["pairs"]] == [["Rotor:1", "Whip:1"], ["Rotor:1", "Whip:2"]]
