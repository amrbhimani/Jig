"""`jig brief show BRIEF --part ID`: the builder's compact view of one part."""

import json
from pathlib import Path

import pytest

from jig.cli import main
from jig.core import JigError
from jig.pipeline.brief import load
from jig.pipeline.brief_view import part_view

EXAMPLES = Path(__file__).parents[2] / "examples" / "briefs"
FIN = EXAMPLES / "transfer-fin" / "brief.json"
RAIL = EXAMPLES / "rail-sensor-mount" / "brief.json"


def test_one_part_at_the_part_stage():
    v = part_view(load(FIN), "fin")
    assert v["part"]["material"] == "bambu_petg_basic" and v["part"]["material_family"] == "PETG"
    assert v["part"]["params"] == {"fin_len": 36.5}
    ids = {r["id"] for r in v["requirements"]}
    assert ids == {"R1", "R4", "R5", "R10"}  # the fin's part-stage requirements, not the hub's
    assert all("source" not in r and "part" not in r for r in v["requirements"])
    assert v["printer"]["bed_mm"] == [256.0, 256.0, 256.0]  # a bed-fit requirement needs it
    assert v["other_stages"] == {"fit": 1, "physics": 2}
    assert "placement" not in json.dumps(v) and "sources" not in v


def test_much_smaller_than_the_brief():
    whole = len(FIN.read_text(encoding="utf-8"))
    for p in ("fin", "drive-hub"):
        assert len(json.dumps(part_view(load(FIN), p), separators=(",", ":"))) < whole / 3


def test_stage_all_and_other_stages():
    v = part_view(load(FIN), "fin", "all")
    assert {r["kind"] for r in v["requirements"]} >= {"clearance", "load_beam"} and "other_stages" not in v
    phys = part_view(load(FIN), "fin", "physics")
    assert [r["kind"] for r in phys["requirements"]] == ["load_beam", "load_calc"]


def test_holes_shared_with_other_parts_come_in_the_parts_frame():
    b = load(RAIL)
    v = part_view(b, "sensor-bracket")
    shared = next(i for i in v["interfaces"] if i["interface"] == "IF1")
    assert shared["with"] == ["sensor-plate"]
    m1 = next(p for p in shared["points"] if p["name"] == "M1")
    assert m1["point_mm"] == pytest.approx([-16.0, -8.0, 28.0]) and m1["axis"] == pytest.approx([1, 0, 0])
    assert m1["diameter_mm"] == 3.4
    robot = next(i for i in v["interfaces"] if i["interface"] == "R9")
    assert all("robot_point_mm" not in h and "part_point_mm" in h for h in robot["holes"])


@pytest.mark.parametrize("stage", ["part", "physics", "all"])
def test_both_parts_of_a_shared_interface_get_its_holes_marked_fit(stage):
    """Two new parts that bolt together: each part's view gives the shared holes in its own frame
    (placing both views' points gives the same robot point), marked as checked at the fit stage, at
    every stage the builder may ask for; the robot hole pattern (R9) likewise."""
    import numpy as np

    b = load(RAIL)
    robot_pts = {}
    for pid in ("sensor-bracket", "sensor-plate"):
        v = part_view(b, pid, stage)
        (shared,) = [i for i in v["interfaces"] if i["interface"] == "IF1"]
        assert shared["stage"] == "fit" and shared["checked_by"] == "IF1" and shared["frame"] == "part" and "fit stage" in shared["build"]
        m = np.asarray(next(p for p in b.parts if p.id == pid).placement.matrix, float).reshape(4, 4)
        robot_pts[pid] = np.array([(m @ [*p["point_mm"], 1.0])[:3] for p in shared["points"]])
    assert np.allclose(robot_pts["sensor-bracket"], robot_pts["sensor-plate"])
    assert np.allclose(robot_pts["sensor-plate"], [p.position_mm for p in b.interfaces[0].points])
    r9 = next(i for i in part_view(b, "sensor-bracket", stage)["interfaces"] if i["interface"] == "R9")
    assert r9["stage"] == "fit" and r9["checked_by"] == "R9" and len(r9["holes"]) == 4


def test_unknown_part_and_cli(capsys):
    with pytest.raises(JigError) as e:
        part_view(load(FIN), "nope")
    assert e.value.code == "unknown_part" and e.value.data["parts"] == ["fin", "drive-hub"]
    assert main(["brief", "show", str(FIN), "--part", "drive-hub"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["ok"] and out["part"]["id"] == "drive-hub"
    assert main(["brief", "show", str(FIN), "--part", "nope"]) == 1


def test_is_an_mcp_tool():
    from jig.mcp.tools import discover_tools

    t = next(t for t in discover_tools() if t.name == "brief_show")
    assert t.path == ("brief", "show") and {a.dest for a in t.args} >= {"brief", "part", "stage"}


def test_fit_stage_gives_what_the_fit_checker_places_and_moves():
    v = part_view(load(FIN), "fin", "fit")
    assert v["part"]["placement"]["attach_to"] and len(v["part"]["placement"]["matrix"]) == 16
    assert [r["kind"] for r in v["requirements"]] == ["clearance"]
    assert [m["name"] for m in v["motions"]] == ["Shaft A turn"] and "source" not in v["motions"][0]
    rail = part_view(load(RAIL), "sensor-bracket", "fit")
    on_robot = next(r for r in rail["requirements"] if r["kind"] == "interface")
    assert all("robot_point_mm" in h and "part_point_mm" in h for h in on_robot["holes"])
    shared = next(i for i in rail["interfaces"] if i["interface"] == "IF1")
    assert all("robot_point_mm" in p and "point_mm" in p for p in shared["points"])


def test_fit_stage_includes_removed_occurrences_and_accepted_risks():
    raw = json.loads(FIN.read_text(encoding="utf-8"))
    raw["remove"] = [{"occurrence": "Old fin:1", "reason": "replaced by the new fin", "source": "S1"}]
    raw["accepted"] = [{"id": "A1", "requirement": "R2", "parts": ["fin", "Deck:1"], "numbers": {"clearance_mm": 2.5},
                        "accepted_by": "user", "accepted_on": "2026-12-17", "reason": "deck is foam", "source": "S1"}]
    from jig.pipeline.brief import validate_data

    v = part_view(validate_data(raw), "fin", "fit")
    assert v["removed"] == [{"occurrence": "Old fin:1", "reason": "replaced by the new fin"}]
    assert [a["id"] for a in v["accepted_risks"]] == ["A1"]
    assert "removed" not in part_view(validate_data(raw), "fin")  # not at the part stage
