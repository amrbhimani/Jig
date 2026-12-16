"""`jig snapshot measure`: the robot measurements a planner needs for a brief, from the engine
(the plugin's planner no longer needs a script of its own)."""

from __future__ import annotations

import json

import pytest

from jig.cli import main

HUB = "Transfer:1+Whip Hub:1"
FLY = "Turret:1+Flywheel:1"
HOOD = "Turret:1+Shooter Hood:1"


def _run(capsys, *argv):
    code = main(["snapshot", "measure", *map(str, argv)])
    return code, json.loads(capsys.readouterr().out)


def test_measure(clean_dir, capsys):
    d = clean_dir / "snapshot"
    code, r = _run(capsys, d, "find", "whip hub")
    assert code == 0 and HUB in [m["occurrence"] for m in r["matches"]]
    code, r = _run(capsys, d, "box", FLY)
    assert r["size_mm"] == pytest.approx([20, 60, 60], abs=1e-6)
    code, r = _run(capsys, d, "axes", HUB)
    bore = [x for x in r["round_faces"] if x["kind"] == "bore"]
    assert bore and bore[0]["diameter_mm"] == pytest.approx(8.0) and bore[0]["axis"] == pytest.approx([1, 0, 0])
    code, r = _run(capsys, d, "planes", "Chassis:1+Deck Plate:1", "--normal", "z")
    assert r["flat_faces"][0]["normal"] == pytest.approx([0, 0, 1]) or r["flat_faces"][0]["normal"] == pytest.approx([0, 0, -1])
    code, r = _run(capsys, d, "distance", FLY, HOOD)
    assert r["distance_mm"] == pytest.approx(7.0, abs=1e-6)
    code, r = _run(capsys, d, "near", "Lift:1+Lift Carriage:1", 5, "--joint", "Lift=100")
    assert r["pose"] == {"Lift": 100.0} and all(x["distance_mm"] <= 5 for x in r["near"])
    assert [x["distance_mm"] for x in r["near"]] == sorted(x["distance_mm"] for x in r["near"])
    code, r = _run(capsys, d, "joints")
    lift = next(j for j in r["joints"] if j["name"] == "Lift")
    assert "Lift:1+Lift Carriage:1" in lift["moves"] and lift["dofs"][0]["max_mm"] > 0


def test_measure_errors(clean_dir, capsys):
    d = clean_dir / "snapshot"
    code, r = _run(capsys, d, "box", "Whip")  # several matches
    assert code != 0 and r["error"]["code"] == "occurrence_not_unique" and r["error"]["fix"]
    code, r = _run(capsys, d, "distance", FLY)
    assert code != 0 and r["error"]["code"] == "bad_arguments"
