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
