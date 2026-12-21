"""The parts library through the MCP server: `parts_lookup` and `parts_check` are tools, they run
through the engine (with its snapshot cache), and an unknown part number is a tool error."""

import json

import pytest

from jig.mcp import Engine, discover_tools
from jig.mcp.server import INSTRUCTIONS


@pytest.fixture(scope="module")
def engine_tools():
    from jig.cli import _build_parser

    parser = _build_parser()
    return Engine(parser), {t.name: t for t in discover_tools(parser)}


def test_parts_tools_exist_and_say_what_they_do(engine_tools):
    _, tools = engine_tools
    look, check = tools["parts_lookup"], tools["parts_check"]
    assert look.input_schema()["required"] == ["part_number"]
    assert "source" in look.description
    props = check.input_schema()["properties"]
    assert {"snapshot", "holes", "tolerance_mm", "mass_tolerance", "all"} <= set(props)
    assert props["tolerance_mm"]["type"] == "number" and props["holes"]["type"] == "boolean"
    assert "never passed" in check.description
    assert "parts_lookup" in INSTRUCTIONS


def test_lookup_through_the_engine(engine_tools):
    engine, tools = engine_tools
    out, err = engine.call(tools["parts_lookup"], {"part_number": "1120-0015-0384"})
    assert not err and out["ok"] and out["part_number"] == "1120-0015-0384"
    assert out["dims"]["length_mm"]["value"] == 384
    assert out["dims"]["length_mm"]["url"].startswith("https://")
    json.dumps(out)
    out, err = engine.call(tools["parts_lookup"], {"part_number": "9999-0000-0001"})
    assert err and out["error"]["code"] == "part_not_in_library"


def test_check_through_the_engine(engine_tools, tmp_path_factory):
    from jig.testrobot.write import make_snapshot

    out_dir = tmp_path_factory.getbasetemp() / "robots" / "parts-mismatch"  # the pulleys without their flanges
    if not (out_dir / "ground-truth.json").is_file():
        make_snapshot(out_dir, faults={"parts_mismatch"})
    engine, tools = engine_tools
    args = {"snapshot": str(out_dir / "snapshot"), "all": True}
    out, err = engine.call(tools["parts_check"], args)
    # A mismatch is a result the agent reads, not a tool error.
    assert not err and out["status"] == "fail"
    assert out["counts"]["mismatch"] == 1 and out["counts"]["pass"] >= 8
    assert [r["part_number"] for r in out["results"] if r["status"] == "mismatch"] == ["3417-4008-0016"]
    loads = engine.snapshot_loads
    out2, err2 = engine.call(tools["parts_check"], {**args, "tolerance_mm": 5.0})
    assert not err2 and engine.snapshot_loads == loads  # the second call reused the loaded snapshot
    assert out2["counts"]["mismatch"] == 0  # the 4 mm pulley difference is inside 5 mm
